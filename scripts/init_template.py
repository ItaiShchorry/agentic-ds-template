"""scripts/init_template.py — turn a fresh copy of the template into your project.

    python scripts/init_template.py --name "Churn Radar" --package churn_radar [--install-hooks]

What it does, once, in place:
1. Renames `src/template_pkg/` to `src/<package>/`.
2. In every text file of the repo (not .git/, not virtualenvs or caches): replaces
   `template_pkg` with the package name, `{{PACKAGE}}` with the package name and
   `{{PROJECT_NAME}}` with the project name.
3. With `--install-hooks`: points `core.hooksPath` at scripts/hooks (what scripts/new_pr.sh also
   does on every branch it creates). The hooks refuse every commit on `main`, so commit this
   script's result first and install them after (or let new_pr.sh do it).
4. Lists the `FILL` markers left for you, by file. They are the project-specific slots.

Stdlib only. `--dry-run` prints what would change and touches nothing. Refuses to run twice
(no `src/template_pkg/` left) and refuses a package name that is not a Python identifier.
"""

from __future__ import annotations

import argparse
import keyword
import re
import subprocess
import sys
from pathlib import Path

OLD_PKG = "template_pkg"
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"}
SKIP_DIRS |= {"node_modules", ".agent", "tmp"}
TEXT_SUFFIXES = {".md", ".py", ".toml", ".yml", ".yaml", ".json", ".sh", ".txt", ".cfg", ".ini"}
TEXT_NAMES = {"tdd", "pre-commit", "pre-push", "commit-msg", "post-checkout", "CODEOWNERS"}
TEXT_NAMES |= {".gitignore", ".gitattributes", "LICENSE"}
FILL_RE = re.compile(r"\bFILL\b")


def _text_files(root: Path) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]) or not path.is_file():
            continue
        if rel.parts[0] == "data" and rel.name != "README.md":  # data is never ours to rewrite
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in TEXT_NAMES:
            out.append(path)
    return out


def _check_package(name: str) -> str | None:
    if not name.isidentifier() or keyword.iskeyword(name):
        return f"--package {name!r} is not a valid Python identifier"
    if name != name.lower():
        return f"--package {name!r} should be lower case (PEP 8 package names)"
    if name == OLD_PKG:
        return f"--package {name!r} is the template's own placeholder"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--name", required=True, help='human-readable name, e.g. "Churn Radar"')
    parser.add_argument("--package", required=True, help="import name, e.g. churn_radar")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--install-hooks", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    root: Path = args.root.resolve()
    if (err := _check_package(args.package)) is not None:
        print(f"init_template: {err}. Remedy: pass a lower-case identifier.", file=sys.stderr)
        return 2
    old_dir, new_dir = root / "src" / OLD_PKG, root / "src" / args.package
    if not old_dir.is_dir():
        print(
            f"init_template: {old_dir} not found; the template is already initialised. "
            "Remedy: run it on a fresh copy of the template.",
            file=sys.stderr,
        )
        return 2
    if new_dir.exists():
        print(f"init_template: {new_dir} already exists. Remedy: remove it first.", file=sys.stderr)
        return 2

    me = Path(__file__).resolve()
    pairs = [
        (OLD_PKG, args.package),
        ("{{PACKAGE}}", args.package),
        ("{{PROJECT_NAME}}", args.name),
    ]
    changed: list[str] = []
    for path in _text_files(root):
        if path.resolve() == me:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        new = text
        for old, value in pairs:
            new = new.replace(old, value)
        if new != text:
            changed.append(path.relative_to(root).as_posix())
            if not args.dry_run:
                path.write_text(new, encoding="utf-8", newline="")
    if not args.dry_run:
        old_dir.rename(new_dir)
    verb = "would change" if args.dry_run else "changed"
    print(f"init_template: {verb} {len(changed)} file(s); src/{OLD_PKG} -> src/{args.package}")

    if args.install_hooks and not args.dry_run:
        prefix = subprocess.run(
            ["git", "rev-parse", "--show-prefix"], cwd=root, capture_output=True, text=True
        )
        if prefix.returncode != 0:
            print("init_template: not a git repo; run `git init` first, then re-run hooks setup.")
        else:
            hooks = f"{prefix.stdout.strip()}scripts/hooks"
            subprocess.run(["git", "config", "core.hooksPath", hooks], cwd=root, check=True)
            print(f"init_template: core.hooksPath = {hooks}")

    fills: dict[str, int] = {}
    for path in _text_files(root):
        if path.resolve() == me:
            continue
        try:
            n = len(FILL_RE.findall(path.read_text(encoding="utf-8")))
        except UnicodeDecodeError:
            continue
        if n:
            fills[path.relative_to(root).as_posix()] = n
    print(f"init_template: {sum(fills.values())} FILL slot(s) left for you:")
    for rel, n in fills.items():
        print(f"  {n:3}  {rel}")
    if not args.dry_run:
        print(
            "init_template: next: `git add -A && git commit -m 'Initialise from template'` on "
            "main, then `sh scripts/new_pr.sh plan bootstrap` (it installs the hooks)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
