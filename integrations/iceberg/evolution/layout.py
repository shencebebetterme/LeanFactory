"""Validate a field-ID capture and the exact inputs of the existing Iceberg checker."""

from pathlib import Path
import sys

from ..formats import SNAPSHOT, check_snapshot, fields, identical, require

FORMAT = "iceberg-evolution-v1"
LIMIT_FIELDS = 16
LIMIT_SCHEMAS = 128
LIMIT_FILES = 128
LIMIT_ROWS = 16384
LIMIT_CELLS = 65536
LIMIT_COMMITS = 512


def use_repository(workspace):
    """Import only the operator-selected code checkout, never the input directory."""
    repo = workspace.resolve(strict=True) / "lean-iceberg"
    scripts = repo / "scripts"
    for name in ("accept", "upgrade_format", "verify"):
        path = scripts / (name + ".py")
        require(path.is_file(), "use --root pointing to the parent of lean-iceberg")
        if name in sys.modules:
            require(Path(sys.modules[name].__file__).resolve() == path.resolve(),
                    "already imported a different verifier")
    sys.dont_write_bytecode = True
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    return repo


def history(schemas):
    from upgrade_format import validate_columns
    from verify import array, integer

    known, previous, names = {}, {}, {}
    for schema in array(schemas, 1, LIMIT_SCHEMAS):
        fields(schema, "id", "columns")
        sid = integer(schema["id"], 0, 2**31 - 1)
        require(sid > max(known, default=-1), "expected increasing schema IDs")
        columns = array(schema["columns"], 1, LIMIT_FIELDS)
        validate_columns(columns, [], dict(columns=[c["name"] for c in columns], predicates=[]))
        current = {c["id"]: c for c in columns}
        require(previous.keys() <= current.keys(), "dropped fields or reused IDs are unsupported")
        for fid, c in current.items():
            name = c["name"]
            require(names.setdefault(name.casefold(), name) == name, "ambiguous name across schemas")
            if fid in previous:
                old = previous[fid]
                require(c["type"] == old["type"] and c["required"] == old["required"],
                        "changed type or requiredness")
            elif previous:
                require(fid > max(previous) and not c["required"],
                        "additions must be fresh, optional top-level fields")
        known[sid] = current
        previous = current
    return known


def chronology(commits, schemas, sequence, snapshot):
    from verify import array, integer

    seen, versions = set(), {}
    for i, commit in enumerate(array(commits, 1, LIMIT_COMMITS), 1):
        fields(commit, "sequence", "snapshotId", "schemaId")
        sid = integer(commit["snapshotId"], 1)
        require(integer(commit["sequence"], 1) == i and sid not in seen,
                "expected complete ordered append history")
        schema = integer(commit["schemaId"], 0, 2**31-1)
        require(schema in schemas and schema >= versions.get(i-1, 0), "missing or regressed write schema")
        seen.add(sid)
        versions[i] = schema
    require(len(versions) == sequence and commits[-1]["snapshotId"] == snapshot and
            versions[sequence] == max(schemas), "expected the current snapshot at the current schema")
    return versions


def relevant(order, schema, target, control):
    """Only read selected field IDs. A control must not pull unrelated customer values."""
    from verify import array, integer

    ids = [integer(x, 1, 2**31-1) for x in array(order, len(schema), len(schema))]
    require(set(ids) == schema.keys(), "physical IDs do not match the file's write schema")
    wanted = {c["id"] for c in target}
    if control:
        names = {c["name"]: c for c in target}
        for c in schema.values():
            if c["name"] in names:
                require(c["id"] in wanted, "the name control needs the original ID in the query too")
                require(c["type"] == names[c["name"]]["type"],
                        "the name control requires the same scalar type for a reused name")
    return [schema[k] for k in ids if k in wanted]


def project(columns, rows, target):
    indexes = {c["id"]: i for i, c in enumerate(columns)}
    selected = [indexes.get(c["id"]) for c in target]
    require(all(i is not None or c["required"] is False for i, c in zip(selected, target)),
            "required field has no physical source")
    return [[r[i] if i is not None else None for i in selected] for r in rows]


