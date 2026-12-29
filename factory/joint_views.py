"""Use the exact joint witnesses in the two interactive directory views."""
from .branch import FORKS, LABELS, RANGE, WALLET, window
from .certificates import sha
from .pair_cases import PAIRS
from .projects import HERE, TOOLCHAIN, Failure, equal_json, read_json, read_lock
from .scan import SOURCES


def require(ok, label):
    if not ok:
        raise Failure(f"inconsistent joint replay at {label}")


def check_views(scan, branch, profiles, live):
    pins = {p.name: p.revision for p in read_lock()}
    for report, module, projects, count in (
        (scan, "Scan", [PAIRS[key].project for key in SOURCES], 6),
        (branch, "Branch", [WALLET.project, RANGE.project], 11),
    ):
        audit = report["audit"]
        require(report["toolchain"] == TOOLCHAIN and report["revisions"] == {k: pins[k] for k in projects}
                and report["proofSourceSHA256"] == sha((HERE / f"examples/{module}.lean").read_bytes())
                and audit["certificates"] == len(report["inputs"]) == count and audit["modules"] == 2
                and audit["theorems"] > 0, module)

    def trio(profile):
        entry = profiles[profile]
        return entry, entry["pair"], entry["pair"]["fault"]

    def same(item, saved, project):
        raw, = saved["inputs"]
        require(item["proofSHA256"] == saved["proofSHA256"] and item["source"] == raw["path"]
                and item["inputSHA256"] == raw["sha256"] == live[project][raw["path"]]
                and equal_json(item["observation"], saved["observation"]), item["source"])

    require(scan["parquetSHA256"] == live["lean-parquet"]["examples/groups.parquet"], "Parquet file")
    for key, (prefix, _) in SOURCES.items():
        for suffix, proof in zip(("Good", "Alt", "Fault"), trio(key), strict=True):
            data = scan["inputs"][prefix + suffix]
            require(data["project"] == PAIRS[key].project, prefix)
            same(data, proof, data["project"])
    values = {label: row["observation"] for label, row in scan["inputs"].items()}
    good, fault = values["ArrowGood"], values["ArrowFault"]
    require(good["selected"] == fault["selected"] == values["ScanGood"]["hits"] and
            not fault["payloadErrors"], "selected rows and payloads")
    children = [dict(parent=a, written=b) for a, b in zip(good["parents"], fault["parents"], strict=True)]
    require([i for i, c in enumerate(children) if c["parent"] != c["written"]] == fault["ownerErrors"],
            "moved children")

    rows = branch["inputs"]
    require(set(rows) == set(LABELS), "Anvil cases")
    runs = []
    for (tag, name), proof in zip(FORKS, trio("wallet-delivery"), strict=True):
        data = rows[tag + "Wallet"]
        same(data, proof, WALLET.project)
        require(data["issuer"] == WALLET.project and equal_json(data["exit"], proof["verified"]), tag)
        wallet = data["observation"]
        for suffix, key, tip in (("Before", "removed", "oldHead"), ("After", "adopted", "newHead")):
            scan_row = rows[tag + suffix]
            path = f"examples/windows/{name}-{key}.json"
            require(scan_row["issuer"] == RANGE.project and scan_row["source"] == path
                    and scan_row["inputSHA256"] == live[WALLET.project][path] and equal_json(scan_row["exit"], 0)
                    and equal_json(scan_row["dataBytes"], [32] * 3)
                    and equal_json(scan_row["observation"], window(wallet[tip] - 2)), tag + suffix)
        runs.append(dict(name=name, wallet=wallet, logs=rows[tag + "After"]["observation"],
                         widths=rows[tag + "After"]["dataBytes"]))
    for label, status, widths in (("Stale", 1, [32] * 3), ("Short", 0, [1, 32, 32])):
        sample = rows[label]
        name = label.lower()
        require(sample["source"] == f"derived/{name}.json" and sample["issuer"] == RANGE.project
                and equal_json(sample["exit"], status) and equal_json(sample["dataBytes"], widths)
                and sample["inputSHA256"] not in live[WALLET.project].values()
                and equal_json(sample["observation"], window(5, cached=label == "Stale")), label)
        runs.append(dict(name=name, wallet=runs[0]["wallet"], logs=sample["observation"],
                         widths=sample["dataBytes"]))
    return dict(children=children, runs=runs)


def joint_views():
    def read(name):
        return read_json(HERE / f"evidence/{name}.json")
    return check_views(read("scan"), read("branch"),
                       {p["label"]: p for p in read("profiles")["profiles"]},
                       {p["name"]: p["compared"] for p in read("recapture")["projects"]})
