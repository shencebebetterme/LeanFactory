"""Local synthetic RPC endpoints shared by the integration tests."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import select
import subprocess

from factory.acceptance.protocol import require
from factory.projects import HERE as HUB

HERE = Path(__file__).resolve().parent


@contextmanager
def local_chains(root, kind, tools):
    """Node only receives the tool paths, never a database or production RPC setting."""
    proc = subprocess.Popen(["node", HERE / "ganache.mjs", root, kind], cwd=HUB, env=tools,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        require(select.select([proc.stdout], [], [], 180)[0], "local Ganache setup timed out")
        line = proc.stdout.readline()
        require(line, "local Ganache setup failed, check the pinned contract dependencies")
        urls = json.loads(line)
        require(len(urls) == 2 and all(re.fullmatch(r"http://127\.0\.0\.1:\d+", u) for u in urls),
                "expected two loopback providers")
        yield {"LF_SOURCE_RPC": urls[0], "LF_DESTINATION_RPC": urls[1]}
        proc.communicate(timeout=30)
        require(proc.returncode == 0, "incomplete local RPC exercise")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