def conflict(schema, columns, rows, target):
    """Find a concrete name swap. Null in both outputs would be uninformative."""
    by_id = {c["id"]: i for i, c in enumerate(target)}
    by_name = {c["name"]: i for i, c in enumerate(target)}
    present = set(schema)
    labels = {c["name"] for c in schema.values()}
    for j, c in enumerate(columns):
        if c["name"] not in by_name:
            continue
        kept, added = by_id[c["id"]], by_name[c["name"]]
        if target[kept]["name"] in labels or target[added]["id"] in present:
            continue
        if c["type"] != target[added]["type"]:
            continue
        for pos, row in enumerate(rows):
            if row[j] is not None:
                return dict(offset=pos, physicalIndex=j, keptIndex=kept, addedIndex=added,
                            originalName=c["name"], keptName=target[kept]["name"], keptID=c["id"],
                            newID=target[added]["id"], byID=[row[j], None], byName=[None, row[j]])
    return None


def validate(snapshot, layout, *, control):
    from upgrade_format import validate_row, validate_snapshot
    from verify import array

    check_snapshot(snapshot)
    inv = snapshot["inventory"]
    require(snapshot["format"] == SNAPSHOT and inv["partitionBy"] == [] and inv["deletes"] == [],
            "only unpartitioned data-only snapshots")
    types = validate_snapshot(snapshot)
    fields(layout, "format", "binding", "schemas", "commits", "files")
    require(layout["format"] == FORMAT and identical(snapshot["binding"], layout["binding"]),
            "layout belongs to another capture")
    schemas = history(layout["schemas"])
    versions = chronology(layout["commits"], schemas, inv["sequence"], snapshot["binding"]["snapshotId"])
    target, latest = inv["columns"], schemas[max(schemas)]
    require(max(schemas) == inv["schemaId"] and
            identical(target, [c for c in latest.values() if c["name"] in types]),
            "selected fields differ from the current schema")
    for m in inv["manifests"]:
        require(m["content"] == "data" and m["removed"] == 0 and m["seq"] in versions,
                "expected append-only v2 data manifests")
    raw, summary, witness = [], [], None
    size = len(array(inv["files"], 1, LIMIT_FILES))
    require(len(inv["manifests"]) <= LIMIT_FILES, "too many manifests")
    count = 0
    for index, (source, f) in enumerate(zip(array(layout["files"], size, size), inv["files"], strict=True)):
        fields(source, "path", "order", "rows")
        require(f["path"] == source["path"] and f["seq"] in versions, "file identity mismatch")
        sid = versions[f["seq"]]
        selected = relevant(source["order"], schemas[sid], target, control)
        n = len(f["rows"])
        count += n
        require(count <= LIMIT_ROWS and count * len(target) <= LIMIT_CELLS,
                "evolution replay exceeds the row or cell budget")
        rows = array(source["rows"], n, n)
        for r in rows:
            validate_row(r, [c["type"] for c in selected])
            require(all(x is not None or not c["required"] for x, c in zip(r, selected)),
                    "required physical field is null")
        require(identical(project(selected, rows, target), f["rows"]), "field-ID projection mismatch")
        raw.append((selected, rows))
        index_by_id = {c["id"]: c for c in selected}
        changes = []
        for c in target:
            old = index_by_id.get(c["id"])
            name = old["name"] if old is not None else None
            if name != c["name"]:
                changes.append(dict(id=c["id"], current=c["name"], source=name,
                                    action="renamed" if old else "missing-optional"))
        summary.append(dict(path=f["path"], schemaId=sid, records=n, changes=changes))
        if witness is None:
            example = conflict(schemas[sid], selected, rows, target)
            if example is not None:
                witness = dict(file=index, path=f["path"], **example)
    return raw, dict(files=summary, physicalRows=count, nameReuse=witness)
