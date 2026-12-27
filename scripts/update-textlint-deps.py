"""Check textlint's exact versions and lockfile inputs without fetching packages.

The existing nix run .#update-textlint-deps entry point is now read-only.
Nix verifies each tarball against the lockfile when building .#textlint.
"""

import argparse
import json
from pathlib import Path


def check(root):
    folder = root / "nix/textlint"
    manifest = json.loads((folder / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((folder / "package-lock.json").read_text(encoding="utf-8"))
    packages = lock["packages"]
    direct = manifest["dependencies"]
    if not direct or direct != packages[""]["dependencies"]:
        raise ValueError("package.json and package-lock.json disagree on direct dependencies")
    # importNpmLock rewrites direct dependencies to file: URLs before npm sees them.
    for name, version in direct.items():
        if packages[f"node_modules/{name}"]["version"] != version:
            raise ValueError(f"expected an exact lockfile pin for {name} at {version}")
    for path, package in packages.items():
        if path and (not package.get("resolved") or not package.get("integrity")):
            raise ValueError(f"{path} needs a resolved URL and integrity hash")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check only (now the default)")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="checkout root (default: cwd)")
    args = parser.parse_args()
    try:
        check(args.root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(f"invalid textlint dependencies: {exc}")
    print("textlint dependency pins and lockfile inputs agree")


if __name__ == "__main__":
    main()
