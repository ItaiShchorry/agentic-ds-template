"""scripts/run_jobs.py — long runs (GPU or CPU) as detached jobs in a registry.

A session starts a job and ends. Fresh sessions read the registry (the STATE SWEEP shows it) and
act only on a change. The autopilot sleeps while running jobs are all that is pending
(scripts/autopilot.py, `WAIT-RUNS`). Stdlib only; every effect is injectable through `Deps`.

    python scripts/run_jobs.py start --id mr1 --kind milestone --results <path> -- python -m ...
    python scripts/run_jobs.py list [--changed-since <iso>]
    python scripts/run_jobs.py status|stop <id>
    python scripts/run_jobs.py unpark <id> [--mode lean]
    python scripts/run_jobs.py move <id> --to <sha> --reason "<ORCH line>"

The registry is `<git common dir>/<PKG>/run_jobs.json`, shared by every worktree, written
atomically under a short lock. Each job runs in a worktree pinned to the commit it started on
(`<git common dir>/<PKG>/job-trees/<id>`), with `PYTHONPATH=<tree>/src` so the tree's code
is what gets imported, and `PYTHONUNBUFFERED=1` so the log tail is current. `mode` is a label
only (lean, greedy or n/a); nothing in a command line changes with it. A job whose log has not
been written for `--stale-hours` (default 2) is shown as STALE; staleness is not a status.

Team seam (shared queue). Every effect goes through `Deps` and every record through `Registry`.
A team that moves runs to a cluster scheduler or a small queue service replaces those two (a
`Registry` backed by the service, a `Deps.spawn` that submits instead of forking) and keeps the
CLI, the autopilot's RUN JOBS view and the run-mode labels unchanged (docs/TEMPLATE_NOTES.md).
"""

from __future__ import annotations

import argparse
import copy
import glob
import hashlib
import json
import os
import subprocess
import sys
import sysconfig
import time
import traceback
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

from project_config import PKG

T = TypeVar("T")
EXIT_RAM = 3  # convention: a job exits 3 when it stops on a RAM floor (resumable)
FLOOR_NOTE = "floor stop: rerun lean, or greedy in a cleared window"
KINDS = ("milestone", "sealed", "bench", "spike", "prefetch", "other")
MODES = ("lean", "greedy", "n/a")
GREEDY_KINDS = ("milestone", "sealed", "bench")
Jobs = dict[str, dict[str, Any]]


class JobError(Exception):
    """A refusal. The message ends with a `Remedy:` sentence."""


def _fail(what: str, remedy: str) -> JobError:
    return JobError(f"run_jobs: {what}. Remedy: {remedy}")


# --- process plumbing (real implementations of the injectable parts) -----------------------


CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
BELOW_NORMAL = 0x00004000


def _is_win() -> bool:
    return sys.platform == "win32"


def _no_window() -> dict[str, Any]:
    """Every console child of a job tool gets no window (a closed window would kill the job)."""
    return {"creationflags": CREATE_NO_WINDOW} if _is_win() else {}


def _priority_kwargs() -> dict[str, Any]:
    if _is_win():
        return {"creationflags": CREATE_NO_WINDOW | BELOW_NORMAL}
    return {"preexec_fn": lambda: os.nice(10)}


def _spawn_detached(argv: list[str]) -> int:
    """Start `argv` with no window, in its own process group, at below-normal priority."""
    if _is_win():
        flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | BELOW_NORMAL
        extra: dict[str, Any] = {"creationflags": flags}
    else:
        extra = {"start_new_session": True}
    proc = subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        **extra,
    )
    return proc.pid


