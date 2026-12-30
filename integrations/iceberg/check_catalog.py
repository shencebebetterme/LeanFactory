"""Check catalog boundaries offline with the standard library and temporary files."""

from contextlib import closing
from copy import deepcopy
from email.message import Message
from io import BytesIO
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

from .catalog import (TOKEN, CatalogError, absolute, invoke, resolve, rest_lookup, rest_request, source,
                      sqlite_lookup)
from .formats import canonical, digest, read, write


class Route(TestCase):
    def test_single_load(self):
        request = rest_request("https://ice.example/api/", "prod/catalog", "ops", "sample", "opaque-token")
        endpoint, path, headers = request
        self.assertEqual(endpoint.hostname, "ice.example")
        self.assertEqual(path, "/api/v1/prod/catalog/namespaces/ops/tables/sample?snapshots=all")
        self.assertEqual(headers["Authorization"], "Bearer opaque-token")
        self.assertEqual(headers["Cache-Control"], "no-cache")

    def test_no_credentials_in_cleartext_or_urls(self):
        for origin in ("http://example.org", "http://127.0.0.1@host", "https://acct:pw@example.org",
                       "https://example.org/?secret=x", "https://example.org/#x", "https://example.org/../a",
                       "https://example.org/a%2Fb", "https://a//b", "https://a\n", "https://a:0"):
            with self.subTest(origin=origin), self.assertRaises(CatalogError):
                rest_request(origin, None, "ops", "sample", None)
        for prefix, table, token in (("a/../b", "orders", None), ("p", "a/b", None),
                                     (None, "orders", "token")):
            with self.assertRaises(CatalogError):
                rest_request("http://127.0.0.1:8080", prefix, "ops", table, token)
        with self.assertRaises(CatalogError):
            rest_request("https://ice.example", None, "ops", "orders", "a\r\nX-Header: stray")

    def test_discard_service_options_and_refuse_redirect(self):
        request = rest_request("http://127.0.0.1:1234", None, "ops", "sample", None)
        reply = {"metadata-location": "file:///db/metadata/v1.metadata.json", "metadata": {"value": 1},
                 "config": {"py-io-impl": "untrusted"}, "storage-credentials": [{"token": "not-exported"}]}
        for code in (200, 302, 403):
            body = BytesIO(canonical(reply))
            body.status = code
            body.headers = Message()
            body.headers["Content-Type"] = "application/json"
            body.headers["Location"] = "https://another.example"
            with patch("http.client.HTTPConnection") as conn:
                conn.return_value.getresponse.return_value = body
                if code == 200:
                    self.assertEqual(rest_lookup(request), (reply["metadata-location"], reply["metadata"]))
                else:
                    with self.assertRaises(CatalogError):
                        rest_lookup(request)
                conn.return_value.request.assert_called_once_with("GET", request[1], headers=request[2])
                conn.return_value.close.assert_called_once()

    def test_token_not_in_children(self):
        args = SimpleNamespace(rest="https://ice.example", table="sample", namespace="ops", bearer_env=True,
                               catalog_name=None, sqlite=None, prefix=None)
        with patch.dict(os.environ, {TOKEN: "sensitive"}), patch("subprocess.run") as job:
            source(args)
            self.assertNotIn(TOKEN, os.environ)
            job.return_value.returncode = 0
            invoke(".", ["reader"], ".", "failed")
            self.assertNotIn(TOKEN, job.call_args.kwargs["env"])


