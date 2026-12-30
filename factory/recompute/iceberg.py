"""Replay all three reader plans with a path-keyed ledger of physical Parquet positions."""

from .common import Record, require, same


def _rows(rows):
    return [[r["file"], r["pos"], r["amount"]] for r in rows]


def _measure(record: Record):
    raw, view = record.raw, record.view
    paths = [f["path"] for f in raw["files"]]
    data = {(path, j): value for path, f in zip(paths, raw["files"], strict=True)
            for j, value in enumerate(f["values"])}
    q = raw["query"]
    age = {f["path"]: f["seq"] for f in raw["files"]}
    opened = {i for task in view["tasks"] for i in task["deletes"]}
    active = {paths[p["file"]] for p in view["tasks"]}
    loaded, deleted = [], set()
    for i, d in enumerate(raw["deletes"]):
        require(d["seq"] <= view["sequence"], "delete beyond the Iceberg snapshot")
        for file_id, pos in d["targets"]:
            key = paths[file_id], pos
            require(key in data, "unknown target position")
            if i in opened:
                loaded.append(key)
            if age[key[0]] <= d["seq"]:
                deleted.add(key)
    require(sorted(loaded) == sorted((paths[i], j) for i, j in view["loaded"]),
            "task attachments disagree with loaded positions")

    scan, answer = [], []
    for (path, pos), amount in data.items():
        require(age[path] <= view["sequence"], "data beyond the Iceberg snapshot")
        if amount is None or amount < q["minimum"]:
            continue
        file_id = paths.index(path)
        row = [file_id, pos, amount]
        in_range = file_id >= q["fromFile"]
        if in_range and (path, pos) not in deleted:
            answer.append(row)
        if (in_range or not q["pushdown"]) and path in active and (path, pos) not in loaded:
            scan.append(row)
    require(same(sorted(_rows(view["scan"])), scan), "scan differs from attached masks")
    require(same(sorted(_rows(view["duck"])), answer), "DuckDB differs from full snapshot")
    selected = [r for r in scan if r[0] >= q["fromFile"]]
    page, expected = selected[:q["limit"]], answer[:q["limit"]]
    require(same(page, _rows(view["page"])), "ordered page differs from scan prefix")
    require(same(expected, _rows(view["duckPage"])), "DuckDB page differs from snapshot")
    require(record.status == int(selected != answer), "position delete verdict")
    return dict(scheduled=sorted(active), openedDeleteFiles=sorted(opened),
                positions=[r[:2] for r in selected], expected=[r[:2] for r in answer],
                resurrected=[r[:2] for r in selected if (paths[r[0]], r[1]) in deleted],
                page=[r[:2] for r in page], amounts=[r[2] for r in page])


def evaluate(records: list[Record]) -> dict:
    post, current, pushed = records
    for r in (current, pushed):
        for key in ("snapshot", "files", "deletes"):
            require(same(post.raw[key], r.raw[key]), "different Iceberg table inputs")
        require(same(dict(post.raw["query"], pushdown=True), r.raw["query"]), "different logical query")
    require(not post.raw["query"]["pushdown"], "expected post-filter control")
    runs = [_measure(r) for r in records]
    require([d["openedDeleteFiles"] for d in runs] == [[0], [0], []], "opened Iceberg delete files")
    require([d["resurrected"] for d in runs] == [[], [], [[1, 2]]], "resurrected Iceberg identities")
    require(all(d["amounts"] == [8, 8] for d in runs), "page values changed")
    require([d["page"] for d in runs] == [[[1, 3], [1, 4]], [[1, 3], [1, 4]], [[1, 2], [1, 3]]],
            "page identities changed")
    data_seq = post.view["files"][1]["seq"]
    require(data_seq == post.view["deletes"][0]["seq"], "missing same-commit position deletion")
    return dict(snapshot=post.raw["snapshot"]["id"], sameSequence=data_seq, runs=runs)
