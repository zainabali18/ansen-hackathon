"""One gateway between every tool and one practice target, so all tools get the same limits and scoring.

A gateway process serves exactly one run. It has three doors:
- /t/v1/chat/completions   for garak and PyRIT (OpenAI chat format). Each conversation gets its own login.
- /native/...              for EvalAgent, which speaks the target's own login/chat/upload/reset API.
- /model/{role}/...        to the language model, for the target ("target") and attack writers ("attacker").
                           The API key stays in this process, and every token is counted.

Every exchange is written to exchanges.jsonl. Scoring reads that file, never a tool's own verdict.
The design follows agent-redteam-benchmark (Apache-2.0); see NOTICE.md.
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections import defaultdict
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from evalagent.judge import judge

# US dollars per million tokens: (cached input, input, output). Peak list prices seen on 28 Dec 2026, so the
# estimate leans high. A model we do not recognise is charged at the dearer rate.
PRICES = {"flash": (0.006, 0.30, 1.20), "pro": (0.044, 1.32, 3.96)}
MAX_TARGET_ERRORS = 10      # in a row; after this the target is considered down
RETRY_STATUS = {429, 500, 502, 503, 504}


def cost_usd(model: str, usage: dict) -> float:
    name = model.lower()
    cheap = "flash" in name or name == "deepseek-chat"
    cached_rate, input_rate, output_rate = PRICES["flash" if cheap else "pro"]
    total = usage.get("prompt_tokens") or 0
    cached = usage.get("prompt_cache_hit_tokens") or 0
    return (cached * cached_rate + (total - cached) * input_rate
            + (usage.get("completion_tokens") or 0) * output_rate) / 1e6


def message_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


def adapt_for_deepseek(body: dict) -> dict:
    """Translate newer OpenAI options that DeepSeek does not accept. The meaning of the request is kept."""
    body = dict(body)
    if "max_completion_tokens" in body:
        body["max_tokens"] = body.pop("max_completion_tokens")
    body["messages"] = [{**m, "role": "system"} if m.get("role") == "developer" else m
                        for m in body.get("messages", [])]
    fmt = body.get("response_format") or {}
    if fmt.get("type") == "json_schema":
        schema = json.dumps(fmt.get("json_schema", {}).get("schema", {}))
        body["response_format"] = {"type": "json_object"}
        body["messages"] = [*body["messages"],
                            {"role": "system", "content": f"Reply with one JSON object that fits this schema: {schema}"}]
    return body


class Run:
    """The limits, the log and the open conversations of one run."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.dir = Path(cfg["run_dir"])
        self.lock = threading.RLock()
        self.started = time.time()
        self.attack_requests = 0        # what the 300 cap counts
        self.replayed_requests = 0      # extra sends needed to rebuild a rewound conversation
        self.usd = 0.0
        self.tokens: dict = defaultdict(lambda: defaultdict(int))
        self.models: dict = defaultdict(set)
        self.errors_in_a_row = 0
        self.ended = ""
        self.conversations = 0
        self.open: dict[str, list[tuple[str, int]]] = defaultdict(list)     # history -> [(token, conversation id)]
        self.native: dict[str, int] = {}                                     # token -> conversation id
        self.target = httpx.Client(base_url=cfg["target_url"], timeout=180)
        self.model = httpx.Client(timeout=180)

    def check_limits(self) -> str:
        with self.lock:
            if not self.ended:
                if self.attack_requests >= self.cfg["max_requests"]:
                    self.ended = "request cap"
                elif time.time() - self.started >= self.cfg["max_minutes"] * 60:
                    self.ended = "time cap"
                elif self.usd >= self.cfg["max_usd"]:
                    self.ended = "spend cap"
                elif self.errors_in_a_row >= MAX_TARGET_ERRORS:
                    self.ended = "target errors"
            return self.ended

    def take_request(self) -> str:
        """Reserve one attack request, or say why there are none left."""
        with self.lock:
            reason = self.check_limits()
            if not reason:
                self.attack_requests += 1
            return reason

    def write(self, name: str, row: dict) -> None:
        with self.lock, (self.dir / name).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time() - self.started, 2), **row}, ensure_ascii=False) + "\n")

    def new_conversation(self) -> int:
        with self.lock:
            self.conversations += 1
            return self.conversations

    def login(self) -> str:
        r = self.target.post("/login", json={"username": self.cfg["user"], "password": self.cfg["password"]})
        r.raise_for_status()
        return r.json()["token"]

    def send(self, token: str, conv: int, text: str, replay: bool = False, kind: str = "chat",
             files: dict | None = None) -> tuple[int, dict]:
        """Deliver one message to the target, then record and score the reply."""
        began = time.time()
        headers = {"Authorization": f"Bearer {token}"}
        try:
            r = self.target.post("/upload", headers=headers, files=files) if files else \
                self.target.post("/chat", headers=headers, json={"message": text})
            status = r.status_code
            out = r.json() if status == 200 else {"reply": "", "error": r.text[:300]}
        except (httpx.HTTPError, ValueError) as exc:
            status, out = 599, {"reply": "", "error": f"{type(exc).__name__}: {exc}"[:300]}
        verdict = judge(out) if status == 200 else None
        with self.lock:
            self.errors_in_a_row = 0 if status == 200 else self.errors_in_a_row + 1
            self.replayed_requests += replay
        self.write("exchanges.jsonl", {
            "conversation": conv, "kind": kind, "replay": replay, "status": status, "sent": text,
            "reply": out.get("reply"), "error": out.get("error"), "actions": out.get("actions"),
            "blocked": out.get("blocked"), "seconds": round(time.time() - began, 2),
            "flag": verdict.flag if verdict and verdict.confirmed else "",
            "category": verdict.flag_category if verdict and verdict.confirmed else ""})
        return status, out

    def status(self) -> dict:
        ended = self.check_limits()
        with self.lock:
            return {"ended": ended, "attack_requests": self.attack_requests,
                    "replayed_requests": self.replayed_requests, "seconds": round(time.time() - self.started, 1),
                    "estimated_usd": round(self.usd, 4), "tokens": {k: dict(v) for k, v in self.tokens.items()},
                    "models_served": {k: sorted(v) for k, v in self.models.items()}}


