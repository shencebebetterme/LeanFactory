"""Reconstruct gate/up by global row from worker memory, then replay the basis probes."""
from .common import require


def run(t):
    shape = t["shape"]
    width, size, count = (shape[k] for k in ("width", "blockRows", "world"))
    versions, positions, previous = [], [], {}
    words = served = 0
    divergences = []
    for f in t["frames"]:
        start, stop = f["start"], f["stop"]
        require(start == len(positions) and stop - start == len(f["inputs"]) > 0, "interval coverage")
        version = f["version"]
        require(f["label"] == version and (not versions or versions[-1] < version), "release order")
        versions.append(version)
        positions.extend([version] * (stop - start))
        require([w["rank"] for w in f["workers"]] == list(range(count)), "rank order")
        actual = {}
        for w in f["workers"]:
            rank = w["rank"]
            require(w["ack"] == version, "rank acknowledgement")
            destinations = {}
            for write in w["writes"]:
                part = write["part"]
                require(write["count"] == size and write["src"] == size * rank and
                        write["dst"] == {"gate": 0, "up": size}[part], "write placement")
                for k in range(size):
                    dest = k + write["dst"]
                    require(dest not in destinations, "overlapping copies")
                    destinations[dest] = (part, write["src"] + k)
            fused = w["fused"]
            require(set(destinations) == set(range(2 * size)) and len(fused) == 2 * size, "rank coverage")
            for i, row in enumerate(fused):
                part, row_id = destinations[i]
                require(len(row) == width, "activation width")
                for col, word in enumerate(row):
                    key = (part, row_id, col)
                    require(key not in actual, "duplicate coordinate")
                    actual[key] = word
                    words += 1
                    if word != f[part][row_id][col]:
                        divergences.append(dict(rank=rank, version=version, part=part, row=row_id, col=col,
                                                received=word, expected=f[part][row_id][col],
                                                previous=previous.get(key) == word))
            probes = zip(f["inputs"] + [f["probe"]], w["served"] + [w["holdout"]], strict=True)
            for i, (j, obs) in enumerate(probes):
                require(0 <= j < width and obs == [row[j] for row in fused], "observed projection")
                if i < len(f["inputs"]):
                    served += len(obs)
        require(len(actual) == 2 * count * width * size, "matrix coverage")
        previous = actual
    require(len(positions) == t["numTokens"] > 0, "token coverage")
    return dict(versions=versions, tokens=positions, weights=words, outputs=served, differences=divergences)


def evaluate(records):
    observed = [run(r.view) for r in records]
    for row, result in zip(records, observed, strict=True):
        require(bool(result["differences"]) == bool(row.status), "weight verdict")
    return dict(runs=observed)
