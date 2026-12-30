"""Exercise the field-ID upgrade gate with observed, absent and inconsistent external exports."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.projects import HERE
from .formats import decode, digest, read, require


def check(root, dest):
    sample = Path(__file__).resolve().parent / "evolution/sample"
    spark = sample.parent / "spark-sample"
    pin = digest(read(sample / "capture.json"))

    def call(*args, code=0):
        p = subprocess.run([sys.executable, "-EBS", "-m", "integrations.iceberg.columns", "--root", root,
                            *args], cwd=HERE, capture_output=True, timeout=900)
        require(code == p.returncode, f"unexpected status {p.returncode}: {(p.stderr or p.stdout)[-1000:]!r}")

    for name, flags in (("different", ["--candidate", spark / "spark.json"]),
                        ("wrong", ["--expect-capture", "0" * 64]),
                        ("alias", ["--candidate", sample / "layout.json"])):
        call("--capture", sample, *flags, "--out", dest / name, code=2)
        require(not (dest / name).exists(), "published unbound evidence")
    for name, flags, code in (
        ("control", ["--name-control", "--candidate", sample / "spark.json"], 1),
        ("wrong-rows", ["--candidate", sample / "by-name.json"], 1),
        ("missing", ["--waiting", "warehouse", "2.0"], 3),
        ("external", ["--candidate", sample / "duckdb.json"], 0),
    ):
        folder, out = dest / name, dest / (name + "-review")
        call("--capture", sample, *flags, "--expect-capture", pin, "--out", folder)
        call("--input", folder, "--out", out, code=code)
        result = decode(read(out / "result.json"))
        details = result["details"]
        require(details["captureSHA256"] == pin and bool(result.get("snapshots")) == (code == 0),
                "wrong provenance or snapshot projection")
        source = read(out / details["fieldProof"])
        require(digest(source) == details["fieldProofSHA256"] and b"theorem swapped" in source,
                "layout proof missing")
        if code != 3:
            checksum = digest(read(folder / "external.json"))
            require(details["externalSHA256"] == checksum and
                    b"-- external-sha256 " + checksum.encode() in source and
                    details["fieldReaders"][3] == "external", "missing external reader binding")
            if name == "wrong-rows":
                witness = details["checks"][2]["candidate"]["witness"]
                require(b"theorem reader3 : " in source and b"Replay.refuted3" in source and
                        witness["expected"] == 2 and witness["observed"] == 0, "missing counterexample")
            else:
                require(b"theorem origin3" in source, "external result lacks physical origins")
            if name == "control":
                require(b"Valid nameOnly Replay.observed4" in source and b"theorem namesChangeAnswer" in source,
                        "the name-only control bound the wrong observation")
        if name == "external":
            (folder / "external.json").write_bytes(read(sample / "spark.json"))
            call("--input", folder, "--out", dest / "wrong-version", code=2)
            require(not (dest / "wrong-version").exists(), "ignored requested external version")
        print(name, result["status"], flush=True)
    call("--capture", spark, "--name-control", "--out", dest / "decimal")
    call("--input", dest / "decimal", "--out", dest / "decimal-review", code=1)
    case = decode(read(dest / "decimal-review/result.json"))["details"]["checks"][-1]
    require(case["expectedRows"] == 6 and case["candidate"]["observedRows"] == 4 and
            "9007199254740993.25" in case["candidate"]["witness"]["row"],
            "lost fixed-point precision or unexpected Spark SQL control")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", default=HERE.parent, type=Path)
    args = cli.parse_args()
    with TemporaryDirectory() as tmp:
        check(args.root.resolve(), Path(tmp))
