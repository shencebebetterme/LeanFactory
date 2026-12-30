"""Project checked replays into the three industrial directory controls."""
from .certificates import sha
from .joins import ARCHIVE, FORWARD, PAYMENTS
from .projects import HERE, Failure, equal_json, read_json
from .recompute.sources import compact


def require(ok, message):
    if not ok:
        raise Failure(f"inconsistent industrial view: {message}")


def weights(run, fault):
    """A word is stale in a release. This is not a count of incorrect model outputs."""
    differences = run["differences"]
    require(len(differences) == fault["differingWords"] == 1 and fault["servedMatch"] is True
            and run["outputs"] == fault["servedWords"] and run["weights"] == fault["residentWords"],
            "weight count")
    word = differences[0]
    first = fault["first"]
    require(equal_json(word, dict(version=first["version"], rank=first["rank"], part=first["part"],
                                  row=first["sourceRow"], col=first["col"], expected=first["wanted"],
                                  received=first["found"], previous=first["found"] == first["previous"])),
            "weight identity")
    require(word["previous"] and word["expected"] != word["received"]
            and list(dict.fromkeys(run["tokens"])) == run["versions"]
            and word["version"] in run["tokens"], "release sequence")
    return [dict(version=v, word=word if v == word["version"] else None, outputs=run["outputs"])
            for v in run["tokens"]]


def pages(runs, observed):
    require(len(runs) == len(observed) == 3, "reader count")
    rows = []
    for i, (run, sample) in enumerate(zip(runs, observed, strict=True)):
        require(equal_json(run["page"], [r[:2] for r in sample["page"]]) and
                equal_json(run["amounts"], [r[2] for r in sample["page"]]) and
                equal_json(run["resurrected"], [r[:2] for r in sample["resurrected"]]) and
                equal_json(run["page"], run["positions"][:len(run["page"])]) and
                bool(sample["loaded"]) == bool(run["openedDeleteFiles"]) and
                equal_json(sample["accepted"], not run["resurrected"]) and
                (sample["sameAmounts"] is True) and equal_json(run["expected"], runs[0]["expected"]),
                f"Iceberg scan {i + 1}")
        rows.append(dict(positions=[row[1] for row in run["page"]], amounts=run["amounts"],
                         masks=len(run["openedDeleteFiles"]), returned=[r[1] for r in run["resurrected"]]))
    return rows


def payments(report, examples):
    comparison = examples["comparison.json"]
    require(report["inputs"]["BridgeGood"]["inputSHA256"] == comparison["bridgeSha256"]
            and report["revisions"] ==
            {"lean-cctp": comparison["cctp"], "lean-stablecoin-ledger": comparison["ledger"]},
            "bridge revision")
    policy = examples["good.json"]["policy"]
    registry = {o["id"]: o["payer"] for o in policy["orders"]}
    rows = []
    for suffix, file in PAYMENTS.items():
        label = file.removesuffix(".json")
        alias = "Merchant" + suffix
        record = report["inputs"][alias]
        require(record["path"] == "examples/forwarding/records/" + file
                and record["inputSHA256"] == report["forwarding"]["files"][file]
                and record["proofSHA256"] == sha(report["forwarding"]["proofs"][alias].encode())
                and record["exit"] == 0, label + " certificate")
        book = examples[file]
        final = book["frames"][-1]["posted"]
        summary = comparison[label]
        require(summary["merchantAccepted"] is True and equal_json(final, summary["posted"])
                and sum(final) == comparison["credited"] and book["policy"]["token"] == policy["token"]
                and book["policy"]["chainId"] == policy["chainId"], label + " book")
        actual = {}
        for order, amount in zip(book["policy"]["orders"], final, strict=True):
            require(order["due"] == amount, label + " amount")
            actual[order["id"]] = (order["payer"], amount)
        require(len(actual) == len(final) and actual.keys() == registry.keys(), label + " registry")
        changes = []
        for key, expected in sorted(registry.items()):
            payer, amount = actual[key]
            if expected != payer:
                changes.append(dict(order=key, expectedPayer=expected, actualPayer=payer))
            rows.append(dict(ledger=label, order=key, expected=expected, paidBy=payer, amount=amount))
        require(equal_json(changes, summary["mismatches"]), label + " attribution")
    return rows


def industrial_views():
    def read(key):
        return read_json(HERE / f"evidence/{key}.json")
    recorded, computed = read("readback"), read("recompute")
    profiles = {item["label"]: item for item in read("profiles")["profiles"]}
    for key in ("weight-sync", "iceberg"):
        require(computed[key]["readbackSHA256"] == sha(compact(recorded[key]))
                and recorded[key]["revision"] == profiles[key]["revision"], key)
        pair = profiles[key]["pair"]
        for meta, row in zip(recorded[key]["inputs"], (profiles[key], pair, pair["fault"]), strict=True):
            require(len(row["inputs"]) == 1 and row["inputs"][0]["path"] == meta["path"]
                    and row["inputs"][0]["sha256"] == meta["inputSHA256"]
                    and meta["proofSHA256"] == row["proofSHA256"], meta["path"])
    credit = read("credit")
    examples = {}
    require(set(credit["forwarding"]["files"]) == set(ARCHIVE), "forwarding sources")
    for file, digest in credit["forwarding"]["files"].items():
        path = FORWARD / "records" / file
        require(sha(path.read_bytes()) == digest, file)
        examples[file] = read_json(path)
    main = profiles["iceberg"]
    cases = (main, main["pair"], main["pair"]["fault"])
    return dict(
        sync=weights(computed["weight-sync"]["facts"]["runs"][2],
                     profiles["weight-sync"]["pair"]["fault"]["observation"]),
        lake=pages(computed["iceberg"]["facts"]["runs"], [r["observation"] for r in cases]),
        payments=payments(credit, examples))
