"""MOD-20 APScheduler Service with OS-level Single-Instance Lock preventing duplicate schedules."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from apscheduler.schedulers.background import BackgroundScheduler


class DuplicateSchedulerError(RuntimeError):
    """Raised when another IMS scheduler instance already holds the single-instance lock."""


class SingleInstanceLock:
    """OS-enforced non-blocking file lock (Windows msvcrt / POSIX fcntl)."""

    def __init__(self, lock_path: Path) -> None:
        self._path = lock_path
        self._fh: Any = None

    def acquire(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self._path, "a+b")
        try:
            if os.name == "nt":
                import msvcrt

                self._fh.seek(0)
                if self._path.stat().st_size == 0:
                    self._fh.write(b"0")
                    self._fh.flush()
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self._fh.close()
            self._fh = None
            raise DuplicateSchedulerError(f"Scheduler lock already held: {self._path}") from exc

    def release(self) -> None:
        if self._fh is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        finally:
            self._fh.close()
            self._fh = None


class BackgroundSchedulerService:
    def __init__(self, lock_path: Path, *, timezone_name: str = "UTC") -> None:
        self._lock = SingleInstanceLock(lock_path)
        self._scheduler = BackgroundScheduler(timezone=timezone_name)
        self._started = False

    def register_interval_job(self, job_id: str, func: Callable[[], None], seconds: int) -> None:
        self._scheduler.add_job(func, "interval", seconds=seconds, id=job_id, replace_existing=True, max_instances=1)

    def start(self) -> None:
        if self._started:
            return
        self._lock.acquire()
        self._scheduler.start()
        self._started = True

    def shutdown(self) -> None:
        if not self._started:
            return
        try:
            self._scheduler.shutdown(wait=False)
        finally:
            self._lock.release()
            self._started = False

    def list_jobs(self) -> list[dict[str, str]]:
        return [{"id": job.id, "name": job.name} for job in self._scheduler.get_jobs()]

    @property
    def is_running(self) -> bool:
        return self._started and self._scheduler.running
