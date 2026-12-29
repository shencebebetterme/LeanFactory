"""Check guide paths and manual-workflow policy for the locked workspace.

Run from the hub with the workspace path. PyYAML adds optional syntax validation.
"""
from pathlib import Path
import argparse

from .catalog import ENTRIES
from .projects import HERE, Failure, read_lock


def check(root: Path, yaml_module):
    projects = read_lock()
    folders = [HERE]
    for project in projects:
        folder = root / project.name
        guide = folder / ENTRIES[project.name][0]
        if not guide.is_file():
            raise Failure(f"missing source link {guide}")
        if project.group in ("new", "extended"):
            folders.append(folder)
            if not (folder / "scripts/check.sh").is_file():
                raise Failure(f"missing local suite in {folder}")

    if yaml_module:
        count = 0
        for folder in folders:
            for path in (folder/".github/workflows").glob("*"):
                if path.suffix not in (".yml", ".yaml"):
                    continue
                data = yaml_module.load(path.read_text(), Loader=yaml_module.BaseLoader)
                if not isinstance(data, dict) or list(data.get("on", {})) != ["workflow_dispatch"]:
                    raise Failure(f"{path} must be manual only")
                count += 1
        print(f"Validated {count} manual workflows")
    print(f"Validated {len(projects)} guide paths and {len(folders)-1} local suite paths")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--yaml", action="store_true", help="also check workflow YAML using PyYAML")
    opts = cli.parse_args()
    if opts.yaml:
        import yaml
    else:
        yaml = None
    check(opts.root, yaml)
