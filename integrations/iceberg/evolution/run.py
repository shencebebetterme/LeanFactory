"""Produce or independently verify a capture-bound proof for a reader comparison."""

from ..formats import check_result, decode, digest, identical, new_directory, read, require, write
from . import archive, proof

EXIT = {"accepted": 0, "refuted": 1, "no-difference": 3}


def replay(repo, folder, *, control=False, out=None, verify=None, metadata=None, external=None):
    require((out is None) != (verify is None), "choose --out or --verify")
    snapshot, physical, summary, observations, binding = archive.load(folder)
    require(not control or "by-name" in observations, "capture the name-only control first")
    roles = [k for k in archive.ROLES if k in observations and (k != "by-name" or control)]
    if external is not None:
        # Keep the name-only control last. Its extra theorem is position-specific.
        raw = read(external)
        observations["external"] = check_result(decode(raw), snapshot)
        roles.insert(len(roles) - int(control), "external")
    if metadata is not None:
        from .readers import recheck
        recheck(metadata, snapshot, folder)
        if out is not None:
            require(not out.resolve().is_relative_to(metadata.resolve().parent.parent),
                    "output must be outside the table")
    report, certificate, sources = proof.generate(
        repo, snapshot, physical, summary, [observations[k] for k in roles], binding, control=control)
    if external is not None:
        certificate = f"-- external-sha256 {digest(raw)}\n".encode() + certificate
        require(len(certificate) <= proof.MAX_PROOF, "certificate exceeds the size limit")
    if verify is not None:
        require(verify.is_dir() and not verify.is_symlink() and
                {p.name for p in verify.iterdir()} == {"result.json", "acceptance.lean"},
                "expected a complete proof directory")
        require(read(verify / "acceptance.lean", proof.MAX_PROOF) == certificate,
                "certificate differs from trusted regeneration")
    proof.kernel(sources, certificate)
    if metadata is not None:
        recheck(metadata, snapshot, folder)
    require(archive.load(folder)[-1] == binding, "capture changed during verification")
    if external is not None:
        require(read(external) == raw, "external reader changed during verification")
    status = ("no-difference" if control else "accepted") if report["accepted"] else "refuted"
    result = dict(report, format="iceberg-evolution-result-v1", verified=True, status=status,
                  accepted=status == "accepted", control=control, checked=roles, evolution=summary,
                  proof="acceptance.lean", proofSHA256=digest(certificate), captureSHA256=binding,
                  sourceRechecked=metadata is not None)
    if external is not None:
        result["externalSHA256"] = digest(raw)
    if verify is not None:
        prior = decode(read(verify / "result.json"))
        require(identical(prior, result), "report mismatch, use the original source recheck mode")
    else:
        with new_directory(out, folder) as stage:
            with (stage / "acceptance.lean").open("xb") as stream:
                stream.write(certificate)
            write(stage / "result.json", result)
    return result
