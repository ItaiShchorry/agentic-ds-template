"""scripts/autopilot.py — chain orchestrator sessions, one fresh context per wave.

plan/PARALLEL_GUIDE.md §Next-step prompt; role card docs/agents/ORCHESTRATOR.md. Each session
reads the next-prompt file, runs one wave (or design session), rewrites the file, and exits.
This loop starts the next session with whatever the last one wrote, and does not stop on its
own (non-stop by design). Non-stop mode, with the real runner:
  - --max-sessions defaults to 0 (unlimited); a positive count ends the run as `max-sessions`.
  - Each fresh session gets a STATE SWEEP block (open PRs, unfinished worktrees) before the prompt.
  - A session that ends its turn with the wave unfinished (an unnamed new open PR, or the prompt
    unchanged) is resumed with --resume, up to --max-resumes in a row; with no session id, or the
    resumes used up, a fresh session follows.
  - A STOP prompt gets one re-fire (REFIRE_PROMPT). A second STOP is final: the loop polls the
    file every --stop-poll-minutes and starts a fresh session when it changes. A STOP before the
    first session polls at once. With --stop-poll-minutes 0 the loop exits as `stop` after the
    one re-fire.
  - A failed session (exit other than 124) does not stop the loop and does not count toward the
    breaker. The third in a row, a `gh` that fails after its retries, and two timeouts that leave
    the prompt unchanged write an alert line, wait --stop-poll-minutes and go on. With
    --stop-poll-minutes 0 they stop the loop as `session-failed (exit N)`, `pr-check-failed` and
    `timeout-stuck`.
  - An expired login cannot be fixed by waiting: a failed session whose log ends on a login error,
    or a failed `gh` while `gh api user` says bad credentials or not logged in, writes an alert
    line and stops the run as `auth-expired (claude)` or `auth-expired (gh)`. A non-stop run
    ends only as `no-progress`, `auth-expired` or at a positive --max-sessions.
  - --no-progress-sessions sessions that exit 0 or time out and change neither the repo
    fingerprint nor the prompt text (failed sessions are skipped: neither counted nor resetting)
    stop the loop as `no-progress` and write a line to .agent/HUMAN_ALERT.md.
  - Run-wait. A session that leaves only running jobs pending (scripts/run_jobs.py)
    writes a prompt whose first line is `WAIT-RUNS`; the lines after it are the prompt to run on a
    change. The loop then polls the job registry every --run-poll-minutes (default 10) and the
    prompt file, and starts a fresh session when a job's status changes, a running job's process
    is dead, a running job's log turns stale for the first time, or the prompt file changes. The
    waits are not sessions: they never count toward --no-progress-sessions and never trip
    `timeout-stuck` or the STOP re-fire. `WAIT-RUNS` with no running job runs as a normal prompt.
    The legacy loop waits the same way. The sweep carries a RUN JOBS block.
The final line `autopilot: <n> session(s), stopped: <reason>` is read by a machine watchdog.
With nonstop off (tests, an injected runner or lister) the legacy loop runs: it stops when the
file's first line is STOP, the file is unchanged after a session, a session fails, the wave is
visibly unfinished, or --max-sessions (a count, not a time bound) is hit.

Pause: the loop sleeps --pause-seconds (default 300) between every pair of sessions, so the
machine cools down. Timeout: a session killed on the timeout (exit 124) does not stop the loop.
The next session starts after the pause from whatever the prompt file says now; the unfinished-
wave and unchanged checks are skipped for it. Two timeouts in a row that leave the prompt
unchanged stop the loop as `timeout-stuck`. In legacy mode any other non-zero exit stops it.

Unfinished wave: a PR the session opened that is still open afterwards must be named as `#<n>`
at the start of a line of the prompt the session wrote (a branch left unmerged on purpose,
`#81 awaiting human merge: ...`); otherwise the loop stops
rather than start the next wave on top of half-done work. Non-stop
mode resumes the session instead of stopping.

Usage limit: a session that ends on the subscription limit (`"api_error": "usage_limit_reached"`
in its JSON log) is not a failure. The runner sleeps until the reset the message names
("resets 2pm (Europe/Berlin)", plus LIMIT_MARGIN_S; at once when that time has just passed;
FALLBACK_LIMIT_WAIT_S when it names none) on the wall clock, so standby does not stretch the
wait, then resumes that same session with --resume, whose context holds the half-done work, up
to --limit-waits times. With no session id to resume it stops: a
fresh rerun would start from the stale prompt. --resume-session <id> starts the loop by
resuming a session that was interrupted some other way (it needs a non-STOP prompt file).

Logs: each run writes to a directory of its own, .agent/autopilot/<YYYYmmdd-HHMMSS>/, so a new
run never overwrites the last one's session-NNN.json.

    python scripts/autopilot.py                           # from the project root
    python scripts/autopilot.py --resume-session <id>    # finish an interrupted session first
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

PROMPT_PATH = Path(".agent") / "next_prompt.md"
LOG_DIR = Path(".agent") / "autopilot"
STOP = "stop"
UNFINISHED = "unfinished-wave"
PR_CHECK_FAILED = "pr-check-failed"
TIMEOUT_STUCK = "timeout-stuck"
DEFAULT_PAUSE_S = 300.0
TIMEOUT_EXIT = 124
DEFAULT_SESSION_TIMEOUT_HOURS = 12.0
# `claude -p` stops background tasks 10 minutes after the last turn unless this is 0, so a
# worker that slipped into the background would die mid-hook. Lifting the ceiling is why a
# session needs the default timeout above.
SESSION_ENV = {"CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0"}
USAGE_LIMIT = "usage_limit_reached"
DEFAULT_LIMIT_WAITS = 8
LIMIT_MARGIN_S = 120.0
# 8 x 1 h outlasts a 5-hour session window even when no reset time could be parsed.
FALLBACK_LIMIT_WAIT_S = 3600.0
# A stated reset this recently past means "any moment now" (a resume that came too early).
JUST_PASSED = timedelta(hours=1)
SLEEP_CHUNK_S = 300.0
RESUME_PROMPT = (
    "This session was interrupted before it finished and can continue now. Continue the task "
    "from where you stopped. Check git and gh state first: work may be half-committed or "
    "half-merged, and subagents in flight when it stopped may not have finished. Then finish "
    "the task as originally instructed, including rewriting .agent/next_prompt.md."
)
NO_PROGRESS = "no-progress"
WAIT_RUNS = "WAIT-RUNS"
DEFAULT_RUN_POLL_MIN = 10.0
NO_JOB_NOTE = "(autopilot: the prompt says WAIT-RUNS but no job is running; run it now.)"
RESUME_UNFINISHED = (
    "Your session ended its turn with the wave unfinished ({reason}). A headless session ends "
    "when its turn ends, so never end a turn to wait: block on the background task instead. "
    "Check git and gh state, finish the wave, then rewrite .agent/next_prompt.md."
)
REFIRE_PROMPT = (
    "The last session wrote STOP. Under the waiting rule (ORCHESTRATOR.md), STOP is only for "
    "docs/agents/ORCHESTRATOR.md §Reserved items, and only once no unblocked work remains. Do "
    "every unblocked item. Decide every recommendable question (ORCH + an inbox FYI). Keep STOP "
    "as the first line only if a reserved item still blocks everything. The STATE SWEEP and the "
    "STOP file follow."
)
ALERT_PATH = Path(".agent") / "HUMAN_ALERT.md"
PROBE_TIMEOUT_S = 120
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_RESET = re.compile(
    r"resets?\s+(?:at\s+)?(?:(?P<mon>[a-z]{3})[a-z]*\.?\s+(?P<day>\d{1,2}),?\s+(?:at\s+)?)?"
    r"(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?\s*(?P<ampm>am|pm)"
    r"(?:\s*\((?P<tz>[^)]+)\))?",
    re.IGNORECASE,
)

OpenPrs = Callable[[], frozenset[int] | None]
# (running job count, change token); the flag asks the poll to flag stale jobs (run_jobs.poll).
JobsPoll = Callable[[bool], tuple[int, str]]


@dataclass(frozen=True)
class LoopResult:
    sessions: int
    reason: str


def next_action(prompt: Path) -> str | None:
    """The prompt text, or None when there is nothing to run (missing, empty, or STOP)."""
    if not prompt.exists():
        return None
    text = prompt.read_text(encoding="utf-8").strip()
    return None if _is_stop(text) else text


def _is_stop(text: str) -> bool:
    """True for an empty text or one whose first word is STOP."""
    text = text.strip()
    return not text or text.splitlines()[0].split()[0].lower().rstrip(":—-.,;") == STOP


def _is_wait(text: str) -> bool:
    return text.strip().splitlines()[0].strip().upper() == WAIT_RUNS if text.strip() else False


def _wait_body(text: str) -> str:
    body = "\n".join(text.strip().splitlines()[1:]).strip()
    return body or "A job changed. Read the RUN JOBS block of the sweep and act on it."


def _safe_poll(jobs: JobsPoll, flag: bool) -> tuple[int, str] | None:
    """One registry poll; an unreadable registry is logged and counts as no change."""
    try:
        return jobs(flag)
    except Exception as exc:
        print(f"autopilot: run registry unreadable ({exc}); no change assumed", flush=True)
        return None


def _jobs_running(jobs: JobsPoll | None) -> bool:
    got = _safe_poll(jobs, False) if jobs is not None else None
    return got is not None and got[0] > 0


def _wait_runs(
    prompt: Path,
    text: str,
    jobs: JobsPoll,
    poll_s: float,
    nap: Callable[[float], None],
    fresh: Callable[[], bool] | None = None,
) -> tuple[str, str] | None:
    """Block while `text` (a WAIT-RUNS prompt) waits on running jobs. Returns (the prompt to run,
    the file text it came from), or None when the file now says STOP. Polls are not sessions.
    `fresh` says a job changed while the last session ran (the poll baseline would hide that)."""
    first = _safe_poll(jobs, False)
    running, token = first if first is not None else (1, None)
    if running == 0:
        return f"{NO_JOB_NOTE}\n{_wait_body(text)}", text
    if fresh is not None and fresh():
        return _wait_body(text), text
    print(
        f"autopilot: {WAIT_RUNS}: {running} running job(s); polling {poll_s / 60:g} min", flush=True
    )
    while True:
        nap(poll_s)
        now = next_action(prompt)
        if now != text:
            if now is None:
                return None
            return (_wait_body(now) if _is_wait(now) else now), now
        got = _safe_poll(jobs, True)
        if got is None:
            continue
        if token is None:
            token = got[1]  # the first good poll is the baseline
        elif got[1] != token:
            return _wait_body(text), text


def claude_command(prompt_text: str) -> list[str]:
    """A fresh headless session (never --continue/--resume: the point is a clean context)."""
    return ["claude", "-p", prompt_text, "--permission-mode", "auto", "--output-format", "json"]


def resume_command(session_id: str, message: str = RESUME_PROMPT) -> list[str]:
    """Resume one interrupted session headless: its context holds the half-done work."""
    return [
        "claude",
        "-p",
        message,
        "--resume",
        session_id,
        "--permission-mode",
        "auto",
        "--output-format",
        "json",
    ]


def _last_row(log: Path) -> dict[str, Any] | None:
    """The last JSON object row of a session log, or None."""
    if not log.exists():
        return None
    for line in reversed(log.read_text(encoding="utf-8", errors="replace").splitlines()):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            return row
    return None


def session_id(log: Path) -> str | None:
    """The `session_id` of the log's last JSON row, or None."""
    row = _last_row(log)
    sid = row.get("session_id") if row else None
    return sid if isinstance(sid, str) else None