class LocalCatalog(TestCase):
    def setUp(self):
        owned = TemporaryDirectory()
        self.addCleanup(owned.cleanup)
        self.root = Path(owned.name).resolve()
        self.table = self.root / "table"
        self.metadata = self.table / "metadata/v1.metadata.json"
        self.metadata.parent.mkdir(parents=True)
        self.args = SimpleNamespace(table_uuid="00000000-0000-0000-0000-00000000125d",
                                    snapshot=202, metadata_sha256=None)
        self.data = {"table-uuid": self.args.table_uuid, "location": self.table.as_uri(),
                     "format-version": 2, "current-snapshot-id": 303, "last-sequence-number": 3,
                     "snapshots": [{"snapshot-id": i * 101, "sequence-number": i,
                                    "manifest-list": (self.table / f"{i}.avro").as_uri()} for i in (2, 3)]}
        write(self.metadata, self.data)

    def test_whole_local_uri(self):
        for name in (str(self.metadata), self.metadata.as_uri(), "file:" + str(self.metadata)):
            self.assertEqual(absolute(name), self.metadata)
        for name in ("s3://private/x", "file://host/x", "file:////host/x", "file:///tmp/../x", "file:///tmp/%2E",
                     "/tmp/a#x", "/tmp/a?token=secret", "/tmp/./x", "x", "file:relative", "file:///tmp/\nx"):
            with self.subTest(name=name), self.assertRaises(CatalogError):
                absolute(name)

    def test_catalog_and_table_identity(self):
        uri = self.metadata.as_uri()

        def lookup():
            return uri, self.data

        a = resolve(lookup, self.table, self.args)
        b = resolve(lambda: ("file:" + str(self.metadata), None), self.table, self.args)
        self.assertEqual((a.head, a.file, a.sha256), (303, self.metadata, digest(read(self.metadata))))
        self.assertNotEqual(a, b)
        for key in ("manifest-list", "sequence-number"):
            echo = deepcopy(self.data)
            echo["snapshots"][0][key] = "other"
            with self.assertRaises(CatalogError):
                resolve(lambda: (uri, echo), self.table, self.args)
        for field, value in (("table_uuid", "other"), ("snapshot", 999), ("metadata_sha256", "0" * 64)):
            with patch.object(self.args, field, value), self.assertRaises(CatalogError):
                resolve(lookup, self.table, self.args)
        for key, value in (("properties", {"py-io-impl": "untrusted"}), ("location", self.root.as_uri())):
            self.metadata.write_bytes(canonical({**self.data, key: value}))
            with self.assertRaises(CatalogError):
                resolve(lambda: (uri, None), self.table, self.args)

    def test_foreign_pointer_and_symlink(self):
        abroad = self.root / "elsewhere.metadata.json"
        abroad.write_bytes(read(self.metadata))
        linked = self.metadata.with_name("link.metadata.json")
        linked.symlink_to(abroad)
        for path in (abroad, linked):
            with self.assertRaises(CatalogError):
                resolve(lambda: (path.as_uri(), None), self.table, self.args)

    def test_wal_does_not_create_sidecars(self):
        db = self.root / "wal.sqlite"
        with closing(sqlite3.connect(db)) as cx:
            self.assertEqual(cx.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            cx.execute("CREATE TABLE iceberg_tables(metadata_location)")
        before = set(self.root.iterdir())
        with self.assertRaisesRegex(CatalogError, "rollback-journal"):
            sqlite_lookup(db, "demo", "ops", "orders")
        self.assertEqual(set(self.root.iterdir()), before)

    def test_sql_catalog_exact_read_only_lookup(self):
        db = self.root / "catalog.sqlite"
        with closing(sqlite3.connect(db)) as cx:
            cx.execute("CREATE TABLE iceberg_tables(catalog_name, table_namespace, table_name COLLATE NOCASE,"
                       "metadata_location, iceberg_type)")
            for kind in ("TABLE", "VIEW"):
                cx.execute("INSERT INTO iceberg_tables VALUES(?,?,?,?,?)",
                           ("demo", "ops", "orders", self.metadata.as_uri(), kind))
            cx.commit()
        before = read(db)
        self.assertEqual(sqlite_lookup(db, "demo", "ops", "orders"), (self.metadata.as_uri(), None))
        for name in ("ORDERS", "absent", "' OR 1=1 --"):
            with self.assertRaises(CatalogError):
                sqlite_lookup(db, "demo", "ops", name)
        self.assertEqual(before, read(db))
        self.assertEqual(set(self.root.iterdir()), {db, self.table})
        with closing(sqlite3.connect(db)) as cx:
            cx.execute("UPDATE iceberg_tables SET iceberg_type=NULL")
            cx.commit()
        with self.assertRaises(CatalogError):
            sqlite_lookup(db, "demo", "ops", "orders")


if __name__ == "__main__":
    main()