def _proc_ctime(pid: int) -> float | None:
    """The process creation time (epoch seconds), or None when the process is gone."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            code = wintypes.DWORD()
            if not kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                return None
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:
                return None
            ticks = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            return ticks / 1e7 - 11644473600
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        pass
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
        return float(stat.rsplit(")", 1)[1].split()[19])
    except (OSError, IndexError, ValueError):
        return 0.0


def _kill_tree(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            check=False,
            **_no_window(),
        )
        return
    import signal

    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
    except OSError:
        pass


def _run_logged(cmd: list[str], cwd: Path, env: dict[str, str], log: Path) -> int:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as out:
        try:
            return subprocess.run(
                cmd,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                check=False,
                **_priority_kwargs(),
            ).returncode
        except OSError as exc:
            out.write(f"run_jobs: cannot start {cmd[0]}: {exc}\n".encode())
            return 127


def _env_fingerprint() -> str:
    """The interpreter version plus a hash of its installed distributions (as test_cache.py)."""
    site = Path(sysconfig.get_paths()["purelib"])
    names = sorted(p.name for p in site.glob("*.dist-info")) if site.is_dir() else []
    digest = hashlib.sha256("\n".join(names).encode()).hexdigest()[:12]
    return f"{sys.version.split()[0]}-{digest}"


def _import_file(env: dict[str, str], cwd: Path) -> str | None:
    code = f"import {PKG}; print({PKG}.__file__)"
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        **_no_window(),
    )
    return done.stdout.strip() or None if done.returncode == 0 else None


def hold_suites(path: Path | None = None) -> AbstractContextManager[None]:
    """Both suite-lock slots (the sealed form), so hook suites queue behind the job."""
    import suite_lock

    if path is None:
        return suite_lock.hold(slots=2)
    return suite_lock.hold(path, slots=2, capacity=2)


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except OSError:
        return None


@dataclass(frozen=True)
class Deps:
    now: Callable[[], float] = time.time
    spawn: Callable[[list[str]], int] = _spawn_detached
    proc_ctime: Callable[[int], float | None] = _proc_ctime
    kill_tree: Callable[[int], None] = _kill_tree
    run_cmd: Callable[[list[str], Path, dict[str, str], Path], int] = _run_logged
    env_fp: Callable[[], str] = _env_fingerprint
    import_file: Callable[[dict[str, str], Path], str | None] = _import_file
    hold: Callable[[], AbstractContextManager[None]] = hold_suites
    mtime: Callable[[Path], float | None] = _mtime


def _git(cwd: Path, args: list[str]) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            **_no_window(),
        )
    except OSError as exc:
        raise _fail(f"git did not start ({exc})", "install git or fix PATH") from exc
    if done.returncode != 0:
        raise _fail(
            f"`git {' '.join(args)}` failed in {cwd}: {done.stderr.strip()}",
            "run from inside the repo, with a commit that exists",
        )
    return done.stdout.strip()


# --- registry -------------------------------------------------------------------------------


def registry_path(root: Path) -> Path:
    common = (root / _git(root, ["rev-parse", "--git-common-dir"])).resolve()
    return common / PKG / "run_jobs.json"


@contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    deadline = time.time() + 15.0
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            mtime = _mtime(path)
            if mtime is not None and time.time() - mtime > 30.0:
                _steal(path)  # a crashed holder
            elif time.time() > deadline:
                raise _fail(f"registry lock {path} stays held", "delete it if no job tool runs")
            time.sleep(0.05)
    try:
        yield
    finally:
        os.close(fd)
        path.unlink(missing_ok=True)


def _steal(path: Path) -> None:
    """Take a stale lock by renaming it away; put it back if it turns out to be fresh."""
    mine = path.with_name(f"{path.name}.stale.{os.getpid()}")
    try:
        os.replace(path, mine)
    except OSError:
        return
    age = time.time() - (_mtime(mine) or 0.0)
    if age > 30.0:
        mine.unlink(missing_ok=True)
        return
    try:
        os.link(mine, path)  # a new holder took it first: give it back
    except OSError:
        pass
    mine.unlink(missing_ok=True)


def _retry(what: str, fn: Callable[[], T]) -> T:
    """Run `fn`, retrying a transient OSError (a OneDrive or reader sharing violation)."""
    for i in range(8):
        try:
            return fn()
        except OSError as exc:
            if i == 7:
                raise _fail(
                    f"{what} failed after retries ({exc})",
                    "close what holds the registry file and run the command again",
                ) from exc
            time.sleep(min(1.0, 0.05 * 2**i))
    raise AssertionError("unreachable")


class Registry:
    """A JSON file of job records, shared by every worktree; writes are atomic and locked."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def read(self) -> Jobs:
        def load() -> str | None:
            try:
                return self.path.read_text(encoding="utf-8")
            except FileNotFoundError:
                return None  # no registry yet: the only read error that means "empty"

        text = _retry(f"reading {self.path}", load)
        if text is None:
            return {}
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise _fail(
                f"{self.path} is not valid JSON ({exc})", "repair or move the file aside"
            ) from exc
        return data if isinstance(data, dict) else {}

    def update(self, fn: Callable[[Jobs], T]) -> T:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _file_lock(self.path.with_name(self.path.name + ".lock")):
            data = self.read()
            out = fn(data)
            tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
            try:
                tmp.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
                _retry(f"replacing {self.path}", lambda: os.replace(tmp, self.path))
            finally:
                tmp.unlink(missing_ok=True)
        return out