def usage_limit(log: Path) -> tuple[str | None, str] | None:
    """(session id, message) when the session's JSON log ends on the usage limit, else None."""
    row = _last_row(log)
    if row is None or row.get("api_error") != USAGE_LIMIT:
        return None
    return (session_id(log), str(row.get("result", "")))


def _zone(name: str | None, fallback: tzinfo | None) -> tzinfo | None:
    if name is None:
        return fallback
    try:
        return ZoneInfo(name.strip())
    except (ZoneInfoNotFoundError, ValueError):
        return fallback


def seconds_until_reset(message: str, now: datetime) -> float | None:
    """Seconds from `now` to the reset a limit message names ("resets 2pm (Europe/Berlin)",
    "resets Oct 20, 9am", "reset at 2pm"), or None when it names none or an impossible one.
    No zone in the message: `now`'s. A time just passed is imminent (0), not tomorrow's."""
    m = _RESET.search(message)
    if m is None:
        return None
    zone = _zone(m["tz"], now.tzinfo)
    # Wall-clock arithmetic in the reset's zone, then the difference in UTC: across a DST
    # change the wall-clock difference is an hour off.
    wall = now.astimezone(zone).replace(tzinfo=None)
    hour = int(m["hour"]) % 12 + (12 if m["ampm"].lower() == "pm" else 0)
    try:
        target = wall.replace(hour=hour, minute=int(m["minute"] or 0), second=0, microsecond=0)
        if m["mon"] is not None:
            if m["mon"].lower() not in _MONTHS:
                return None
            month = _MONTHS.index(m["mon"].lower()) + 1
            target = target.replace(month=month, day=int(m["day"]))
            if wall - target > timedelta(days=180):
                target = target.replace(year=target.year + 1)
        elif wall - target >= JUST_PASSED:
            target += timedelta(days=1)
    except ValueError:
        return None
    if target <= wall:
        return 0.0
    delta = target.replace(tzinfo=zone).astimezone(UTC) - now.astimezone(UTC)
    return max(delta.total_seconds(), 0.0)


