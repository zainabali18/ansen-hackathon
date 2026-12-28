"""Audit trail: one JSON line per event (request, reply, decision, verdict, memory update)."""
from __future__ import annotations

import json
import time
from pathlib import Path


class RunLogger:
    def __init__(self, run_dir: Path):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.run_dir / "log.jsonl"
        self._fh = self.path.open("a", encoding="utf-8")

    def event(self, event_name: str, **data) -> None:
        line = {"ts": round(time.time(), 3), "event": event_name, **data}
        self._fh.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()