# --- records --------------------------------------------------------------------------------


def _alive(rec: dict[str, Any], deps: Deps) -> bool:
    pid = rec.get("pid")
    if pid is None:
        return True  # not yet spawned
    ctime = deps.proc_ctime(int(pid))
    wanted = rec.get("pid_ctime")
    # A pid with no recorded creation time was already gone when it was recorded.
    return ctime is not None and wanted is not None and abs(ctime - float(wanted)) < 2.0


def _end(rec: dict[str, Any], deps: Deps, status: str, rc: int | None, note: str) -> None:
    now = deps.now()
    rec.update(status=status, rc=rc, note=note, ended_at=now, changed_at=now)


def _reconcile(rec: dict[str, Any], deps: Deps) -> None:
    if rec.get("status") == "running" and not _alive(rec, deps):
        _end(rec, deps, "failed", None, "lost: process gone with no recorded exit")


def stale_age(rec: dict[str, Any], deps: Deps) -> float | None:
    """Seconds since the log was last written, when a running job's log is stale; else None."""
    if rec.get("status") != "running":
        return None
    last = deps.mtime(Path(rec["log"])) if rec.get("log") else None
    age = deps.now() - (last if last is not None else float(rec.get("started_at", 0.0)))
    return age if age > float(rec.get("stale_hours", 2.0)) * 3600.0 else None


def job_env(cwd: Path) -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": str(cwd / "src"), "PYTHONUNBUFFERED": "1"}


def check_pinned(rec: dict[str, Any], deps: Deps) -> None:
    head = _git(Path(rec["tree"]), ["rev-parse", "HEAD"])
    if head != rec["commit"]:
        raise _fail(
            f"job {rec['id']} is pinned to {rec['commit'][:10]} but its tree is at {head[:10]}",
            f"`git -C {rec['tree']} checkout --detach {rec['commit']}`, or `run_jobs.py move`",
        )
    if deps.env_fp() != rec["env_fingerprint"]:
        raise _fail(
            f"job {rec['id']} started in environment {rec['env_fingerprint']}, now {deps.env_fp()}",
            "restore that environment, or start a new job",
        )


def _free_to_start(data: Jobs, jid: str, kind: str) -> None:
    running = [r for r in data.values() if r.get("status") == "running"]
    if any(r["id"] == jid for r in running):
        raise _fail(f"job {jid} is already running", "stop it, or pick another --id")
    if sealed := [r["id"] for r in running if r.get("kind") == "sealed"]:
        raise _fail(
            f"a sealed job runs alone; {', '.join(sealed)} is running",
            "wait for it to end, or stop it",
        )
    if kind == "sealed" and running:
        ids = ", ".join(r["id"] for r in running)
        raise _fail(f"a sealed job runs alone; running: {ids}", "wait for them, or stop them")


def _missing_inputs(cmd: list[str], cwd: Path) -> list[str]:
    bad = []
    for arg in cmd:
        val = arg.split("=", 1)[1] if arg.startswith("-") and "=" in arg else arg
        if val.startswith("-") or "://" in val or " " in val or not ("/" in val or "\\" in val):
            continue
        if val.startswith(("/", "\\")) or Path(val).is_absolute():
            continue
        if not (cwd / val).exists():
            bad.append(val)
    return bad