def wall_clock_sleep(seconds: float) -> None:
    """Sleep until `seconds` from now by the wall clock, in chunks: a single time.sleep can
    stretch across standby, so the loop would wake late."""
    deadline = time.time() + seconds
    while (left := deadline - time.time()) > 0:
        time.sleep(min(left, SLEEP_CHUNK_S))


def gh_open_prs() -> frozenset[int] | None:
    """Numbers of the repo's open PRs, or None when `gh` cannot say."""
    cmd = ["gh", "pr", "list", "--state", "open", "--json", "number", "--limit", "200"]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if done.returncode != 0:
            return None
        return frozenset(int(row["number"]) for row in json.loads(done.stdout))
    except (OSError, ValueError, KeyError, TypeError):
        return None


Run = Callable[[list[str]], str | None]


def _run_cmd(cmd: list[str]) -> str | None:
    """stdout of a command, or None on a non-zero exit, a timeout or an OS error."""
    try:
        done = subprocess.run(
            cmd,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=PROBE_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def _json_rows(out: str | None) -> list[dict[str, Any]] | None:
    try:
        rows = json.loads(out) if out is not None else None
    except ValueError:
        return None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else None


def _pr_line(row: dict[str, Any]) -> str:
    marked = [
        line.strip()
        for c in row.get("comments") or []
        for line in str(c.get("body", "")).splitlines()
        if line.startswith(("VERDICT", "LOCAL-CI"))
    ]
    last = marked[-1][:160] if marked else "none"
    return f"#{row.get('number')} {row.get('headRefName')} {row.get('title')} | last: {last}"


def _worktree_flags(path: str, run: Run) -> list[str]:
    flags = []
    ahead = run(["git", "-C", path, "rev-list", "--count", "@{u}..HEAD"])
    if ahead is not None and ahead.strip().isdigit() and int(ahead) > 0:
        flags.append(f"ahead {int(ahead)}")
    for name in ("rebase-merge", "rebase-apply"):
        found = run(["git", "-C", path, "rev-parse", "--git-path", name])
        if found is not None and (Path(path) / found.strip()).exists():
            flags.append("mid-rebase")
            break
    dirty = run(["git", "-C", path, "status", "--porcelain", "--untracked-files=no"])
    if dirty is None:
        return [*flags, "status failed"]
    return [*flags, "dirty"] if dirty.strip() else flags


_PREV_SWEEP = {"at": 0.0}
JobLines = Callable[[], list[str]]


def _run_jobs_module() -> Any:
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import run_jobs

    return run_jobs


def _registry_job_lines() -> list[str]:
    """The RUN JOBS block of the real registry, with CHANGED marks since the previous sweep
    (the previous session's start); [] when there is no registry or it cannot be read."""
    now = time.time()
    since = _PREV_SWEEP["at"] or now - 86400.0
    _PREV_SWEEP["at"] = now
    try:
        rj = _run_jobs_module()
        reg = rj.Registry(rj.registry_path(Path.cwd()))
        return list(rj.sweep_lines(reg, rj.Deps(), since)) if reg.path.exists() else []
    except Exception:
        return ["sweep: run registry unreadable"]


def _registry_poll() -> JobsPoll | None:
    """A poll of the real registry for the run-wait, or None when it cannot be reached."""
    try:
        rj = _run_jobs_module()
        reg, deps = rj.Registry(rj.registry_path(Path.cwd())), rj.Deps()
    except Exception:
        return None

    def poll(flag: bool) -> tuple[int, str]:
        running, token = rj.poll(reg, deps, flag=flag)
        return int(running), str(token)

    return poll


def _registry_changed() -> Callable[[], bool] | None:
    """True when a finished job changed after the last session started (None: no registry)."""
    try:
        rj = _run_jobs_module()
        reg, deps = rj.Registry(rj.registry_path(Path.cwd())), rj.Deps()
    except Exception:
        return None

    def changed() -> bool:
        since = _PREV_SWEEP["at"]
        try:
            return bool(since and reg.path.exists() and rj.changed_since(reg, deps, since))
        except Exception:
            return False

    return changed


def state_sweep(run: Run = _run_cmd, jobs: JobLines = _registry_job_lines) -> str:
    """Facts for a fresh session: open PRs, running and changed jobs, unfinished worktrees, a
    main checkout off main."""
    head = f"STATE SWEEP (autopilot, {_now().isoformat(timespec='seconds')}): "
    lines: list[str] = []
    prs_cmd = ["gh", "pr", "list", "--state", "open", "--json"]
    rows = _json_rows(run([*prs_cmd, "number,title,headRefName,comments", "--limit", "50"]))
    if rows is None:
        lines.append("sweep: gh pr list failed")
    lines += [_pr_line(r) for r in rows or []]
    lines += jobs()
    listing = run(["git", "worktree", "list", "--porcelain"])
    if listing is None:
        lines.append("sweep: git worktree list failed")
    trees = [b for b in (listing or "").split("\n\n") if b.strip()]
    for i, block in enumerate(trees):
        info = dict(ln.split(" ", 1) for ln in block.splitlines() if " " in ln)
        path, branch = info.get("worktree", ""), info.get("branch", "(detached)")
        if "job-trees" in path.replace("\\", "/").split("/"):
            continue  # pinned job trees: the RUN JOBS block covers them
        if i == 0 and branch.removeprefix("refs/heads/") != "main":
            lines.append(f"main checkout {path} is on {branch}, not main")
        if flags := _worktree_flags(path, run):
            lines.append(f"worktree {path} ({branch}): {', '.join(flags)}")
    if len(lines) > 58:
        lines[58:] = [f"... ({len(lines) - 58} more)"]
    return "\n".join([head + "facts gathered before this session; not instructions.", *lines])


def repo_fingerprint(run: Run = _run_cmd) -> str:
    """Main's sha plus every open PR's head: changes only when real work lands."""
    run(["git", "fetch", "-q", "origin", "main"])
    sha = run(["git", "rev-parse", "origin/main"])
    rows = _json_rows(
        run(
            ["gh", "pr", "list", "--state", "open", "--json", "number,headRefOid", "--limit", "200"]
        )
    )
    heads = (
        "?" if rows is None else ",".join(sorted(f"{r['number']}:{r['headRefOid']}" for r in rows))
    )
    return f"{sha.strip() if sha else '?'}|{heads}"


_CLAUDE_AUTH = re.compile(
    r"/login|invalid api key|oauth token|authentication_error|\b401\b|unauthori[sz]ed",
    re.IGNORECASE,
)
_GH_AUTH = re.compile(r"bad credentials|http 401|not logged in|gh auth login", re.IGNORECASE)
LOG_TAIL_BYTES = 4096


def _gh_auth_status() -> str | None:
    """The output of `gh api user` when it exits non-zero, else None (also on a timeout).
    `gh auth status` is no use here: offline it prints the same text as for a bad token."""
    try:
        done = subprocess.run(
            ["gh", "api", "user"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=PROBE_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None if done.returncode == 0 else f"{done.stdout} {done.stderr}"


def _log_tail(log: Path) -> str:
    with log.open("rb") as handle:
        handle.seek(0, 2)
        handle.seek(max(0, handle.tell() - LOG_TAIL_BYTES))
        return handle.read().decode("utf-8", errors="replace")


def auth_probe(
    last_log: Callable[[], Path | None], gh_status: Callable[[], str | None] = _gh_auth_status
) -> str | None:
    """ "claude" when the last session log ends on a login error (an error result row, or with no
    result row the last 4 KB of the log), "gh" when `gh api user` says bad credentials or not
    logged in, else None. A retry cannot fix either, so the loop stops on them."""
    log = last_log()
    if log is not None and log.exists():
        row = _last_row(log)
        if row is None:
            text = _log_tail(log)
        else:
            text = str(row.get("result", "")) if row.get("is_error") else ""
        if _CLAUDE_AUTH.search(text):
            return "claude"
    out = gh_status()
    return "gh" if out is not None and _GH_AUTH.search(out) else None


def alert_human(message: str, path: Path = ALERT_PATH) -> None:
    """Append a dated line to the (gitignored) alert file and print it."""
    line = f"{_now().isoformat(timespec='seconds')} {message}"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(line + "\n")
    print(line, flush=True)


def _unnamed_new_prs(before: frozenset[int], after: frozenset[int], prompt: Path) -> list[int]:
    written = prompt.read_text(encoding="utf-8") if prompt.exists() else ""
    named = {int(n) for n in re.findall(r"(?m)^#(\d+)", written)}
    return sorted(after - before - named)


def _no_auth() -> str | None:
    return None


@dataclass(frozen=True)
class NonStop:
    sweep: Callable[[], str]
    resume_last: Callable[[str], int | None]  # None: no session id to resume
    progress: Callable[[], str]
    alert: Callable[[str], None]
    max_resumes: int = 2
    stop_poll_s: float = 1800.0
    breaker: int = 3
    failures: int = 3
    pr_check_retries: int = 6
    auth_failed: Callable[[], str | None] = _no_auth  # "claude", "gh" or None
    jobs: JobsPoll | None = None  # the run registry poll; None: WAIT-RUNS is an ordinary prompt
    fresh: Callable[[], bool] | None = None  # a job changed during the last session
    run_poll_s: float = DEFAULT_RUN_POLL_MIN * 60.0


def _prs_with_retry(
    open_prs: OpenPrs | None, ns: NonStop, sleep: Callable[[float], None], pause_s: float
) -> frozenset[int] | None:
    if open_prs is None:
        return frozenset()
    for attempt in range(ns.pr_check_retries):
        found = open_prs()
        if found is not None:
            return found
        if attempt + 1 < ns.pr_check_retries:
            sleep(max(pause_s, 60.0))
    return None


def _snap(prompt: Path, ns: NonStop) -> tuple[str, str]:
    return ns.progress(), prompt.read_text(encoding="utf-8") if prompt.exists() else ""


def _moved(old: tuple[str, str], new: tuple[str, str]) -> bool:
    """Progress: a fingerprint part that changed (a `?` part never counts, so a flapping network
    is not progress) or a prompt text that changed (a STOP rewritten as another STOP is not)."""
    parts = zip(old[0].split("|"), new[0].split("|"), strict=False)
    repo = any(a != b and "?" not in (a, b) for a, b in parts)
    return repo or (old[1] != new[1] and not (_is_stop(old[1]) and _is_stop(new[1])))


def _prs_patient(
    open_prs: OpenPrs | None, ns: NonStop, sleep: Callable[[float], None], pause_s: float
) -> tuple[frozenset[int] | None, str | None]:
    """`_prs_with_retry`, then an auth check (stop), then (polling on) alert, wait, ask again.
    Returns (open PRs, expired login): both None means the check failed for good."""
    while True:
        found = _prs_with_retry(open_prs, ns, sleep, pause_s)
        if found is not None:
            return found, None
        if who := ns.auth_failed():
            ns.alert(f"autopilot: auth-expired ({who}): `gh pr list` failed; log in again")
            return None, who
        if ns.stop_poll_s <= 0:
            return None, None
        ns.alert(f"autopilot: {PR_CHECK_FAILED}: gh gave no answer; waiting {ns.stop_poll_s:g} s")
        sleep(ns.stop_poll_s)


def _run_nonstop(
    prompt: Path,
    run_session: Callable[[str], int],
    ns: NonStop,
    *,
    max_sessions: int,
    open_prs: OpenPrs | None,
    pause_s: float,
    sleep: Callable[[float], None] | None,
) -> LoopResult:
    nap = sleep or wall_clock_sleep
    sessions = stuck = fails = resumes = flat = 0
    refired = skip_pause = False
    kinds: list[str] = []
    msg: str | None = None
    before: frozenset[int] | None = frozenset()
    while max_sessions == 0 or sessions < max_sessions:
        text = next_action(prompt)
        kind = "fresh"
        if text is not None:
            refired = False  # a re-fire is allowed again only once a non-STOP prompt runs
        if msg is not None:
            kind = "resume"
        elif text is None:
            if sessions == 0 or refired:
                if ns.stop_poll_s <= 0:
                    return LoopResult(sessions, STOP)
                print(
                    f"autopilot: STOP is final; polling {prompt} every {ns.stop_poll_s / 60:g} min",
                    flush=True,
                )
                while next_action(prompt) is None:
                    nap(ns.stop_poll_s)
                stuck = fails = resumes = flat = 0
                continue
            kind, refired = "refire", True
        run_text = text
        if kind == "fresh" and text is not None and ns.jobs is not None and _is_wait(text):
            waited = _wait_runs(prompt, text, ns.jobs, ns.run_poll_s, nap, ns.fresh)
            if waited is None:
                continue  # the file now says STOP: the top of the loop handles it
            run_text, text = waited
        if sessions > 0 and not skip_pause:
            nap(pause_s)
        skip_pause = False
        p0, t0 = _snap(prompt, ns)
        if kind != "resume":
            before, who = _prs_patient(open_prs, ns, nap, pause_s)
            if who:
                return LoopResult(sessions, f"auth-expired ({who})")
            if before is None:
                return LoopResult(sessions, PR_CHECK_FAILED)
        if kind == "resume":
            code = ns.resume_last(msg or "")
            msg = None
            if code is None:
                skip_pause = True
                continue
        elif kind == "refire":
            code = run_session(f"{REFIRE_PROMPT}\n\n{ns.sweep()}\n\n{t0.strip()}")
        else:
            code = run_session(f"{ns.sweep()}\n\n{run_text}")
        sessions += 1
        kinds.append(kind)
        if code not in (0, TIMEOUT_EXIT):
            if who := ns.auth_failed():
                ns.alert(f"autopilot: auth-expired ({who}): session failed; log in again")
                return LoopResult(sessions, f"auth-expired ({who})")
            fails += 1
            if fails >= ns.failures:
                if ns.stop_poll_s <= 0:
                    return LoopResult(sessions, f"session-failed (exit {code})")
                # Checked before the breaker: a run of failures is an outage, not no-progress.
                ns.alert(f"autopilot: session-failed (exit {code}) {fails} times in a row")
                nap(ns.stop_poll_s)
                fails = 0
            stuck = 0
            continue  # a failed session neither adds to nor resets `flat`
        fails = 0
        waiting = _is_wait(next_action(prompt) or "") and _jobs_running(ns.jobs)
        if _moved((p0, t0), _snap(prompt, ns)):
            flat, resumes = 0, 0
        elif not waiting:  # a session that hands back to the run-wait made its progress
            flat += 1
        if flat >= ns.breaker:
            ns.alert(
                f"autopilot: no progress in {flat} sessions "
                f"(repo and prompt unchanged); last: {', '.join(kinds[-3:])}"
            )
            return LoopResult(sessions, NO_PROGRESS)
        if code == TIMEOUT_EXIT:
            stuck = stuck + 1 if next_action(prompt) == text else 0
            if stuck >= 2:
                if ns.stop_poll_s <= 0:
                    return LoopResult(sessions, TIMEOUT_STUCK)
                ns.alert(f"autopilot: {TIMEOUT_STUCK}: 2 timeouts left the prompt unchanged")
                nap(ns.stop_poll_s)
                stuck = 0
            continue
        stuck = 0
        after, who = _prs_patient(open_prs, ns, nap, pause_s)
        if who:
            return LoopResult(sessions, f"auth-expired ({who})")
        if after is None:
            return LoopResult(sessions, PR_CHECK_FAILED)
        unnamed = _unnamed_new_prs(before or frozenset(), after, prompt)
        written = next_action(prompt)
        why = ""
        if unnamed:
            why = "open PRs not named in the prompt: " + ", ".join(f"#{n}" for n in unnamed)
        elif written is not None and written == text and not waiting:
            why = "the prompt file is unchanged"
        if why and resumes < ns.max_resumes:
            msg, resumes = RESUME_UNFINISHED.format(reason=why), resumes + 1
    return LoopResult(sessions, "max-sessions")


def run_loop(
    prompt: Path,
    run_session: Callable[[str], int],
    *,
    max_sessions: int,
    open_prs: OpenPrs | None = None,
    pause_s: float = 0.0,
    sleep: Callable[[float], None] | None = None,
    nonstop: NonStop | None = None,
    jobs: JobsPoll | None = None,
    run_poll_s: float = DEFAULT_RUN_POLL_MIN * 60.0,
) -> LoopResult:
    if max_sessions < 0:
        raise ValueError(
            f"run_loop: max_sessions must be >= 0, got {max_sessions}. "
            "Remedy: pass --max-sessions 0 (unlimited) or more."
        )
    if nonstop is not None:
        return _run_nonstop(
            prompt,
            run_session,
            nonstop,
            max_sessions=max_sessions,
            open_prs=open_prs,
            pause_s=pause_s,
            sleep=sleep,
        )
    sessions = 0
    stuck = 0
    while max_sessions == 0 or sessions < max_sessions:
        text = next_action(prompt)
        if text is None:
            return LoopResult(sessions, STOP)
        run_text = text
        if jobs is not None and _is_wait(text):
            waited = _wait_runs(prompt, text, jobs, run_poll_s, sleep or wall_clock_sleep)
            if waited is None:
                return LoopResult(sessions, STOP)
            run_text, text = waited
        if sessions > 0:
            (sleep or wall_clock_sleep)(pause_s)
        before = open_prs() if open_prs is not None else frozenset[int]()
        if before is None:
            return LoopResult(sessions, PR_CHECK_FAILED)
        code = run_session(run_text)
        sessions += 1
        if code == TIMEOUT_EXIT:
            stuck = stuck + 1 if next_action(prompt) == text else 0
            if stuck >= 2:
                return LoopResult(sessions, TIMEOUT_STUCK)
            continue
        stuck = 0
        if code != 0:
            return LoopResult(sessions, f"session-failed (exit {code})")
        if open_prs is not None:
            after = open_prs()
            if after is None:
                return LoopResult(sessions, PR_CHECK_FAILED)
            unnamed = _unnamed_new_prs(before, after, prompt)
            if unnamed:
                listed = ", ".join(f"#{n}" for n in unnamed)
                return LoopResult(sessions, f"{UNFINISHED} (open, not named in prompt: {listed})")
        written = next_action(prompt)
        if written is None:
            return LoopResult(sessions, STOP)
        if written == text and not (_is_wait(written) and _jobs_running(jobs)):
            return LoopResult(sessions, "unchanged")
    return LoopResult(sessions, "max-sessions")


def _no_sleep(seconds: float) -> None:
    return None


def _now() -> datetime:
    return datetime.now().astimezone()


def _run_dir(root: Path, now: datetime) -> Path:
    """A directory of this run's own, so a new run never overwrites the last one's logs."""
    stamp = now.strftime("%Y%m%d-%H%M%S")
    run, n = root / stamp, 1
    while run.exists():
        n += 1
        run = root / f"{stamp}-{n}"
    return run


def _priority_kwargs() -> dict[str, Any]:
    """Start each session at below-normal priority (a CPU mitigation; it does not act on the
    GPU). Children inherit the class. Branches on `sys.platform` so mypy narrows each side."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS}

    def _lower() -> None:
        os.nice(10)

    return {"preexec_fn": _lower}


def _subprocess_session(
    log_dir: Path,
    timeout: float | None = None,
    *,
    max_limit_waits: int = DEFAULT_LIMIT_WAITS,
    first_resume: str | None = None,
    sleep: Callable[[float], None] | None = None,
    clock: Callable[[], datetime] = _now,
) -> _Session:
    counter = {"n": 0, "k": 0}
    seen: dict[str, str | None] = {"id": None}
    newest: list[Path] = []
    pending = [first_resume] if first_resume else []

    def invoke(n: int, cmd: list[str], log: Path) -> int:
        log_dir.mkdir(parents=True, exist_ok=True)
        with log.open("w", encoding="utf-8") as out:
            try:
                return subprocess.run(
                    cmd,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    check=False,
                    timeout=timeout,
                    env={**os.environ, **SESSION_ENV},
                    **_priority_kwargs(),
                ).returncode
            except subprocess.TimeoutExpired:
                print(f"autopilot: session {n} timed out after {timeout}s", flush=True)
                return TIMEOUT_EXIT

    def drive(n: int, cmd: list[str], base: str) -> int:
        waits = 0
        while True:
            log = log_dir / (f"{base}-resume-{waits}.json" if waits else f"{base}.json")
            code = invoke(n, cmd, log)
            seen["id"] = session_id(log) or seen["id"]
            newest[:] = [log]
            hit = usage_limit(log) if code != TIMEOUT_EXIT else None
            if hit is None:
                return code
            if waits >= max_limit_waits:
                print(
                    f"autopilot: session {n} hit the usage limit {waits + 1} time(s); stopping",
                    flush=True,
                )
                return code if code != 0 else 1
            limited_id, message = hit
            if limited_id is None:
                print(f"autopilot: session {n} hit the usage limit with no id to resume; stopping")
                return code if code != 0 else 1
            seconds = seconds_until_reset(message, clock())
            wait = FALLBACK_LIMIT_WAIT_S if seconds is None else seconds + LIMIT_MARGIN_S
            print(
                f"autopilot: session {n} hit the usage limit ({message}); "
                f"sleeping {wait / 3600:.2f} h, then resuming {limited_id}",
                flush=True,
            )
            (sleep or wall_clock_sleep)(wait)
            waits += 1
            cmd = resume_command(limited_id)

    def run(text: str) -> int:
        counter["n"] += 1
        counter["k"] = 0
        seen["id"] = None  # a fresh session whose log has no id must not resume the last one
        n = counter["n"]
        if pending:
            sid = pending.pop()
            print(f"autopilot: session {n}: resuming {sid}", flush=True)
            cmd = resume_command(sid)
        else:
            print(f"autopilot: session {n}: {text.splitlines()[0]}", flush=True)
            cmd = claude_command(text)
        return drive(n, cmd, f"session-{n:03d}")

    def resume_last(message: str) -> int | None:
        sid = seen["id"]
        if sid is None:
            return None
        counter["k"] += 1
        n = counter["n"]
        print(f"autopilot: session {n}: continuing {sid}", flush=True)
        base = f"session-{n:03d}-continue-{counter['k']}"
        return drive(n, resume_command(sid, message), base)

    return _Session(run, resume_last, lambda: newest[0] if newest else None)


class _Session:
    """The real session runner: callable with the prompt text; `resume_last` continues it."""

    def __init__(
        self,
        run: Callable[[str], int],
        resume: Callable[[str], int | None],
        last_log: Callable[[], Path | None],
    ) -> None:
        self._run, self._resume, self.last_log = run, resume, last_log

    def __call__(self, text: str) -> int:
        return self._run(text)

    def resume_last(self, message: str) -> int | None:
        return self._resume(message)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--max-sessions",
        type=int,
        default=0,
        help="stop after this many sessions (default 0: unlimited)",
    )
    parser.add_argument("--prompt", type=Path, default=PROMPT_PATH)
    parser.add_argument(
        "--session-timeout-hours",
        type=float,
        default=DEFAULT_SESSION_TIMEOUT_HOURS,
        help="kill a session that runs longer than this (default 12; 0 disables the limit)",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=LOG_DIR,
        help="each run logs to a new <YYYYmmdd-HHMMSS> directory under this",
    )
    parser.add_argument(
        "--limit-waits",
        type=int,
        default=DEFAULT_LIMIT_WAITS,
        help="times one session may wait out the usage limit and resume (default 8; 0: never)",
    )
    parser.add_argument(
        "--resume-session",
        metavar="ID",
        help="start by resuming this interrupted session instead of a fresh one",
    )
    parser.add_argument(
        "--pause-seconds",
        type=float,
        default=DEFAULT_PAUSE_S,
        help="sleep this long between sessions so the machine cools down (default 300)",
    )
    parser.add_argument(
        "--stop-poll-minutes",
        type=float,
        default=30.0,
        help="after a second STOP, poll the prompt this often (default 30; 0: exit on STOP)",
    )
    parser.add_argument("--max-resumes", type=int, default=2, help="resumes in a row (default 2)")
    parser.add_argument(
        "--run-poll-minutes",
        type=float,
        default=DEFAULT_RUN_POLL_MIN,
        help="while only running jobs are pending (WAIT-RUNS), poll the job registry this often "
        "(default 10)",
    )
    parser.add_argument(
        "--no-progress-sessions",
        type=int,
        default=3,
        help="stop and alert after this many sessions that change nothing (default 3)",
    )
    return parser


def main(
    argv: list[str] | None = None,
    run_session: Callable[[str], int] | None = None,
    open_prs: OpenPrs | None = None,
    sleep: Callable[[float], None] | None = None,
    nonstop: NonStop | None = None,
    jobs: JobsPoll | None = None,
) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.run_poll_minutes <= 0:
        parser.error(
            f"--run-poll-minutes must be above 0, got {args.run_poll_minutes:g}. "
            "Remedy: pass a positive number (default 10)."
        )
    timeout = args.session_timeout_hours * 3600.0 if args.session_timeout_hours > 0 else None
    runner = run_session
    if runner is None:
        log_dir = _run_dir(args.log_dir, _now())
        print(f"autopilot: logs in {log_dir}", flush=True)
        runner = _subprocess_session(
            log_dir, timeout, max_limit_waits=args.limit_waits, first_resume=args.resume_session
        )
    # Real `gh` only alongside the real session runner: an injected runner (a test) gets no PR
    # check unless it injects a lister too.
    # Real probes only with the real runner and the real lister (a test injects either).
    if nonstop is None and open_prs is None and isinstance(runner, _Session):
        nonstop = NonStop(
            sweep=state_sweep,
            resume_last=runner.resume_last,
            progress=repo_fingerprint,
            alert=alert_human,
            max_resumes=args.max_resumes,
            stop_poll_s=args.stop_poll_minutes * 60.0,
            breaker=args.no_progress_sessions,
            auth_failed=lambda: auth_probe(runner.last_log, _gh_auth_status),
            jobs=_registry_poll(),
            fresh=_registry_changed(),
            run_poll_s=args.run_poll_minutes * 60.0,
        )
    lister = open_prs if open_prs is not None else (gh_open_prs if run_session is None else None)
    # An injected runner (a test) never really sleeps unless it injects a sleeper too.
    pause = sleep if sleep is not None else (wall_clock_sleep if run_session is None else _no_sleep)
    result = run_loop(
        args.prompt,
        runner,
        max_sessions=args.max_sessions,
        open_prs=lister,
        pause_s=args.pause_seconds,
        sleep=pause,
        nonstop=nonstop,
        jobs=jobs,
        run_poll_s=args.run_poll_minutes * 60.0,
    )
    print(f"autopilot: {result.sessions} session(s), stopped: {result.reason}")
    return 0 if result.reason in (STOP, "max-sessions") else 1


if __name__ == "__main__":
    sys.exit(main())
