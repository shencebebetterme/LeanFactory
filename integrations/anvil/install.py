"""Install only the pinned Anvil test executable and optional private Linux loader."""

from __future__ import annotations

import argparse
import base64
from hashlib import sha256, sha512
from io import BytesIO
from pathlib import Path
import platform
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

PACKAGE = "https://registry.npmjs.org/@foundry-rs/anvil-linux-amd64/-/anvil-linux-amd64-1.7.1.tgz"
INTEGRITY = "+XmShybEaxfCrr0OUUZwYEy2OnYZt5pHH9TzBtLv3+VrK0O/ANuNSVEahqNhKHlgX7GRJ59383ofNhxkRWIYTg=="
BINARY = "10c1c727d6c1de973aeb160e59875b9a9a23464d6e74149ee8abb30b3500311b"
COMMIT = "4072e48705af9d93e3c0f6e29e93b5e9a40caed8"
DEBIAN = "https://deb.debian.org/debian/pool/main/g/glibc/libc6_2.36-9+deb12u14_amd64.deb"
ARCHIVE = "ba4f88f73dbc3ae9055f3c20f4523bfdbaf1ad13ff95e258924f77d20b4fbedf"
LIBS = {
    "ld-linux-x86-64.so.2": "02bcda52c1a5dfc236f94d9e5255b4a0e26347d8a372a5223b650e31f291ce3c",
    "libc.so.6": "6b4a45352fd0c540a9c7c718f35ce8c8e46a4e482f9d3885a910c32d1a0e1421",
    "libm.so.6": "7f2ca87f652f56b094462474b076749e90e689d0ecb9cb63c7679820b271b4e7",
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def host():
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "this exercise pins the Linux x86-64 Anvil build and checks local IPC process IDs")


def fetch(url):
    with urlopen(url, timeout=90) as reply:
        return reply.read(64 << 20)


def install(out, compatibility):
    host()
    data = fetch(PACKAGE)
    require(sha512(data).digest() == base64.b64decode(INTEGRITY), "Anvil archive digest mismatch")
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
        files = {"anvil": archive.extractfile("package/bin/anvil").read()}
    if compatibility:
        data = fetch(DEBIAN)
        require(sha256(data).hexdigest() == ARCHIVE, "libc archive digest mismatch")
        with TemporaryDirectory() as tmp:
            deb = Path(tmp) / "libc6.deb"
            deb.write_bytes(data)
            member = subprocess.check_output(["ar", "p", deb, "data.tar.xz"])
        with tarfile.open(fileobj=BytesIO(member), mode="r:xz") as archive:
            for lib in LIBS:
                files[lib] = archive.extractfile("./lib/x86_64-linux-gnu/" + lib).read()
    expected = {"anvil": BINARY, **LIBS}
    for name, payload in files.items():
        require(sha256(payload).hexdigest() == expected[name], "unexpected binary " + name)
    out.mkdir(mode=0o700)
    for name, payload in files.items():
        path = out / name if name == "anvil" else out / "compat" / name
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as target:
            target.write(payload)
        path.chmod(0o700)


def command(root, tools, env):
    """Also accept the identical pinned binaries from the wallet test checkout."""
    host()
    if tools:
        binary, compat = tools / "anvil", tools / "compat"
    else:
        modules = root / "lean-wallet-calls/integration/evm/node_modules"
        binary = modules / "@foundry-rs/anvil-linux-amd64/bin/anvil"
        compat = modules / ".anvil-runtime"
    require(binary.is_file() and sha256(binary.read_bytes()).hexdigest() == BINARY,
            "install the pinned Anvil binary with integrations.anvil.install and pass --tools")
    argv = [binary]
    check = subprocess.run([*argv, "--version"], capture_output=True, env=env, timeout=10)
    if check.returncode:
        require(compat.is_dir() and set(p.name for p in compat.iterdir()) == LIBS.keys(),
                "run integrations.anvil.install with --compat on older glibc hosts")
        for name, digest in LIBS.items():
            require(sha256((compat / name).read_bytes()).hexdigest() == digest, "unexpected loader " + name)
        argv = [compat / "ld-linux-x86-64.so.2", "--library-path", compat, binary]
        check = subprocess.run([*argv, "--version"], capture_output=True, env=env, timeout=10)
    require(check.returncode == 0 and COMMIT.encode() in check.stdout, "unexpected Anvil build")
    return argv


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compat", action="store_true", help="private loader for glibc older than 2.35")
    args = parser.parse_args()
    install(args.out, args.compat)
    print("Pinned Anvil executable ready")
