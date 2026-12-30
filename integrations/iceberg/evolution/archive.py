"""The capture contains data only. No command lines, import names or Lean terms."""

from ..formats import (MAX_BATCH_BYTES, MAX_DOCUMENT, check_result, decode,
                       digest, fields, identical, label, read, require, write)
from .layout import validate

FORMAT = "iceberg-column-capture-v1"
ROLES = {"pyiceberg": "pyiceberg", "duckdb": "duckdb", "spark": "spark-iceberg-row",
         "by-name": "duckdb-parquet-union-by-name"}


def save(folder, snapshot, layout, observations):
    assets = {}
    for key, data in {"snapshot": snapshot, "layout": layout, **observations}.items():
        path = folder / (key + ".json")
        write(path, data, limit=MAX_DOCUMENT)
        assets[key] = digest(read(path))
    write(folder / "capture.json", dict(format=FORMAT, binding=snapshot["binding"], assets=assets,
                                       readers={k: label(v) for k, v in observations.items()}))


def load(folder):
    from upgrade_format import validate_result

    require(folder.is_dir() and not folder.is_symlink(), "expected a capture directory")
    data = read(folder / "capture.json", 1 << 20)
    meta = fields(decode(data), "format", "binding", "assets", "readers")
    require(meta["format"] == FORMAT and type(meta["assets"]) is dict and type(meta["readers"]) is dict,
            "unknown capture format")
    readers = meta["readers"]
    require({"pyiceberg", "duckdb"} <= readers.keys() <= ROLES.keys() and
            set(meta["assets"]) == {"snapshot", "layout", *readers}, "missing reader or unknown role")
    expected = {key + ".json" for key in meta["assets"]} | {"capture.json"}
    require({p.name for p in folder.iterdir()} == expected, "missing or unexpected capture files")
    total = len(data)
    assets = {}
    for name, checksum in meta["assets"].items():
        raw = read(folder / (name + ".json"))
        total += len(raw)
        require(total <= MAX_BATCH_BYTES and digest(raw) == checksum, "capture file mismatch for " + name)
        assets[name] = decode(raw)
    snapshot, layout = assets.pop("snapshot"), assets.pop("layout")
    require(identical(snapshot["binding"], meta["binding"]), "capture binding mismatch")
    physical, summary = validate(snapshot, layout, control="by-name" in readers)
    types = {c["name"]: c["type"] for c in snapshot["inventory"]["columns"]}
    for name, obs in assets.items():
        check_result(obs, snapshot)
        validate_result(obs, snapshot, types)
        require(label(obs) == readers[name] and obs["engine"] == ROLES[name], "reader identity mismatch")
    return snapshot, physical, summary, assets, digest(data)
