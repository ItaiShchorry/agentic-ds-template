# scripts/hooks/_python.sh — bind source + interpreter for THIS worktree.
#
# Sourced by all four hooks; NOT a hook itself — git runs hooks by exact name, so the leading
# underscore and the .sh suffix are what keep this file inert. `SCRIPT_DIR` is set by the
# CALLER, before its `.` line: this file reads it, and under `set -u` sourcing first would
# abort the hook (or, worse, leave `ROOT=/` and miss silently).
ROOT=$(dirname "$(dirname "$SCRIPT_DIR")")     # <project>/scripts/hooks -> <project>

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        # Windows Python uses os.pathsep=';' and reads a leading '/' as drive-relative.
        # MSYS rewrites a POSIX-shaped value into native form on its way to a native process
        # only while the value holds a SINGLE path; once ours carries a ';' it is passed
        # through verbatim and `/c/x/src` silently lands on sys.path as `C:\c\x\src`. Emit a
        # native path so the prepend branch below needs no rewriting to be correct.
        _SEP=';'
        ROOT=$(CDPATH= cd -- "$ROOT" && { pwd -W 2>/dev/null || pwd; })
        ;;
    *) _SEP=':' ;;
esac

# 1. Source binding. This is the fix: whatever interpreter runs, it imports THIS tree.
#    Prepend, never clobber — an existing PYTHONPATH is someone's deliberate choice, and
#    first position satisfies the invariant without discarding it. `${PYTHONPATH:-}` rather
#    than a bare expansion: unset is the common case and `set -u` would abort on it.
_EXISTING=${PYTHONPATH:-}
if [ -n "$_EXISTING" ]; then
    PYTHONPATH="$ROOT/src$_SEP$_EXISTING"
else
    PYTHONPATH="$ROOT/src"
fi
export PYTHONPATH

# 2. Interpreter. Prefer this tree's own venv when it has one — isolating *installed
#    distributions* is the one thing PYTHONPATH cannot do, and is the only reason to make one. The PATH fallback is load-bearing, not laziness: CI's `types` and `unit` jobs
#    pip-install into the runner's ambient Python with no .venv, and so does a fresh clone
#    before `python -m venv`. `command -v ... ||` keeps that line `set -e`-safe.
if [ -x "$ROOT/.venv/bin/python" ]; then
    PY="$ROOT/.venv/bin/python"
elif [ -x "$ROOT/.venv/Scripts/python.exe" ]; then
    PY="$ROOT/.venv/Scripts/python.exe"
else
    PY=python
    command -v "$PY" >/dev/null 2>&1 || PY=python3
fi