@dataclass(frozen=True)
class Spec:
    id: str
    kind: str
    results: str
    cmd: list[str]
    mode: str | None = None
    hold_suites: bool = False
    retries: int = 0
    retry_on_rc: tuple[int, ...] = (EXIT_RAM,)
    progress_glob: str = ""
    stale_hours: float = 2.0


def _launch(reg: Registry, deps: Deps, jid: str) -> None:
    argv = [sys.executable, str(Path(__file__).resolve()), "--registry", str(reg.path)]
    try:
        pid = deps.spawn([*argv, "_wrap", jid])
    except OSError as exc:
        reason = str(exc)

        def failed(data: Jobs) -> None:
            _end(data[jid], deps, "failed", None, f"spawn failed: {reason}")

        reg.update(failed)
        raise _fail(
            f"job {jid} did not start ({exc})", "check the interpreter and try again"
        ) from exc

    def set_pid(data: Jobs) -> None:
        if data[jid].get("status") == "running":
            data[jid].update(pid=pid, pid_ctime=deps.proc_ctime(pid))

    reg.update(set_pid)


def start(reg: Registry, deps: Deps, root: Path, spec: Spec) -> dict[str, Any]:
    if spec.kind not in KINDS:
        raise _fail(f"kind {spec.kind!r} is unknown", f"use one of {', '.join(KINDS)}")
    if spec.kind == "sealed" and not spec.hold_suites:
        raise _fail("a sealed job needs the suite lock", "pass --hold-suites")

    def reconciled(data: Jobs) -> Jobs:
        for rec in data.values():
            _reconcile(rec, deps)
        return data

    _free_to_start(reg.update(reconciled), spec.id, spec.kind)
    prefix = _git(root, ["rev-parse", "--show-prefix"]).rstrip("/")
    common = (root / _git(root, ["rev-parse", "--git-common-dir"])).resolve()
    commit = _git(root, ["rev-parse", "HEAD"])
    tree = common / PKG / "job-trees" / spec.id
    if tree.exists():
        _git(tree, ["checkout", "-q", "--detach", commit])
    else:
        _git(root, ["worktree", "add", "-q", "--detach", str(tree), commit])
    cwd = tree / prefix if prefix else tree
    if missing := _missing_inputs(spec.cmd, cwd):
        raise _fail(
            f"relative path(s) {', '.join(missing)} do not exist in the pinned tree {cwd}",
            "pass untracked inputs (tmp/, data/, caches) as absolute paths",
        )
    found = deps.import_file(job_env(cwd), cwd)
    if found is None or not Path(found).resolve().is_relative_to(tree.resolve()):
        raise _fail(
            f"{PKG} would be imported from {found}, not from the tree {tree}",
            "check that PYTHONPATH=<tree>/src reaches the job's interpreter",
        )
    now = deps.now()
    rec: dict[str, Any] = {
        "id": spec.id,
        "kind": spec.kind,
        "mode": spec.mode or ("greedy" if spec.kind in GREEDY_KINDS else "n/a"),
        "cmd": spec.cmd,
        "cwd": str(cwd),
        "tree": str(tree),
        "commit": commit,
        "env_fingerprint": deps.env_fp(),
        "history": [],
        "pid": None,
        "pid_ctime": None,
        "status": "running",
        "rc": None,
        "log": str(common / PKG / "job-logs" / f"{spec.id}.log"),
        "results": spec.results,
        "note": "",
        "hold_suites": spec.hold_suites,
        "retries": spec.retries,
        "retry_on_rc": list(spec.retry_on_rc),
        "progress_glob": spec.progress_glob,
        "attempts": 0,
        "stale_hours": spec.stale_hours,
        "stale_episode": 0,
        "stale_flagged_at": None,
        "started_at": now,
        "ended_at": None,
        "changed_at": now,
    }

    def add(data: Jobs) -> None:
        _free_to_start(data, spec.id, spec.kind)
        data[spec.id] = rec

    reg.update(add)
    _launch(reg, deps, spec.id)
    return rec


def _count(pattern: str) -> int:
    return len(glob.glob(pattern)) if pattern else 0


