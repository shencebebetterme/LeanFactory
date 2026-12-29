"""Independent arithmetic on captured CPU values and Anvil balance snapshots."""
from __future__ import annotations

from fractions import Fraction
import json
from math import exp, fsum, log
from pathlib import Path
import struct

from .projects import Failure

HEAD = "lm_head.weight"
KINDS = ("expected", "other")
ATOL = 2e-6
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def expect(condition, message):
    if not condition:
        raise Failure(message)


def read(path: Path):
    def obj(items):
        expect(len(items) == len(dict(items)), f"duplicate member in {path.name}")
        return dict(items)

    return json.loads(path.read_bytes(), object_pairs_hook=obj)


def matrix(shape, values):
    n, m = shape
    expect(len(values) == n and all(len(row) == m for row in values), f"expected {n}x{m}")
    return values


def distance(xs, ys):
    return float(max(abs(x - y) for a, b in zip(xs, ys, strict=True)
                     for x, y in zip(a, b, strict=True)))


def head(folder: Path):
    def f32(word):
        return Fraction(struct.unpack("<f", struct.pack("<I", word))[0])

    ranks = read(folder / "restore.json")["ranks"]
    expect(len(ranks) == 2, "expected two DCP ranks")
    rows = []
    for rank in ranks:
        bits = rank[HEAD]["bits"]
        rows.extend([[f32(x) for x in bits[i:i+4]] for i in range(0, len(bits), 4)])
    return matrix((16, 4), rows)


def projection(xs, weights):
    return [[sum(a * b for a, b in zip(row, w, strict=True)) for w in weights] for row in xs]


def nll(row, target):
    expect(type(target) is int and 0 <= target < len(row), "bad active target")
    top = max(row)
    return float(top - row[target]) + log(fsum(exp(float(x - top)) for x in row))


def measurements(folder: Path, sft: dict, exporter):
    """Never use the reported scalar loss as an input to the recalculation."""
    llama = exporter.tensor_file(folder / "llama.safetensors")
    peft = exporter.tensor_file(folder / "peft.safetensors")
    targets = sft["trace"]["shifted_labels"]
    active = [i for i, t in enumerate(targets) if t != -100]
    length = len(targets)
    expect(length == 17 and len(active) == sft["trace"]["num_items_in_batch"] == 7,
           "wrong number of supervised tokens")
    packed = matrix((length, 4), llama["packed_hidden"])
    split = matrix((length, 4), llama["separate_hidden"])
    hidden_error = distance(packed, split)
    expect(hidden_error <= ATOL, "separate and packed hidden states disagree")
    points = [dict(index=i, target=targets[i]) for i in active]
    reports = {}
    weights = {}
    for name in KINDS:
        weights[name] = head(folder / name)
        logits = matrix((length, 16), llama[name])
        reference = matrix((length, 16), peft[name + "_unmerged"])
        exact = projection(packed, weights[name])
        errors = dict(peftVsLlama=distance(reference, logits),
                      exactVsLlama=distance(exact, logits),
                      exactVsPeft=distance(projection(split, weights[name]), reference))
        losses = [nll(logits[i], targets[i]) for i in active]
        for point, loss in zip(points, losses, strict=True):
            point[name] = round(loss, 8)
        [scalar] = llama[name + "_loss"]
        errors["loss"] = abs(float(scalar) - fsum(losses) / len(losses))
        expect(max(errors.values()) <= ATOL, f"{name} CPU comparison failed: {errors}")
        reports[name] = dict(loss=round(float(scalar), 10),
                             errors={k: round(v, 12) for k, v in errors.items()})
    changed = [[i, j] for i, row in enumerate(weights["expected"]) for j, w in enumerate(row)
               if w != weights["other"][i][j]]
    expect(changed and all(j == 2 for _, j in changed), "wrong differing coordinates")
    expect(abs(reports["expected"]["loss"] - reports["other"]["loss"]) > 0.1, "no loss gap")
    return dict(checkpoints=reports, supervised=points, differingWeights=changed, atol=ATOL,
                hiddenError=round(hidden_error, 12), logitsPerHead=length * 16)


def word(value):
    n = int(value, 16 if value.startswith("0x") else 10)
    expect(0 <= n < 2**256, "expected one ABI word")
    return f"{n:064x}"


def transfer(log_row, move, index, block, tx):
    expect(log_row["address"] == move["token"] and log_row["logIndex"] == hex(index)
           and log_row["blockHash"] == block and log_row["transactionHash"] == tx
           and log_row["removed"] is False and log_row["data"] == "0x" + word(move["amount"])
           and log_row["topics"] == [TRANSFER, "0x" + word(move["from"]), "0x" + word(move["to"])],
           f"wrong Transfer log at index {index}")


