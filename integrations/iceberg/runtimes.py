"""Verify or explicitly install pinned Maven artifacts for the live examples."""

from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryFile
from urllib.request import urlopen

from .formats import require

SPARK = "3.5.8"
ARTIFACT = "iceberg-spark-runtime-3.5_2.12"
JARS = Path(__file__).resolve().parent / ".venv" / "jars"
HASHES = {
    "1.9.2": "c40ae0a8e2673bb5c01951b7d15aae2224a534f8331f4274ce2082776116a044",
    "1.10.2": "c562d482dcd16b666e808b755469fbc4b2604284b41622c9d87e2c02b7cc6c5f",
}


def jar(version, *, install=False):
    expected = HASHES[version]
    path = JARS / f"{ARTIFACT}-{version}.jar"
    coordinate = f"org/apache/iceberg/{ARTIFACT}/{version}/{path.name}"
    return verified(path, expected, coordinate, install=install)


def verified(path, expected, coordinate=None, *, install=False):
    if install and not path.exists():
        require(coordinate and coordinate.endswith("/" + path.name), "invalid Maven coordinate")
        url = "https://repo.maven.apache.org/maven2/" + coordinate
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryFile() as tmp:
            with urlopen(url, timeout=120) as response:
                while chunk := response.read(1024 * 1024):
                    require(tmp.tell() + len(chunk) <= 80 * 1024 * 1024, "oversize runtime")
                    tmp.write(chunk)
            tmp.seek(0)
            require(file_digest(tmp, "sha256").hexdigest() == expected, "download digest mismatch")
            tmp.seek(0)
            with path.open("xb") as out:
                while chunk := tmp.read(1024 * 1024):
                    out.write(chunk)
    with path.open("rb") as f:
        require(file_digest(f, "sha256").hexdigest() == expected, "local runtime digest mismatch")
    return path


if __name__ == "__main__":
    for release in HASHES:
        print("Verified", jar(release, install=True).name)