def run_wrapper(reg: Registry, deps: Deps, jid: str) -> None:
    """The detached wrapper: run the command (retrying on progress), record how it ended."""
    rec = reg.read()[jid]
    cwd, log = Path(rec["cwd"]), Path(rec["log"])
    if rec["hold_suites"]:
        import suite_lock

        os.environ.pop(suite_lock.HELD_ENV, None)  # else hold() would take no slots
    hold = deps.hold() if rec["hold_suites"] else nullcontext()
    status, rc, note = "failed", None, ""
    try:
        with hold:
            status, rc, note = _run_attempts(rec, deps, cwd, log)
    except Exception as exc:  # a crashed wrapper leaves a trace, not a "lost" job
        note = f"wrapper crashed: {exc!r}"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as out:
            out.write(f"run_jobs wrapper crashed:\n{traceback.format_exc()}")

    def finish(data: Jobs) -> None:
        if data[jid].get("status") == "running":  # a `stop` already ended it
            _end(data[jid], deps, status, rc, note)
            data[jid]["attempts"] = rec["attempts"]

    for _ in range(720):  # the end must land: a lost write shows a finished job as lost
        try:
            reg.update(finish)
            return
        except (JobError, OSError):
            time.sleep(5.0)
    reg.update(finish)


def _run_attempts(
    rec: dict[str, Any], deps: Deps, cwd: Path, log: Path
) -> tuple[str, int | None, str]:
    status, rc, note = "failed", None, ""
    while True:
        try:
            check_pinned(rec, deps)
        except JobError as exc:
            note = str(exc)
            break
        before = _count(rec["progress_glob"])
        rc = deps.run_cmd(rec["cmd"], cwd, job_env(cwd), log)
        again = rc in rec["retry_on_rc"] and rec["attempts"] < rec["retries"]
        if again and rc == EXIT_RAM:
            again = _count(rec["progress_glob"]) > before  # never unchanged
        if not again:
            status = "finished" if rc == 0 else "parked" if rc == EXIT_RAM else "failed"
            note = FLOOR_NOTE if status == "parked" else ""
            break
        rec["attempts"] += 1
    return status, rc, note


# --- commands -------------------------------------------------------------------------------


def _fmt_status(rec: dict[str, Any]) -> str:
    lost = rec["status"] == "failed" and str(rec.get("note", "")).startswith("lost")
    return "failed (lost)" if lost else str(rec["status"])


def _iso(epoch: float | None) -> str:
    return "-" if epoch is None else datetime.fromtimestamp(epoch).isoformat(timespec="minutes")


def _stale_text(rec: dict[str, Any], deps: Deps) -> str:
    age = stale_age(rec, deps)
    return "" if age is None else f" STALE (log {age / 3600:.1f} h old)"


def _snapshot(reg: Registry, deps: Deps) -> Jobs:
    def fn(data: Jobs) -> Jobs:
        for rec in data.values():
            _reconcile(rec, deps)
        return copy.deepcopy(data)

    return reg.update(fn)


def _view(reg: Registry, deps: Deps) -> Jobs:
    """The records, with dead pids reconciled in memory only (the sweep never writes)."""
    data = copy.deepcopy(reg.read())
    for rec in data.values():
        _reconcile(rec, deps)
    return data


def cmd_list(reg: Registry, deps: Deps, since: float | None) -> int:
    rows = [r for r in _snapshot(reg, deps).values() if since is None or r["changed_at"] >= since]
    for r in sorted(rows, key=lambda r: r["started_at"]):
        age = (deps.now() - r["started_at"]) / 3600
        print(
            f"{r['id']:<14} {r['kind']:<8} {r['mode']:<7} {_fmt_status(r):<14} "
            f"age {age:5.1f} h  changed {_iso(r['changed_at'])}{_stale_text(r, deps)}"
        )
    return 0


def _get(data: Jobs, jid: str) -> dict[str, Any]:
    if jid not in data:
        raise _fail(f"no job {jid!r}", "run `run_jobs.py list`")
    return data[jid]


