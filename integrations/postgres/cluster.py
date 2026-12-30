"""Private local PostgreSQL for the demo only. The customer exporter never imports this module."""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import psycopg

from .records import require


HERE = Path(__file__).resolve().parent


def script(name):
    return (HERE / name).read_text(encoding="utf-8")


@contextmanager
def isolated(pg_bin):
    require(os.geteuid() != 0, "run the isolated PostgreSQL test as an unprivileged user")
    pg_bin = pg_bin.resolve(strict=True)
    saved = os.environ.copy()
    # No service file, user options, host address, password or system database
    # from the calling shell can select the test cluster.
    with TemporaryDirectory(prefix="pg-") as tmp:
        home = Path(tmp).resolve()
        require(len(str(home)) <= 86 and re.fullmatch(r"/[a-zA-Z0-9_/.-]+", str(home)),
                "set TMPDIR to a short private local path without spaces")
        data = home / "data"
        service = home / "pg_service.conf"
        service.write_text(f"[merchant]\nhost={home}\nport=5432\ndbname=postgres\n"
                           "user=lf_reader\nsslmode=disable\ngssencmode=disable\n")
        service.chmod(0o600)

        def run(binary, *args):
            return subprocess.run([pg_bin / binary, *args], cwd=home, check=True, timeout=60,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout

        def admin():
            return psycopg.connect(host=str(home), port=5432, user="lf_admin", dbname="postgres",
                                   autocommit=True, connect_timeout=5, sslmode="disable", gssencmode="disable")

        os.environ.clear()
        try:
            os.environ.update(PATH="/usr/bin:/bin", LC_ALL="C", HOME=str(home), TZ="UTC",
                              PGHOST=str(home), PGPASSFILE=str(home / "unused"), PGSERVICEFILE=str(service),
                              PGSYSCONFDIR=str(home), LF_PG_SERVICE="merchant", PYTHONDONTWRITEBYTECODE="1")
            run("initdb", "-D", data, "-U", "lf_admin", "--auth-local=trust", "--auth-host=reject",
                "--no-locale", "--encoding=UTF8", "--no-sync", "--no-instructions")
            with (data / "postgresql.conf").open("a", encoding="utf-8") as settings:
                settings.write(f"""
listen_addresses = ''
unix_socket_directories = '{home}'
unix_socket_permissions = 0700
autovacuum = off
shared_buffers = '16MB'
""")
            run("pg_ctl", "-D", data, "-l", home / "server.log", "-w", "start")
            with admin() as writer, admin() as observer:
                row = writer.execute("SELECT current_setting('data_directory'), inet_server_addr(), "
                                     "current_setting('listen_addresses'), current_setting('server_version')").fetchone()
                require(row[:3] == (str(data), None, ""), "test server did not use the isolated directory")
                writer.execute(script("schema.sql"))
                writer.execute(script("demo.sql"))
                writer.execute("""
                    CREATE ROLE lf_reader LOGIN;
                    GRANT USAGE ON SCHEMA lf_credit TO lf_reader;
                    GRANT SELECT ON lf_credit.batches, lf_credit.orders, lf_credit.bridge_journal,
                                    lf_credit.cuts, lf_credit.postings, lf_credit.balances TO lf_reader;
                """)
                yield writer, observer, row[3]
        finally:
            try:
                if (data / "postmaster.pid").exists():
                    run("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")
            finally:
                os.environ.clear()
                os.environ.update(saved)
