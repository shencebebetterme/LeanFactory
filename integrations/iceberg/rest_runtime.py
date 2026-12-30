"""Install or verify the optional loopback Apache Iceberg REST fixture."""

from pathlib import Path

from .formats import decode, read, require
from .runtimes import JARS, SPARK, verified


def classpath(*, install=False):
    import pyspark
    require(pyspark.__version__ == SPARK, "unexpected Spark dependency set")
    deps = decode(read(Path(__file__).resolve().with_name("rest-jars.json")))
    paths = [verified(JARS.parent / "rest" / Path(coord).name, checksum, coord, install=install)
             for coord, checksum in deps["maven"].items()]
    base = Path(pyspark.__file__).resolve().parent / "jars"
    paths.extend(verified(base / name, checksum) for name, checksum in deps["spark"].items())
    return [str(p) for p in paths]


if __name__ == "__main__":
    print("Verified", len(classpath(install=True)), "REST fixture dependencies.")