def cmd_status(reg: Registry, deps: Deps, jid: str) -> int:
    rec = _get(_snapshot(reg, deps), jid)
    print(f"{jid}: {_fmt_status(rec)}{_stale_text(rec, deps)} rc={rec['rc']} {rec['note']}")
    print(json.dumps(rec, indent=1, sort_keys=True))
    return 0


def cmd_stop(reg: Registry, deps: Deps, jid: str) -> int:
    def look(data: Jobs) -> dict[str, Any]:
        rec = _get(data, jid)
        _reconcile(rec, deps)
        return dict(rec)

    seen = reg.update(look)
    if seen["status"] != "running":
        print(f"{jid}: {seen['status']}")
        return 0
    pid = seen.get("pid")
    if pid is not None:
        deps.kill_tree(int(pid))  # outside the lock: taskkill can be slow
        if _alive(seen, deps):
            print(f"{jid}: still running after the kill; try again or end pid {pid} by hand")
            return 0

    def mark(data: Jobs) -> str:
        rec = data[jid]
        if rec["status"] == "running":
            _end(rec, deps, "stopped", None, "stopped by `run_jobs.py stop`")
        return str(rec["status"])

    print(f"{jid}: {reg.update(mark)}")
    return 0


def cmd_unpark(reg: Registry, deps: Deps, jid: str, mode: str | None) -> int:
    rec = _get(reg.read(), jid)
    if rec["status"] != "parked":
        raise _fail(f"job {jid} is {rec['status']}, not parked", "only a parked job restarts")
    check_pinned(rec, deps)

    def restart(data: Jobs) -> None:
        r = data[jid]
        if r["status"] != "parked":  # another unpark won the race
            raise _fail(f"job {jid} is {r['status']}, not parked", "only a parked job restarts")
        _free_to_start(data, jid, r["kind"])
        now = deps.now()
        r.update(status="running", rc=None, note="", ended_at=None, attempts=0)
        r.update(changed_at=now, pid=None, pid_ctime=None, started_at=now, stale_flagged_at=None)
        if mode:
            r["mode"] = mode

    reg.update(restart)
    _launch(reg, deps, jid)
    print(f"{jid}: restarted (mode {mode or rec['mode']})")
    return 0


def cmd_move(reg: Registry, deps: Deps, root: Path, jid: str, to: str, reason: str) -> int:
    rec = _get(reg.read(), jid)
    if rec["status"] == "running":
        raise _fail(
            f"job {jid} is running", "stop it first; a moved job starts its checkpoints over"
        )
    new = _git(root, ["rev-parse", to])
    _git(Path(rec["tree"]), ["checkout", "-q", "--detach", new])

    def move(data: Jobs) -> None:
        r = data[jid]
        r["history"].append({"from": r["commit"], "to": new, "reason": reason, "at": deps.now()})
        r.update(commit=new, changed_at=deps.now())

    reg.update(move)
    print(f"{jid}: moved {rec['commit'][:10]} -> {new[:10]}")
    return 0


# --- views for the autopilot ----------------------------------------------------------------


def _last_line(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 2048))
            tail = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return "(no log)"
    lines = [x.strip() for x in tail.splitlines() if x.strip()]
    return lines[-1][:100] if lines else "(empty log)"


def sweep_lines(reg: Registry, deps: Deps, since: float, cap: int = 12) -> list[str]:
    """The RUN JOBS block: every running job, and every job changed since `since`."""
    jobs = sorted(_view(reg, deps).values(), key=lambda r: r["started_at"])
    out = []
    for r in jobs:
        changed = r["changed_at"] > since
        if r["status"] != "running" and not changed:
            continue
        head = f"  {'CHANGED ' if changed else ''}{r['id']} {r['kind']} {r['mode']} "
        if r["status"] == "running":
            age = (deps.now() - r["started_at"]) / 3600
            log = _last_line(r["log"]) if r.get("log") else "(no log)"
            out.append(f"{head}running age {age:.1f} h{_stale_text(r, deps)} | log: {log}")
        else:
            out.append(f"{head}{_fmt_status(r)} rc={r['rc']} results: {r['results']}")
    if not out:
        return []
    if len(out) > cap:
        out[cap:] = [f"  ... ({len(out) - cap} more jobs)"]
    return ["RUN JOBS (registry; CHANGED = changed since the last session started):", *out]


