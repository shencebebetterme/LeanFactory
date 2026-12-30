"""Bind source job facts and complete file sets independently of the target snapshot."""

import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..formats import (MAX_DOCUMENT, PENDING, RESULT, canonical, check_binding, check_result, check_snapshot,
                       decode, digest, fields, identical, label, read, require, rows_digest, write)
from . import EXECUTION, MANIFEST, MAX_CELLS, MAX_PARTS, MAX_ROWS, MAX_SOURCE, PYARROW_VERSION

ENCODINGS = {"parquet": "parquet", "ipc-file": "arrow", "ipc-stream": "arrows"}
MAX_RECEIPT = 2 << 20


def number(n, maximum, minimum=0):
    require(type(n) is int and minimum <= n <= maximum, "invalid count in export receipt")
    return n


def execution(header, protocol):
    fields(header, "format", "engine", "version", "tableUuid", "snapshotId", "metadataSha256",
           "inventorySha256", "query", "rowCount", "partCount", "complete")
    require(header["format"] == EXECUTION and header["complete"] is True, "expected a completed execution")
    label(header)
    q = header["query"]
    protocol.query_shape(q)
    require(identical(q["snapshotId"], header["snapshotId"]), "job executed a different snapshot")
    number(header["partCount"], MAX_PARTS, 1)
    count = number(header["rowCount"], MAX_ROWS)
    require(count * len(q["columns"]) <= MAX_CELLS, "row and column budget exceeded")
    return check_binding(dict(tableUuid=header["tableUuid"], snapshotId=header["snapshotId"],
                              metadataSha256=header["metadataSha256"], inventorySha256=header["inventorySha256"],
                              querySha256=digest(canonical(q))))


