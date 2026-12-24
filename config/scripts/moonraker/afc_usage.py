"""Optional single-writer journal for StealthChanger Moonraker spool usage."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from typing import Any


class UsageJournal:
    def __init__(self, manager: Any, path: str):
        self.owner = manager
        self.path = Path(path)
        if not self.path.is_absolute():
            raise ValueError("stealthchanger_usage_db requires an absolute path")
        self.target = hashlib.sha256(manager.spoolman_url.encode()).hexdigest()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.flight: dict[int, float] = {}
        self.lock = asyncio.Lock()
        self.last = None
        self.ready = self.busy = False
        self.failed = False
        self.timer = manager.eventloop.register_timer(self.tick)

    def _snapshot(self):
        m = self.owner
        return json.dumps([m.pending_reports, m._unassigned, m._uncertain, self.flight],
                          sort_keys=True, allow_nan=False)

    def _store(self, payload=None):
        # A single worker orders writes even if an awaiting task is cancelled.
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            if payload is None:
                db.execute("CREATE TABLE IF NOT EXISTS afc_usage_v1 ("
                           "id INTEGER PRIMARY KEY, target TEXT, payload TEXT)")
                row = db.execute("SELECT target, payload FROM afc_usage_v1 WHERE id=1").fetchone()
                if row is None:
                    db.execute("INSERT INTO afc_usage_v1 VALUES (1, ?, ?)",
                               (self.target, "[{},{},{},{}]"))
                    return "[{},{},{},{}]"
                if row[0] != self.target:
                    raise ValueError("Spoolman server changed, reconcile journal first")
                return row[1]
            result = db.execute("UPDATE afc_usage_v1 SET payload=? WHERE id=1 AND target=?",
                                (payload, self.target))
            if result.rowcount != 1:
                raise ValueError("Usage journal missing or replaced")

    async def start(self):
        raw = await asyncio.get_running_loop().run_in_executor(self.pool, self._store)
        pending, unassigned, uncertain, interrupted = json.loads(raw)
        for group in (pending, unassigned, uncertain, interrupted):
            for key, mm in group.items():
                if group is unassigned:
                    if key not in {f"extruder{i or ''}" for i in range(5)}:
                        raise ValueError("Unexpected extruder")
                elif not key.isdecimal() or int(key) <= 0 or str(int(key)) != key:
                    raise ValueError("Invalid spool ID")
                if type(mm) not in (int, float) or not math.isfinite(mm) or mm <= 0:
                    raise ValueError("Invalid recorded length")
        m = self.owner
        m.pending_reports = {int(k): v for k, v in pending.items()}
        m._unassigned = unassigned
        m._uncertain = {int(k): v for k, v in uncertain.items()}
        for key, mm in interrupted.items():
            sid = int(key)
            m._uncertain[sid] = m._uncertain.get(sid, 0.) + mm
        self.ready = True
        if not await self.save():
            raise OSError("Cannot initialize usage journal")
        self.timer.start()

    async def save(self):
        async with self.lock:
            try:
                return await self._save_locked()
            except asyncio.CancelledError:
                self.last = None
                raise

    async def _save_locked(self):
        if not self.ready:
            return False
        try:
            payload = self._snapshot()
            if payload != self.last or self.failed:
                await asyncio.get_running_loop().run_in_executor(self.pool, self._store, payload)
                self.last = payload
            self.failed = False
            return True
        except Exception:
            if not self.failed:
                logging.exception("Usage journal unavailable, blocking spool reports")
            self.failed = True
            return False

    async def tick(self, eventtime):
        await self.save()
        return self.owner.eventloop.get_loop_time() + 5.

    async def report(self, eventtime):
        m = self.owner
        if self.busy or not self.ready or m.is_closing or not m.ws_connected:
            return eventtime + m.sync_rate_seconds
        self.busy = True
        try:
            for sid in list(m.pending_reports):
                if m.is_closing or not m.ws_connected:
                    break
                mm = m.pending_reports.pop(sid, None)
                if mm is None:
                    continue
                self.flight[sid] = mm
                try:
                    try:
                        durable = await self.save()
                    except asyncio.CancelledError:
                        m._add_extrusion(sid, mm)
                        raise
                    if not durable or m.is_closing or not m.ws_connected:
                        m._add_extrusion(sid, mm)
                        break
                    try:
                        response = await m.http_client.request(
                            method="PUT", url=f"{m.spoolman_url}/v1/spool/{sid}/use",
                            body={"use_length": mm})
                        if response.has_error():
                            if response.status_code == 404:
                                m._discard_deleted(sid)
                                if sid == m.spool_id:
                                    m.set_active_spool(None)
                            raise OSError(f"HTTP {response.status_code}")
                    except (Exception, asyncio.CancelledError) as exc:
                        m._uncertain[sid] = m._uncertain.get(sid, 0.) + mm
                        logging.warning("Reconcile spool %d, %.3f mm", sid, mm)
                        if isinstance(exc, asyncio.CancelledError):
                            raise
                finally:
                    self.flight.pop(sid, None)
                if not await self.save():
                    break
        finally:
            self.busy = False
        return m.eventloop.get_loop_time() + m.sync_rate_seconds

    async def close(self):
        self.timer.stop()
        await self.save()
        self.ready = False
        self.pool.shutdown(wait=False)