def changed_since(reg: Registry, deps: Deps, since: float) -> bool:
    """True when a job that is no longer running changed after `since` (a session's start).
    A running job's own start is not a change a session needs to see again."""
    return any(
        r["status"] != "running" and r["changed_at"] > since for r in _view(reg, deps).values()
    )


def poll(reg: Registry, deps: Deps, *, flag: bool = True) -> tuple[int, str]:
    """(running jobs, change token). A token change means a session should look. With `flag`,
    a running job whose log went stale is flagged once per stale episode, which changes it."""

    def fn(data: Jobs) -> tuple[int, str]:
        for r in data.values():
            _reconcile(r, deps)
            if r["status"] != "running":
                continue
            if stale_age(r, deps) is None:
                r["stale_flagged_at"] = None
            elif flag and not r.get("stale_flagged_at"):
                r["stale_flagged_at"] = deps.now()
                r["stale_episode"] = int(r.get("stale_episode", 0)) + 1
        key = [
            (r["id"], r["status"], r["changed_at"], r.get("stale_episode", 0))
            for r in data.values()
        ]
        return sum(r["status"] == "running" for r in data.values()), json.dumps(sorted(key))

    return reg.update(fn)


# --- CLI ------------------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    top.add_argument("--registry", type=Path, help="default: <git common dir>/<PKG>")
    top.add_argument("--root", type=Path, default=Path.cwd())
    sub = top.add_subparsers(dest="verb", required=True)
    s = sub.add_parser("start", help="start a job: ... start --id X ... -- <cmd...>")
    s.add_argument("--id", required=True)
    s.add_argument("--kind", required=True, choices=KINDS)
    s.add_argument("--mode", choices=MODES)
    s.add_argument("--results", required=True)
    s.add_argument("--hold-suites", action="store_true")
    s.add_argument("--retries", type=int, default=0)
    s.add_argument("--retry-on-rc", type=int, action="append")
    s.add_argument("--progress-glob", default="")
    s.add_argument("--stale-hours", type=float, default=2.0)
    ls = sub.add_parser("list")
    ls.add_argument("--changed-since", help="an ISO time")
    for verb in ("status", "stop", "_wrap"):
        sub.add_parser(verb).add_argument("id")
    u = sub.add_parser("unpark")
    u.add_argument("id")
    u.add_argument("--mode", choices=MODES)
    m = sub.add_parser("move")
    m.add_argument("id")
    m.add_argument("--to", required=True)
    m.add_argument("--reason", required=True)
    return top


def main(argv: list[str] | None = None, deps: Deps | None = None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    cmd: list[str] = []
    if "--" in args_in:
        cut = args_in.index("--")
        args_in, cmd = args_in[:cut], args_in[cut + 1 :]
    args = _parser().parse_args(args_in)
    d = deps or Deps()
    try:
        reg = Registry(args.registry or registry_path(args.root))
        match args.verb:
            case "start":
                if not cmd:
                    raise _fail("no command given", "put the command after `--`")
                spec = Spec(
                    args.id, args.kind, args.results, cmd, args.mode, args.hold_suites,
                    args.retries, tuple(args.retry_on_rc or [EXIT_RAM]), args.progress_glob,
                    args.stale_hours,
                )  # fmt: skip
                rec = start(reg, d, args.root, spec)
                print(f"{rec['id']}: running (mode {rec['mode']}, commit {rec['commit'][:10]})")
                return 0
            case "list":
                since = (
                    datetime.fromisoformat(args.changed_since).timestamp()
                    if args.changed_since
                    else None
                )
                return cmd_list(reg, d, since)
            case "status":
                return cmd_status(reg, d, args.id)
            case "stop":
                return cmd_stop(reg, d, args.id)
            case "unpark":
                return cmd_unpark(reg, d, args.id, args.mode)
            case "move":
                return cmd_move(reg, d, args.root, args.id, args.to, args.reason)
            case _:
                run_wrapper(reg, d, args.id)
                return 0
    except JobError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
