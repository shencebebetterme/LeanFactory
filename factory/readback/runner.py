"""Reissue pinned originals and controlled variants before reading their Lean definitions."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..certificates import sha
from ..crosscheck import recordings
from ..paired import bound_file
from ..projects import HERE, Failure, check_revision, command, equal_json, parse_json, read_json, read_lock
from ..scorecard import additional, reports
from ..variants import GENERATORS, PAIRS, generate
from ..variants.runner import emit
from . import MODELS
from .literal import distinguish
from .proof import check, modules


def inputs(label, spec, sources, changes, profile, published):
    """Bind names and statuses to the same primary and variant reports as the CLI tests."""
    if published is not None and (
            published["sources"] != {k: sha(v) for k, v in sources.items()} or
            published["baselineSHA256"] != profile["proofSHA256"]):
        raise Failure(f"{label} has different original sources")
    for name, path, case, _ in recordings(label, spec):
        digest = (profile["proofSHA256"] if name == "FactoryReplay"
                  else profile["standalone"][name + ".lean"]["sha256"])
        if (case.emit != spec.case.emit or case.verify != spec.case.verify or
                case.verify_status != case.emit_status):
            raise Failure(f"unexpected issuer or verifier for {label}/{name}")
        yield name, sources[path], case.emit_status, digest, path
    variants = published["variants"] if published is not None else ()
    for row, binding in zip(changes, variants, strict=True):
        if (row.tag != binding["tag"] or sha(row.raw) != binding["inputSHA256"] or
                not equal_json(row.status, binding["exit"])):
            raise Failure(f"{label} changed variant {row.tag}")
        yield row.tag, row.raw, row.status, binding["certificate"]["sha256"], None


def source_cases(folder, label, work, compared, profile, published):
    """Bind raw JSON and variants to the same recordings for both kinds of replay."""
    spec = PAIRS[label]
    if label in GENERATORS:
        sources, changes = generate(folder, label, compared, work / "originals")
    else:
        sources, changes = {}, ()
        for _, path, _, _ in recordings(label, spec):
            data = bound_file(folder, path)
            if sha(data) != compared[path]:
                raise Failure(f"{path} disagrees with the capture manifest")
            sources[path] = data
    return inputs(label, spec, sources, changes, profile, published)


def scalar_count(value):
    if type(value) is dict:
        return sum(map(scalar_count, value.values()))
    if type(value) is list:
        return sum(map(scalar_count, value))
    if value is None or type(value) in (bool, int, str):
        return 1
    raise Failure("expected exact integers, strings, booleans and nulls")


def compare_rows(expected, outputs):
    """Preserve types and order. Also require a unique match for every readback within a command."""
    if len(outputs) != len(expected) or not expected:
        raise Failure("missing or unexpected projected records")
    for i, row in enumerate(outputs):
        matches = [j for j, value in enumerate(expected) if equal_json(row, value)]
        if matches != [i]:
            raise Failure(f"wrong or ambiguous record R{i+1}")


def one(label, project, root, out, compared, profile, published):
    spec, model = PAIRS[label], MODELS[label]
    folder = root / project.name
    if published is not None and (project.name != published["project"] or project.revision != published["revision"]):
        raise Failure(f"unbound project for {label}")
    check_revision(folder, project)
    command(folder, "lake", "build")
    rows, files, expected, samples = [], {}, [], []
    extra_names, attached = getattr(model, "EXTRAS", ()), []
    with TemporaryDirectory(prefix="lf-readback-") as tmp:
        work = Path(tmp).resolve()
        cases = source_cases(folder, label, work, compared, profile, published)
        for i, (tag, raw, status, digest, path) in enumerate(cases, 1):
            value = model.project(parse_json(raw, tag))
            payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            fields = model.reconstruct(value)
            if extra_names:
                attached.append(model.extra_values(value))
            if type(fields) not in (dict, list) or not equal_json(value, parse_json(payload, tag)):
                raise Failure(f"projection changed during reconstruction for {label}/{tag}")
            _, _, source = emit(folder, work, spec, raw, f"issue{i}", status)
            if sha(source) != digest:
                raise Failure(f"fresh proof differs for {label}/{tag}")
            files[f"R{i}.json"], files[f"R{i}.lean"] = raw, source
            samples.append((source, fields))
            expected.append(value)
            rows.append(dict(tag=tag, path=path, exit=status, theorem=f"aligned{i}",
                             inputSHA256=sha(raw), proofSHA256=sha(source),
                             projectionSHA256=sha(payload), scalars=scalar_count(value)))
        code = modules(label, spec.anchor, samples, extra_names=extra_names, attached=attached,
                       observe=getattr(model, "observable", distinguish))
        outputs, axioms = check(folder, work, code, len(samples), len(extra_names))
        compare_rows(expected, outputs)
    check_revision(folder, project)
    files.update({name + ".lean": text.encode() for name, text in code.items()})
    files["projections.json"] = (json.dumps(outputs, sort_keys=True, indent=2) + "\n").encode()
    dest = out / label
    dest.mkdir()
    for name, raw in files.items():
        (dest / name).write_bytes(raw)
    n = len(rows)
    return dict(project=project.name, revision=project.revision, record=spec.anchor.record,
                inputs=rows, context=list(extra_names), equalities=n * (1 + len(extra_names)),
                equalityAxioms=axioms, separations=n * (n - 1) // 2,
                modules={k: sha(v.encode()) for k, v in code.items()},
                projectionsSHA256=sha(files["projections.json"]))


def run(root, dest, labels, jobs, reference):
    labels = tuple(labels)
    if not labels or jobs < 1 or len(set(labels)) != len(labels) or not set(labels).issubset(MODELS):
        raise Failure("select distinct known experiments with positive concurrency")
    pins = {p.name: p for p in read_lock()}
    _, live = reports()
    profiles = additional(live)
    variants = read_json(HERE / "evidence/variants.json")
    if set(variants) != set(GENERATORS):
        raise Failure("incomplete variant references")
    dest.mkdir()

    def work(label):
        project = pins[PAIRS[label].project]
        result = one(label, project, root, dest, live[project.name]["compared"], profiles[label], variants.get(label))
        if reference is not None and not equal_json(result, reference.get(label)):
            raise Failure(f"readback differs for {label}")
        return result

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        report = dict(zip(labels, pool.map(work, labels), strict=True))
    with (dest / "report.json").open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, sort_keys=True)
        out.write("\n")
    return report
