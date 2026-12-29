"""Run the same adversarial certificate audit for selected project checkouts."""
from pathlib import Path

from .certificates import check_one
from .profiles import PROFILES, check_profile
from .projects import Failure, check_revision, command, equal_json
from .scorecard import additional, reports


def select_profile(projects, profile):
    if profile in ("all", "primary"):
        return projects
    matches = [p for p in projects if p.name == PROFILES[profile].project]
    if not matches:
        raise Failure(f"profile {profile!r} requires {PROFILES[profile].project}")
    return matches


def same_record(observed, expected, label):
    if not equal_json(observed, expected):
        raise Failure(f"fresh evidence differs from the committed record for {label}")


class Selection:
    def __init__(self, root: Path, profile: str, artifacts: Path | None):
        self.root = root
        self.profile = profile
        self.artifacts = artifacts
        self.main, captures = reports()
        self.extra = additional(captures)
        if artifacts is not None:
            artifacts.mkdir()

    def run(self, project):
        name = project.name
        folder = self.root / name
        check_revision(folder, project)
        rows = []
        if self.profile in ("all", "primary"):
            main = check_one(self.root, project, self.artifacts)
            same_record(main, self.main[name], name)
            rows.append(dict(label="primary", issued=0, verified=0, proofSHA256=main["proof"]["sha256"],
                             controlSHA256=main["control"]["sha256"]))
        else:
            command(folder, "lake", "build")
        for label, item in PROFILES.items():
            if item.project != name or self.profile not in ("all", label):
                continue
            extra = check_profile(self.root, {name: project}, label, self.artifacts)
            same_record(extra, self.extra[label], label)
            row = dict(label=label, issued=extra["issued"], verified=extra["verified"],
                       proofSHA256=extra["proofSHA256"], controlSHA256=extra["control"]["sha256"])
            if extra["rejection"]:
                row["faultProofSHA256"] = extra["rejection"]["proofSHA256"]
            if "pair" in extra:
                pair = extra["pair"]
                row.update(peerProofSHA256=pair["proofSHA256"], contrastSHA256=pair["contrast"]["sha256"],
                           faultInputSHA256=pair["fault"]["sha256"])
                if "proofSHA256" in pair["fault"]:
                    row["faultProofSHA256"] = pair["fault"]["proofSHA256"]
            if "standalone" in extra:
                row["standaloneCount"] = len(extra["standalone"])
            if related := extra.get("pair", {}).get("related"):
                row["related"] = [dict(path=x["path"], inputSHA256=x["sha256"], proofSHA256=x["proofSHA256"],
                                       issued=x["issued"], verified=x["verified"], resultHolds=x["resultHolds"],
                                       routingRefuted=x["routingRefuted"]) for x in related["items"]]
                row["relatedProofSHA256"] = related["audit"]["sha256"]
            rows.append(row)
        check_revision(folder, project)
        if not rows:
            raise Failure(f"no certificate paths for {name}")
        return dict(name=name, revision=project.revision, paths=rows)
