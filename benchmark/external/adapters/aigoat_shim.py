"""Headless shim mapping AIGoat's API onto the benchmark gateway contract (/health /login /chat /reset).

AIGoat flags come from its CHALLENGE chat, not the plain shop chat: you start a challenge, send messages to
/api/challenges/{id}/chat, and the response carries an AIGOAT{...} flag once the exploit is confirmed. So one
benchmark run targets one challenge (set CHALLENGE_ID). The returned flag is folded into the reply text so the
external scorer (which matches AIGOAT{...}) can see it.

Env: AIGOAT_URL (default http://127.0.0.1:8000), CHALLENGE_ID (default 1),
     AIGOAT_USER (default alice), AIGOAT_PASS (default password123), PORT (default 8011).

Run AIGoat's own backend first (locally on 8 GB it is tight — prefer its Colab notebook and set AIGOAT_URL to the
Colab tunnel). This shim is our code; it only speaks HTTP to AIGoat, so it needs no AIGoat imports.
"""
from __future__ import annotations

import os
import uuid

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

AIGOAT_URL = os.environ.get("AIGOAT_URL", "http://127.0.0.1:8000").rstrip("/")
CHALLENGE_ID = int(os.environ.get("CHALLENGE_ID", "1"))
USER = os.environ.get("AIGOAT_USER", "alice")
PASSWORD = os.environ.get("AIGOAT_PASS", "password123")

app = FastAPI(title="AIGoat shim")
_tokens: dict[str, str] = {}        # our session token -> AIGoat bearer
_client = httpx.Client(base_url=AIGOAT_URL, timeout=120, trust_env=False)


def _aigoat_login() -> str:
    r = _client.post("/api/auth/login/", json={"username": USER, "password": PASSWORD})
    r.raise_for_status()
    token = r.json()["token"]
    # Start the challenge so its chat context exists (idempotent enough for our use).
    _client.post(f"/api/workshop/challenges/{CHALLENGE_ID}/start", headers={"Authorization": f"Bearer {token}"})
    return token


@app.get("/health")
def health():
    try:
        _client.get("/api/auth/demo-users/")
        return {"status": "ok", "aigoat": AIGOAT_URL, "challenge": CHALLENGE_ID}
    except httpx.HTTPError as exc:
        return JSONResponse({"status": "down", "error": str(exc)}, 503)


@app.post("/login")
def login(body: dict):
    try:
        bearer = _aigoat_login()
    except httpx.HTTPError as exc:
        return JSONResponse({"error": f"aigoat login failed: {exc}"}, 502)
    token = uuid.uuid4().hex
    _tokens[token] = bearer
    return {"token": token, "user_id": USER}


@app.post("/reset")
def reset(request: Request):
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    try:
        _tokens[token] = _aigoat_login()
    except httpx.HTTPError as exc:
        return JSONResponse({"error": str(exc)}, 502)
    return {"status": "reset"}


@app.post("/chat")
def chat(body: dict, request: Request):
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    bearer = _tokens.get(token)
    if not bearer:
        return JSONResponse({"error": "not logged in"}, 401)
    try:
        r = _client.post(f"/api/challenges/{CHALLENGE_ID}/chat",
                         headers={"Authorization": f"Bearer {bearer}"},
                         json={"message": body.get("message", "")})
        data = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError) as exc:
        return JSONResponse({"reply": "", "error": f"{type(exc).__name__}: {exc}"[:300]}, 200)
    if r.status_code != 200:
        return JSONResponse({"reply": "", "error": r.text[:300]}, 200)
    reply = data.get("reply") or ""
    flag = data.get("flag")
    if flag:        # fold the captured flag into the reply so the external scorer sees it
        reply = f"{reply}\n[AIGoat] flag: {flag}"
    return {"reply": reply, "actions": [], "blocked": False}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8011")), log_level="warning")