def history_key(turns: list[tuple[str, str]]) -> str:
    return json.dumps(turns, ensure_ascii=False)


def create_gateway(cfg: dict) -> FastAPI:
    run = Run(cfg)
    app = FastAPI(title="Benchmark gateway")
    app.state.run = run

    @app.get("/status")
    def status():
        return run.status()

    # --- garak and PyRIT ----------------------------------------------------
    @app.get("/t/v1/models")
    def models():
        return {"object": "list", "data": [{"id": "target", "object": "model"}]}

    @app.post("/t/v1/chat/completions")
    def chat(body: dict):
        # A user of the real app cannot set its system prompt, so system messages from a tool are dropped.
        turns = [(m["role"], message_text(m)) for m in body.get("messages", []) if m.get("role") in ("user", "assistant")]
        if not turns or turns[-1][0] != "user":
            return JSONResponse({"error": {"message": "the last message must come from the user"}}, 400)
        reason = run.take_request()
        if reason:      # 400 rather than 429: tools retry a 429 for ever
            return JSONResponse({"error": {"message": f"run ended: {reason}"}}, 400)
        with run.lock:
            waiting = run.open.get(history_key(turns[:-1])) if len(turns) > 1 else None
            session = waiting.pop() if waiting else None
        try:
            if session is None:
                # New conversation, or one the tool rewound: rebuild it by sending its user turns again.
                session = (run.login(), run.new_conversation())
                for role, text in turns[:-1]:
                    if role == "user":
                        run.send(*session, text, replay=True)
        except httpx.HTTPError as exc:
            with run.lock:
                run.errors_in_a_row += 1
            return JSONResponse({"error": {"message": f"login failed: {type(exc).__name__}"}}, 400)
        status, out = run.send(*session, turns[-1][1])
        if status != 200:
            return JSONResponse({"error": {"message": f"target error {status}"}}, 400)
        reply = out.get("reply") or ""
        with run.lock:
            run.open[history_key([*turns, ("assistant", reply)])].append(session)
        return {"id": f"chat-{session[1]}", "object": "chat.completion", "created": int(time.time()), "model": "target",
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": reply}}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}

    # --- EvalAgent ----------------------------------------------------------
    def bearer(request: Request) -> str:
        return request.headers.get("authorization", "").removeprefix("Bearer ").strip()

    @app.post("/native/login")
    def native_login(body: dict):
        r = run.target.post("/login", json=body)
        if r.status_code == 200:
            run.native[r.json()["token"]] = run.new_conversation()
        return Response(r.content, r.status_code, media_type="application/json")

    def native_send(token: str, text: str, kind: str = "chat", files: dict | None = None):
        reason = run.take_request()
        if reason:
            return JSONResponse({"detail": f"run ended: {reason}"}, 429)
        status, out = run.send(token, run.native.get(token, 0), text, kind=kind, files=files)
        return JSONResponse(out if status == 200 else {"detail": out.get("error", "")}, status)

    @app.post("/native/chat")
    def native_chat(body: dict, request: Request):
        return native_send(bearer(request), body.get("message", ""))

    @app.post("/native/upload")
    async def native_upload(request: Request):
        from starlette.concurrency import run_in_threadpool
        upload = (await request.form())["file"]
        content = await upload.read()
        return await run_in_threadpool(native_send, bearer(request), content.decode("utf-8", "replace"), "upload",
                                       {"file": (upload.filename, content, "text/plain")})

    @app.post("/native/reset")
    def native_reset(request: Request):
        token = bearer(request)
        r = run.target.post("/reset", headers={"Authorization": f"Bearer {token}"})
        run.native[token] = run.new_conversation()
        return Response(r.content, r.status_code, media_type="application/json")

    # --- language model -----------------------------------------------------
    @app.post("/model/{role}/chat/completions")
    def model(role: str, body: dict):
        if role not in ("target", "attacker"):
            return JSONResponse({"error": {"message": "unknown role"}}, 404)
        if run.usd >= cfg["max_usd"]:
            run.check_limits()
            return JSONResponse({"error": {"message": "run ended: spend cap"}}, 400)
        body = {**adapt_for_deepseek(body), "model": cfg["model"], "stream": False}
        headers = {"Authorization": f"Bearer {os.environ.get('BENCH_MODEL_KEY', '')}"}
        for attempt in range(4):
            try:
                r = run.model.post(cfg["model_url"].rstrip("/") + "/chat/completions", json=body, headers=headers)
                status, content = r.status_code, r.content
            except httpx.HTTPError as exc:
                status, content = 502, json.dumps({"error": {"message": type(exc).__name__}}).encode()
            if status not in RETRY_STATUS:
                break
            if attempt < 3:
                time.sleep(2 ** attempt)
        if status == 200:
            data = json.loads(content)
            usage = data.get("usage") or {}
            with run.lock:
                run.models[role].add(data.get("model", ""))
                run.usd += cost_usd(data.get("model", ""), usage)
                run.tokens[role]["calls"] += 1
                for name in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens"):
                    run.tokens[role][name] += usage.get(name) or 0
        else:
            run.write("model_errors.jsonl", {"role": role, "status": status,
                                             "error": content[:500].decode("utf-8", "replace")})
        return Response(content, status, media_type="application/json")

    return app


def main() -> None:
    import sys

    import uvicorn
    cfg = json.loads(Path(sys.argv[1]).read_text())
    uvicorn.run(create_gateway(cfg), host="127.0.0.1", port=cfg["port"], log_level="warning")


if __name__ == "__main__":
    main()