def descriptor(part):
    fields(part, "name", "encoding", "bytes", "sha256", "rows")
    name = part["name"]
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,254}", name)
            and name != "manifest.json", "expected a simple data filename")
    require(part["encoding"] in ENCODINGS, "unknown columnar encoding")
    require(type(part["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", part["sha256"]), "invalid file digest")
    number(part["bytes"], MAX_DOCUMENT, 1)
    number(part["rows"], MAX_ROWS)
    return part


def part_info(name, raw, decoded):
    return descriptor(dict(name=name, encoding=decoded["encoding"], bytes=len(raw),
                           sha256=digest(raw), rows=len(decoded["rows"])))


def distinct_files(files):
    info = [path.stat(follow_symlinks=False) for path in files]
    require(len({(stat.st_dev, stat.st_ino) for stat in info}) == len(files), "duplicate source file")


class Importer:
    def __init__(self, root, *, decoder_python=None):
        self.repo = root.resolve(strict=True) / "lean-iceberg"
        # Anchor relative paths at the caller before the child changes directory.
        # Resolving bin/python symlinks would also lose the selected virtualenv.
        self.decoder = (self.repo / ".venv/bin/python" if decoder_python is None
                        else Path(decoder_python).absolute())
        scripts = self.repo / "scripts"
        require((scripts / "upgrade_format.py").is_file(), "expected the trusted lean-iceberg workspace")
        sys.path.insert(0, str(scripts))
        try:
            import upgrade_format
        finally:
            sys.path.pop(0)
        self.protocol = upgrade_format
        self.inputs = {}
        self.folders = {}

    def load(self, path, limit=MAX_DOCUMENT):
        require(not path.is_symlink(), "linked input file")
        raw = read(path, limit)
        checksum = digest(raw)
        require(self.inputs.setdefault(path, checksum) == checksum, "source changed between reads")
        return raw

    def recheck(self):
        for path, checksum in self.inputs.items():
            require(digest(read(path)) == checksum, "source file changed during import")
        for path, entries in self.folders.items():
            require(not path.is_symlink() and set(path.iterdir()) == entries, "export directory changed")

    def snapshot(self, path):
        snap = check_snapshot(decode(self.load(path)))
        self.protocol.validate_snapshot(snap)
        return snap

    def parse(self, raw):
        launch_error = (f"cannot start decoder Python at {self.decoder}. Create that environment "
                        f"or pass --decoder-python PATH with PyArrow {PYARROW_VERSION}")
        with TemporaryDirectory() as tmp:
            env = dict(PATH=os.environ["PATH"], HOME=tmp, TMPDIR=tmp, OPENBLAS_NUM_THREADS="1",
                       OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", ARROW_NUM_THREADS="1")
            try:
                result = subprocess.run([self.decoder, "-IB", Path(__file__).with_name("decoder.py")],
                                        cwd=self.repo, input=raw, capture_output=True, env=env, timeout=120)
            except OSError as exc:
                raise ValueError(launch_error) from exc
        require(result.returncode not in (126, 127), launch_error)
        if result.returncode == os.EX_CONFIG:
            raise ValueError(f"decoder Python at {self.decoder} cannot load PyArrow {PYARROW_VERSION} with Parquet. "
                             "Install integrations/iceberg/export/requirements.txt there or pass --decoder-python PATH")
        if result.returncode:
            msg = result.stderr.decode("utf-8", errors="replace").strip()
            if not (result.returncode == 2 and re.fullmatch(r"[A-Za-z0-9 ,.-]{1,160}", msg)):
                msg = "columnar decoder failed or exceeded its limits"
            raise ValueError(msg)
        require(len(result.stdout) <= MAX_DOCUMENT, "decoded file too large")
        return decode(result.stdout), len(result.stdout)

    def record(self, header_path, files, dest):
        """Producer-side operation. No verification snapshot is used to create provenance."""
        header = decode(self.load(header_path, MAX_RECEIPT))
        execution(header, self.protocol)
        require(len(files) == header["partCount"], "incomplete producer file list")
        distinct_files(files)
        parts, kinds = [], None
        total = decoded_size = 0
        for i, path in enumerate(files):
            raw = self.load(path)
            total += len(raw)
            require(total <= MAX_SOURCE, "export too large")
            observed, size = self.parse(raw)
            decoded_size += size
            require(decoded_size <= MAX_DOCUMENT, "decoded export too large")
            require(observed["origin"] is None or identical(header, observed["origin"]),
                    "embedded execution conflicts with producer receipt")
            require(observed["columns"] == header["query"]["columns"], "wrong column names or order")
            if kinds is None:
                kinds = observed["types"]
            require(observed["types"] == kinds, "types differ between parts")
            name = f"part-{i:04d}." + ENCODINGS[observed["encoding"]]
            parts.append(part_info(name, raw, observed))
            with (dest / name).open("xb") as output:
                output.write(raw)
        require(sum(part["rows"] for part in parts) == header["rowCount"], "incomplete producer row count")
        write(dest / "manifest.json", dict(format=MANIFEST, execution=header, parts=parts), limit=MAX_RECEIPT)

    def manifest(self, folder):
        require(folder.is_dir() and not folder.is_symlink(), "expected an ordinary export directory")
        path = folder / "manifest.json"
        manifest = fields(decode(self.load(path, MAX_RECEIPT)), "format", "execution", "parts")
        require(manifest["format"] == MANIFEST, "invalid export manifest")
        header = manifest["execution"]
        execution(header, self.protocol)
        parts = manifest["parts"]
        require(type(parts) is list and len(parts) == header["partCount"], "missing or unexpected part")
        files = [folder / descriptor(part)["name"] for part in parts]
        require(len(set(files)) == len(parts), "repeated part in export")
        require(sum(p["bytes"] for p in parts) <= MAX_SOURCE and sum(p["rows"] for p in parts) == header["rowCount"],
                "inconsistent export totals")
        expected = {*files, path}
        require(set(folder.iterdir()) == expected, "export directory has missing or unexpected entries")
        distinct_files(files)
        self.folders[folder] = expected
        return header, list(zip(files, parts, strict=True))

    def bind(self, header, snapshot):
        binding = execution(header, self.protocol)
        for k, v in binding.items():
            require(identical(v, snapshot["binding"][k]), "execution binding mismatch in " + k)
        require(identical(snapshot["query"], header["query"]), "wrong executed query")
        return binding

    def convert(self, path, snapshot, allow_pending=False, pin=None):
        require(not path.is_symlink(), "linked observation")
        if path.name == "manifest.json" and path.is_file():
            path = path.parent
        require(not path.is_symlink(), "linked export directory")
        source = path / "manifest.json" if path.is_dir() else path
        if pin is not None:
            require(digest(self.load(source)) == pin, "export source digest mismatch")
        types = self.protocol.validate_snapshot(snapshot)
        if path.is_file() and path.suffix == ".json" and path.name != "manifest.json":
            result = decode(self.load(path))
            pending = allow_pending and result["format"] == PENDING
            check_result(result, snapshot, pending=pending)
            if not pending:
                self.protocol.validate_result(result, snapshot, types)
            return result, dict(kind="json", sourceSHA256=self.inputs[path])
        if path.is_dir():
            header, inputs = self.manifest(path)
            self.bind(header, snapshot)
            audit = dict(kind="manifest")
        else:
            header, inputs = None, [(path, None)]
            audit = dict(kind="embedded")
        columns = snapshot["query"]["columns"]
        kinds = [types[name].replace(" ", "") for name in columns]
        rows, details = [], []
        decoded_size = 0
        for index, (file, part) in enumerate(inputs):
            raw = self.load(file)
            if part is not None:
                require(len(raw) == part["bytes"] and digest(raw) == part["sha256"],
                        f"part {index} byte binding mismatch")
            try:
                value, size = self.parse(raw)
            except ValueError as exc:
                raise ValueError(f"part {index} failed decoding. {exc}") from exc
            decoded_size += size
            require(decoded_size <= MAX_DOCUMENT, "decoded result too large")
            origin = value["origin"]
            if header is None:
                require(origin is not None, "standalone file lacks independent execution metadata")
                self.bind(origin, snapshot)
                require(origin["partCount"] == 1, "standalone file belongs to a larger export")
                header = origin
            require(origin is None or identical(origin, header), "conflicting embedded execution")
            require(value["columns"] == columns, f"wrong column names or order in part {index}")
            for col, kind, actual in zip(columns, kinds, value["types"], strict=True):
                require(kind == actual, f"part {index} column {col} expected {kind}, received {actual}")
            name = part["name"] if part else "part-0000." + ENCODINGS[value["encoding"]]
            actual = part_info(name, raw, value)
            require(part is None or identical(part, actual), "part count or encoding mismatch")
            details.append(dict(**actual, firstRow=len(rows), batches=value["batches"], embedded=origin is not None))
            rows.extend(value["rows"])
            require(len(rows) <= header["rowCount"], "more rows than the job reported")
        require(len(rows) == header["rowCount"], "fewer rows than the job reported")
        result = dict(format=RESULT, binding=execution(header, self.protocol), **label(header),
                      columns=columns, rows=rows)
        self.protocol.validate_result(result, snapshot, types)
        check_result(result, snapshot)
        audit.update(sourceSHA256=self.inputs[source], executionSHA256=digest(canonical(header)),
                     parts=details, types=kinds)
        return result, audit


def describe(result, source, file, witness=None):
    audit = dict(**source, **label(result), resultSHA256=digest(read(file)))
    if result["format"] == PENDING:
        return dict(**audit, reason=result["reason"])
    rows = result["rows"]
    audit.update(rows=len(rows), rowsSHA256=rows_digest(rows))
    if witness is not None and "parts" in source:
        locations = []
        for part in source["parts"]:
            start = part["firstRow"]
            for local in range(part["rows"]):
                if identical(rows[start + local], witness["row"]):
                    locations.append(dict(part=part["name"], row=local, ordinal=start + local))
                    if len(locations) == 8:
                        break
            if len(locations) == 8:
                break
        audit.update(witnessMatches=locations)
    return audit
