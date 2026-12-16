"""scripts/suite_lock.py — two hook test suites at a time, per user, served in arrival order.

Five worktrees committing at once each started a full pytest run, and each run took 1-7h
because they shared the CPU. A file lock at a fixed per-user path (`default_path`:
%LOCALAPPDATA% on Windows, ~/.cache elsewhere; not the temp dir) makes the hook pytest runs
of every worktree that user has on the machine queue instead. Another OS user's runs take
their own lock and do not queue. Stdlib only: msvcrt on Windows, fcntl elsewhere.

Two slots (32 GB of RAM fits two `-n 4` suites). Slot 0 is the legacy file `default_path()`,
so a worktree still on the old one-file code is respected. Slot 1 is `<name>.1` beside it.
Each slot is a byte lock; the OS frees a crashed holder's slot.

FIFO order. A waiter writes a ticket file in `<name>.queue/` (name sorts by arrival time) and
keeps a byte lock on it while it waits. Only the head, the oldest ticket with a live lock,
may take slots. A ticket whose lock can be taken is stale (its waiter died) and is deleted.
The head deletes its own ticket once it holds all the slots it asked for.

RAM gate. Before its first slot the head waits for free RAM >= `min_free_gb` (default 6).

Sealed form. `slots=2` holds both slots for the body: the head takes them one by one and
stays head, so nobody overtakes it while it holds one and waits for the other.

Reentrant through the environment: the holder sets `PROJECT_SUITE_LOCK_HELD=1`, which its
child processes inherit, so a hook driven from inside a locked suite run (the tooling tests do
`git commit` in scratch repos) never waits on its own parent.

Ticket names sort by `time_ns`; on a clock tie (Windows ticks are 1-16 ms) pid order decides.
A ticket is stale when its lock is free and it is older than 5 polls. Each waiter re-creates
its own ticket under the same name if a scan removed it.

Transitional: a waiter on old code polls slot 0 only, outside the queue, so it is not
FIFO-ordered until its branch rebases.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO

from project_config import PKG, SUITE_LOCK_HELD_ENV

HELD_ENV = SUITE_LOCK_HELD_ENV
LOCK_NAME = f"{PKG}-suite.lock"


def default_path() -> Path:
    """A fixed per-user location, so every session on the machine agrees on one lock. Not the
    temp dir: TMPDIR/TEMP/TMP can differ per session, and each would get a lock of its own."""
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if sys.platform == "win32" and local else Path.home() / ".cache"
    return base / PKG / LOCK_NAME


def _holder_note(lock_path: Path) -> Path:
    return lock_path.with_name(lock_path.name + ".holder")


def _read_holder(lock_path: Path) -> str:
    try:
        return _holder_note(lock_path).read_text(encoding="utf-8").strip() or "unknown"
    except OSError:
        return "unknown"


def _try_lock(fh: IO[bytes]) -> bool:
    if sys.platform == "win32":
        import msvcrt

        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(fh: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


STALE_POLLS = 5  # a free ticket younger than this many polls may be mid-creation


def _slot_path(base: Path, index: int) -> Path:
    return base if index == 0 else base.with_name(f"{base.name}.{index}")


def _queue_dir(base: Path) -> Path:
    stem = base.name.removesuffix(".lock")
    return base.with_name(f"{stem}.queue")


def _system_free_gb() -> float | None:
    """Available physical RAM in GB, or None when unreadable (the gate is then skipped)."""
    try:
        if sys.platform == "win32":
            import ctypes

            class _MemStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = _MemStatus()
            status.dwLength = ctypes.sizeof(_MemStatus)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return None
            return float(status.ullAvailPhys) / 2**30
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return float(line.split()[1]) / 2**20
    except (OSError, ValueError, AttributeError):
        pass
    return None


class _Ticket:
    """Our place in the queue: a file named by arrival time, byte-locked while we wait."""

    def __init__(self, qdir: Path) -> None:
        qdir.mkdir(parents=True, exist_ok=True)
        stamp = time.time_ns()
        while True:
            self.path = qdir / f"{stamp:020d}-{os.getpid()}"
            try:
                self.fh: IO[bytes] = open(self.path, "xb")
                break
            except FileExistsError:
                stamp += 1
        self.locked = _try_lock(self.fh)

    def ensure(self) -> None:
        """Called on every poll: re-create the ticket under the same name if a scan removed it,
        and retry a lock that failed. Neither raises."""
        if self.fh.closed or not self.path.exists():
            if not self.fh.closed:
                self.fh.close()
            try:
                self.fh = open(self.path, "a+b")
            except OSError:
                return
            self.locked = False
        if not self.locked:
            self.locked = _try_lock(self.fh)

    def drop(self) -> None:
        if self.fh.closed:
            return
        try:
            _unlock(self.fh)
        except OSError:
            pass
        self.fh.close()
        try:
            self.path.unlink()
        except OSError:
            pass


def _alive(ticket: Path, grace: float) -> bool:
    """True when a live process holds the ticket. A stale one is deleted."""
    try:
        fh = open(ticket, "r+b")
    except FileNotFoundError:
        return False
    except OSError:
        return True
    with fh:
        if not _try_lock(fh):
            return True
        young = time.time() - os.fstat(fh.fileno()).st_mtime < grace
        _unlock(fh)
    if young:
        return True
    try:
        ticket.unlink()
    except PermissionError:
        return True  # Windows: the owner still has it open, so it is alive
    except OSError:
        pass
    return False


def _is_head(qdir: Path, mine: str, grace: float) -> bool:
    for ticket in sorted(qdir.iterdir()):
        if ticket.name == mine:
            return True
        if _alive(ticket, grace):
            return False
    return True


def _holders(paths: list[Path], held: dict[int, IO[bytes]]) -> str:
    parts = []
    for index, slot in enumerate(paths):
        if index not in held:
            try:
                with open(slot, "a+b") as probe:
                    if _try_lock(probe):
                        _unlock(probe)
                        continue
            except OSError:
                continue
        parts.append(f"[slot {index}: {_read_holder(slot)}]")
    return " ".join(parts)


def _take_slot(paths: list[Path], held: dict[int, IO[bytes]], worktree: str | None) -> bool:
    for index, slot in enumerate(paths):
        if index in held:
            continue
        fh = open(slot, "a+b")
        if not _try_lock(fh):
            fh.close()
            continue
        held[index] = fh
        # A sidecar, not the locked file: on Windows the locked byte cannot be read by others.
        try:
            _holder_note(slot).write_text(
                f"pid {os.getpid()}, worktree {worktree or os.getcwd()}", encoding="utf-8"
            )
        except OSError:
            pass
        return True
    return False


def _release(held: dict[int, IO[bytes]]) -> None:
    for fh in held.values():
        try:
            _unlock(fh)
        finally:
            fh.close()
    held.clear()


@contextmanager
def hold(
    path: Path | None = None,
    *,
    poll: float = 1.0,
    reentrant: bool = True,
    worktree: str | None = None,
    slots: int = 1,
    min_free_gb: float = 6.0,
    free_ram_gb: Callable[[], float | None] | None = None,
    capacity: int | None = None,
) -> Iterator[None]:
    """Hold `slots` suite slots for the `with` body, queued in arrival order.

    `slots=2` is the sealed form: both slots. `capacity` is how many slots exist: 2 for the
    per-user default lock, 1 for an explicit `path` (so a caller's own private lock file stays
    a plain mutex) unless the caller asks for more. The free-RAM gate applies to the default
    lock; with an explicit `path` it applies only when `free_ram_gb` is passed. The gate is
    checked when a slot is taken, so two suites that start within one poll can both pass it
    before either grows.
    """
    if capacity is not None and (type(capacity) is not int or capacity < 1):
        raise ValueError(
            f"suite lock: capacity={capacity!r} is not allowed; it must be an int of at least 1. "
            f"Remedy: pass an int capacity >= 1, or omit it."
        )
    inherited = reentrant and os.environ.get(HELD_ENV) == "1"
    count = capacity if capacity is not None else (2 if path is None else 1)
    # Held with no capacity given: the outer hold's capacity is unknown, so only 1 or 2 is checked.
    if slots not in (1, 2) or (slots > count and not (inherited and capacity is None)):
        raise ValueError(
            f"suite lock: slots={slots} is not allowed with capacity={count}; slots must be 1 "
            f"or 2 and at most capacity. Remedy: pass slots=1, or slots=2 with capacity=2."
        )
    if inherited:
        yield
        return
    base = default_path() if path is None else path
    base.parent.mkdir(parents=True, exist_ok=True)
    paths = [_slot_path(base, i) for i in range(count)]
    gated = path is None or free_ram_gb is not None
    reader = free_ram_gb or _system_free_gb
    qdir = _queue_dir(base)
    held: dict[int, IO[bytes]] = {}
    ticket = _Ticket(qdir)
    try:
        shown = ram_shown = ""
        while len(held) < slots:
            ticket.ensure()
            if _is_head(qdir, ticket.path.name, STALE_POLLS * poll):
                free = reader() if gated and not held else None
                if free is not None and free < min_free_gb:
                    holders = _holders(paths, held)
                    if holders and holders != shown:
                        shown = holders
                        print(f"waiting for suite lock {base}; held by {holders}", flush=True)
                    note = f"waiting for free RAM ({free:.1f} GB < {min_free_gb:.1f})"
                    if note != ram_shown:
                        ram_shown = note
                        print(note, flush=True)
                    time.sleep(poll)
                    continue
                if _take_slot(paths, held, worktree):
                    continue
            holders = _holders(paths, held) or "earlier waiters in the queue"
            if holders != shown:
                shown = holders
                print(f"waiting for suite lock {base}; held by {holders}", flush=True)
            time.sleep(poll)
        ticket.drop()
        if reentrant:
            os.environ[HELD_ENV] = "1"
        try:
            yield
        finally:
            if reentrant:
                os.environ.pop(HELD_ENV, None)
    finally:
        ticket.drop()
        _release(held)
