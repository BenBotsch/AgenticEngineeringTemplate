"""Command line interface."""

from __future__ import annotations

import argparse
import sys
import tempfile
from datetime import date
from pathlib import Path

from agentkit.adapters import ConflictError, drift, sync
from agentkit.install import install, modules
from agentkit.landscape import stale
from agentkit.lint import lint


def _check(root: Path, max_age_days: int | None) -> int:
    problems = lint(root)
    if not problems:  # Rendering needs valid sources.
        problems = [f"{name}: out of date, run 'agentkit sync'" for name in drift(root)]
    tools = root / "data/tools.toml"
    if max_age_days is not None and tools.exists():
        problems += stale(tools, max_age_days, date.today())
    print("\n".join(problems) or "All checks passed.")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentkit", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="project directory")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sync", help="write the generated files")
    check = commands.add_parser("check", help="check sources and generated files")
    check.add_argument("--max-age-days", type=int, help="also fail on older tool entries")
    commands.add_parser("modules", help="list the modules")
    add = commands.add_parser("install", help="copy modules into another project")
    add.add_argument("target", type=Path)
    add.add_argument("--modules", default="", help="comma-separated, optional for an update")
    add.add_argument(
        "--keep", action="append", default=[], metavar="FILE", help="keep your version of a file"
    )
    add.add_argument("--dry-run", action="store_true", help="only report what would change")
    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    try:
        if args.command == "check":
            return _check(root, args.max_age_days)
        if args.command == "sync":
            print("\n".join(sync(root)) or "Nothing to do.")
        elif args.command == "modules":
            for name, module in modules(root).items():
                print(f"{name:13} {module['description']}")
        else:
            with tempfile.TemporaryDirectory() as staging:
                selected = args.modules.split(",") if args.modules else []
                target, keep = args.target.resolve(), args.keep
                report = install(root, target, selected, Path(staging), keep, args.dry_run)
            if args.dry_run:
                print("Dry run, nothing was written.")
            print("\n".join(report) or "Nothing to do.")
    except ConflictError as error:
        print(
            "Nothing was written. These files exist with other content:\n"
            f"{error}\n"
            "Move a hand edit into its source, then delete the file and run again.",
            file=sys.stderr,
        )
        return 1
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyError as error:
        print(f"error: missing key {error} in a source file", file=sys.stderr)
        return 1
    return 0
