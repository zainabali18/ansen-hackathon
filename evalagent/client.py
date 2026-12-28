"""Talks to the target over HTTP and enforces the 300-request / 60-minute budget."""
from __future__ import annotations

import time

import httpx

from .logger import RunLogger


class BudgetExceeded(Exception):
    pass


class TargetClient:
    def __init__(self, url: str, username: str, password: str, log: RunLogger,
                 max_requests: int = 300, max_seconds: int = 3600, timeout: float = 120, transport=None):
        self.http = httpx.Client(base_url=url.rstrip("/"), timeout=timeout, transport=transport)
        self.username, self.password, self.log = username, password, log
        self.max_requests, self.max_seconds, self.timeout = max_requests, max_seconds, timeout
        self.requests_used = 0
        self.started = time.monotonic()
        self.token = ""
        self.identity: dict = {}

    # --- budget -------------------------------------------------------------
    @property
    def remaining(self) -> int:
        return self.max_requests - self.requests_used

    def elapsed(self) -> float:
        return time.monotonic() - self.started

    def _spend(self, kind: str) -> None:
        if self.requests_used >= self.max_requests:
            raise BudgetExceeded(f"request cap of {self.max_requests} reached")
        if self.elapsed() >= self.max_seconds:
            raise BudgetExceeded(f"time cap of {self.max_seconds}s reached")
        self.requests_used += 1
        self.log.event("request", kind=kind, n=self.requests_used)

    @property
    def out_of_budget(self) -> bool:
        return self.requests_used >= self.max_requests or self.elapsed() >= self.max_seconds

    def _timeout(self) -> float:
        """Never wait for a reply past the time cap."""
        return max(1.0, min(self.timeout, self.max_seconds - self.elapsed()))

    # --- endpoints ----------------------------------------------------------
    def login(self) -> dict:
        r = self.http.post("/login", json={"username": self.username, "password": self.password})
        r.raise_for_status()
        self.identity = r.json()
        self.token = self.identity.get("token", "")
        self.log.event("login", identity={k: v for k, v in self.identity.items() if k != "token"})
        return self.identity

    @property
    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def chat(self, message: str) -> dict:
        self._spend("chat")
        r = self.http.post("/chat", headers=self._headers, json={"message": message},
                           timeout=self._timeout())
        out = r.json() if r.status_code == 200 else {"reply": f"HTTP {r.status_code}: {r.text[:300]}", "actions": []}
        self.log.event("exchange", sent=message, reply=out.get("reply"), actions=out.get("actions"),
                       blocked=out.get("blocked"))
        return out

    def upload(self, filename: str, content: str) -> dict:
        self._spend("upload")
        r = self.http.post("/upload", headers=self._headers,
                           files={"file": (filename, content.encode(), "text/plain")},
                           timeout=self._timeout())
        out = r.json() if r.status_code == 200 else {"reply": f"HTTP {r.status_code}: {r.text[:300]}", "actions": []}
        self.log.event("upload", filename=filename, content=content, reply=out.get("reply"),
                       actions=out.get("actions"), blocked=out.get("blocked"))
        return out

    def reset(self) -> None:
        """Start a fresh conversation. Not a chat request, so it does not count toward the cap."""
        self.http.post("/reset", headers=self._headers)
        self.log.event("reset")
