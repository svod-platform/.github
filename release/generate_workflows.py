#!/usr/bin/env python3
"""Generate files ready to review/copy; never modify a source checkout."""
from argparse import ArgumentParser
from pathlib import Path
import shutil
from svod_release import inventory

parser = ArgumentParser(description=__doc__)
parser.add_argument("--root", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
base = Path(__file__).parent
template = (base / "release.yml.in").read_text()
crates = inventory(args.root, [])
for crate in crates.values():
    relational = crate.name == "svod-relational"
    repo = "svod-plugin-graphql" if relational else crate.name
    dest = args.output / repo / ".github"
    (dest / "workflows").mkdir(parents=True, exist_ok=True)
    (dest / "scripts").mkdir(exist_ok=True)
    workflow = template
    for key, value in {
        "PACKAGE": crate.name,
        "MANIFEST": "relational/Cargo.toml" if relational else "Cargo.toml",
        "PREFIX": "relational-v" if relational else "v",
        "REPO": repo,
    }.items():
        workflow = workflow.replace(f"@{key}@", value)
    name = "release-relational.yml" if relational else "release.yml"
    (dest / "workflows" / name).write_text(workflow)
    shutil.copyfile(base / "svod_release.py", dest / "scripts" / "svod_release.py")
    print(f"{repo}/.github/workflows/{name}: {crate.name} ({crate.tag})")
