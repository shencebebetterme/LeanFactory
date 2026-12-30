"""Install or verify the pinned JVM artifacts in an operator-owned directory."""

import argparse
from hashlib import file_digest
import os
from pathlib import Path
from shutil import copyfileobj
from tarfile import open as open_tar
from tempfile import TemporaryFile
from urllib.request import urlopen

from ..formats import new_directory, require

FLINK, ICEBERG = "1.20.6", "1.10.2"
COMPILER = "ecj-3.39.0.jar"
# Apache's PyPI binary libraries distribution. Never run its setup scripts.
BUNDLE = ("https://files.pythonhosted.org/packages/8a/f2/"
          "e8c79b50132d4d304bd3e25c447ceccd202147e5ce991a253657b5f90745/"
          "apache_flink_libraries-1.20.6.tar.gz")
BUNDLE_SHA = "7a234407daa291a4dbf2fc034343bbf16d648ba9c8f7f59a64b78e9205066c7b"
LIB = {
    "flink-dist-1.20.6.jar": "7a2fcfb51afbc3813189c1ce38ca88b10aac81ddb872d78eab1815a398a1a068",
    "flink-connector-files-1.20.6.jar": "60add5fe888352d0161ae336ccd916b9e56f0a9c0643ac5340ca71e0ced8a69c",
    "flink-table-api-java-uber-1.20.6.jar": "6b95d67c08bb425c24ed09730808dc3e656329dbf9a90455c731536efd608051",
    "flink-table-runtime-1.20.6.jar": "688cda19098cea391294de89c2bdbc1afb83fcb0864d63df0d085384dd1e78ab",
    "log4j-api-2.25.3.jar": "e886682920fa0fb9d6eb6395dcb4de088443f8646c89c5e5846e168e327f406f",
    "log4j-core-2.25.3.jar": "362b7fcb65b73aa46cc4bc53abf4eb216f444a83b5d1a037cb6fdfff0ae9f0f9",
    "log4j-slf4j-impl-2.25.3.jar": "f835ac2bf1a895d5e687b4ebf238bff05316dd672e572dff235024b6e320bcc9",
}
MAVEN = {
    "org/apache/iceberg/iceberg-flink-runtime-1.20/1.10.2/iceberg-flink-runtime-1.20-1.10.2.jar":
        "dc22b11a501cbf8551bfccb34ef787fd44060b4f57048cd469aee1e7e9a60483",
    "org/apache/hadoop/hadoop-client-api/3.4.2/hadoop-client-api-3.4.2.jar":
        "607c0299f4df33013bd0a0f37c8cf255c635bbaddd247b8fec68c210cc17d19f",
    "org/apache/hadoop/hadoop-client-runtime/3.4.2/hadoop-client-runtime-3.4.2.jar":
        "18d071c7f72f8a946677b398a57af9c7afa2dd41a81023c310f99373fec200b3",
    "org/eclipse/jdt/ecj/3.39.0/ecj-3.39.0.jar":
        "01f5a92ac19bb2b3bf85e295a68f2c73c264369109158b566ce9b490af982948",
}
JARS = LIB | {Path(key).name: checksum for key, checksum in MAVEN.items()}


def verified(cache):
    root = cache.resolve(strict=True)
    require(root.is_dir() and os.pathsep not in str(root), "invalid JVM cache directory")
    require({p.name for p in root.iterdir()} == JARS.keys(), "unexpected cache contents")
    for name, expected in JARS.items():
        item = root / name
        require(not item.is_symlink() and item.is_file(), "expected a regular jar")
        with item.open("rb") as f:
            require(file_digest(f, "sha256").hexdigest() == expected, "runtime digest mismatch for " + name)
    return root


def download(url, expected, output, limit):
    with urlopen(url, timeout=120) as response:
        require(response.url == url, "unexpected download redirect")
        while block := response.read(1 << 20):
            require(output.tell() + len(block) <= limit, "oversized download")
            output.write(block)
    output.seek(0)
    require(file_digest(output, "sha256").hexdigest() == expected, "download digest mismatch")
    output.seek(0)


def install(cache):
    with new_directory(cache) as target:
        with TemporaryFile(dir=target) as bundle:
            download(BUNDLE, BUNDLE_SHA, bundle, 232_000_000)
            with open_tar(fileobj=bundle, mode="r:gz") as archive:
                for name in LIB:
                    entry = archive.getmember(f"apache_flink_libraries-{FLINK}/deps/lib/{name}")
                    require(entry.isfile() and entry.size <= 128 << 20, "invalid library member")
                    with archive.extractfile(entry) as src, (target / name).open("xb") as out:
                        copyfileobj(src, out)
        for key, sha in MAVEN.items():
            with (target / Path(key).name).open("x+b") as out:
                download("https://repo.maven.apache.org/maven2/" + key, sha, out, 40 << 20)
        verified(target)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--install", action="store_true", help="explicitly download into a new directory")
    args = cli.parse_args()
    try:
        if args.install:
            install(args.cache)
        verified(args.cache)
    except Exception as exc:
        cli.error(str(exc))
    print(f"Verified {len(JARS)} artifacts for Flink {FLINK} and Iceberg {ICEBERG}.")


if __name__ == "__main__":
    main()