def movements(folder: Path):
    d = read(folder / "destination.json")
    order = read(folder / "order.json")
    origin = read(folder / "origin.json")
    o = order["order"]
    choice, fill, paid, refund = order["events"]
    who = choice["recipient"]
    full, short = d["full"], d["short"]
    expect(full["tx"] == short["tx"] and full["block"] != short["block"]
           and full["gatewayCode"] != short["gatewayCode"]
           and full["tokenCode"] == short["tokenCode"] == origin["tokenCode"],
           "expected the same transaction in two distinct local worlds")
    expect(fill["transfer"] == full["moved"] and fill["call"]["timestamp"] == full["timestamp"]
           and fill["call"]["balance"] == full["before"]["balance"]
           and fill["call"]["allowance"] == full["before"]["allowance"], "unlinked delivery")
    results = {}
    for name, snap in d.items():
        [seen] = read(folder / f"{name}.json")["execution"]["transactions"]
        tx, receipt = seen["transaction"], seen["receipt"]
        units = int(o["units"]) - int(name == "short")
        expect(tx["hash"] == snap["tx"] and tx["blockHash"] == snap["block"] and
               tx["from"] == snap["moved"]["from"] and tx["to"] == fill["call"]["to"] and
               int(tx["chainId"], 16) == int(snap["moved"]["chainId"]) == 10 and
               snap["moved"] == dict(fill["transfer"], amount=str(units)), "wrong destination")
        transfer(receipt["logs"][1], snap["moved"], 1, snap["block"], snap["tx"])
        expect(snap["before"] == dict(allowance=o["units"], balance="1500", beneficiary="0", supply="1500")
               and snap["after"] == dict(balance=str(1500-units), allowance=str(int(o["units"])-units),
                                         beneficiary=str(units), supply="1500"), "unbalanced delivery")
        results[name] = dict(block=snap["block"], received=units, remaining=int(snap["after"]["allowance"]))
    cap, reward = int(o["cap"]), int(o["minimum"])
    expect(origin["chainId"] == 1 and origin["status"] == "0x1"
           and origin["data"] == "0x9db32a8f" + word(who) + word(o["maker"])
           and origin["before"] == dict(escrow=str(cap), maker="0", recipient="0", supply=str(cap))
           and origin["after"] == dict(escrow="0", maker=str(cap-reward),
                                       recipient=str(reward), supply=str(cap)), "unbalanced settlement")
    for i, (log_row, event, payee, qty) in enumerate(zip(
            origin["logs"], (paid, refund), (who, o["maker"]), (reward, cap-reward), strict=True)):
        move = event["transfer"]
        expect(move["to"] == payee and move["amount"] == str(qty)
               and move["chainId"] == "1", "wrong origin transfer")
        transfer(log_row, move, i, origin["blockHash"], origin["transactionHash"])
    return dict(worlds=results, transaction=full["tx"], units=int(o["units"]), escrow=cap,
                paid=reward, refunded=cap-reward, resolverBytes=(len(order["response"]["result"])-2)//2)


def head_gradient(weights, hidden, labels, n):
    """Derivative of mean masked softmax cross entropy using the recorded final hidden states."""
    derivative = [[0.0] * 4 for _ in weights]
    losses = []
    for scores, x, y in zip(projection(hidden, weights), hidden, labels, strict=True):
        if y == -100:
            continue
        losses.append(nll(scores, y))
        top = max(scores)
        terms = [exp(float(s - top)) for s in scores]
        total = fsum(terms)
        for j, term in enumerate(terms):
            residual = term / total - int(j == y)
            for k, feature in enumerate(x):
                derivative[j][k] += residual * float(feature)
    expect(0 < n == len(losses), "wrong DDP denominator")
    return [[value / n for value in row] for row in derivative], fsum(losses) / n


def ddp(folder, trace, window, exporter):
    tensors = exporter.tensor_file(folder / "ddp.safetensors")
    expect(window == dict(bin_supervised=[2, 4, 3, 0], global_count=9, steps=2,
                          update=True, valid=True, world=2), "different window")
    labels = trace["trace"]["shifted_labels"]
    expect(tensors["expected.hidden"] == tensors["other.hidden"], "unexpected encoder change")
    shapes = {HEAD: (16, 4), "model.embed_tokens.weight": (16, 4), "model.norm.weight": (4,)}
    layer = "model.layers.0."
    shapes.update({layer + n + ".weight": (4,) for n in ("input_layernorm", "post_attention_layernorm")})
    shapes.update({layer + "self_attn." + n + "_proj.weight": (4, 4) for n in "qkvo"})
    shapes.update({layer + "mlp." + n + "_proj.weight": z
                   for n, z in (("down", (4, 8)), ("gate", (8, 4)), ("up", (8, 4)))})
    reports = {}
    for name in KINDS:
        hidden = matrix((len(labels), 4), tensors[name + ".hidden"])
        grad, loss = head_gradient(head(folder / name), hidden, labels, window["global_count"])
        observed_loss, mean = tensors[name + ".loss"]
        loss_error = max(abs(float(observed_loss) - loss), abs(float(mean) - loss))
        head_error = distance(grad, tensors[name + ".ddp." + HEAD])
        errors = {}
        for key, shape in shapes.items():
            def rows(branch):
                data = tensors[name + "." + branch + "." + key]
                if len(shape) == 1:
                    return matrix((1, shape[0]), [data])
                return matrix(shape, data)
            errors[key] = distance(rows("ddp"), rows("independent"))
        largest = max(errors.values())
        expect(max(largest, loss_error, head_error) <= ATOL, f"{name} DDP mismatch")
        reports[name] = dict(gradientTensors=len(errors), maxGradientError=round(largest, 12),
                             loss=round(float(observed_loss), 10), recomputedLossError=round(loss_error, 12),
                             recomputedGradientError=round(head_error, 12))
    return dict(window=window, checkpoints=reports)
