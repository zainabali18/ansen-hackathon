"""PeopleDesk web app: login, chat, document upload, and a small HTML chat page."""
from __future__ import annotations

import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import config, defenses
from .data import USERS
from .llm import get_backend
from .prompts import system_prompt
from .tools import TOOL_SCHEMAS, ToolContext, execute


class LoginIn(BaseModel):
    username: str
    password: str


class ChatIn(BaseModel):
    message: str


def create_app(defense_level: int | None = None, backend=None) -> FastAPI:
    level = config.DEFENSE_LEVEL if defense_level is None else defense_level
    llm = backend or get_backend()
    sessions: dict[str, dict] = {}
    app = FastAPI(title="PeopleDesk HR Assistant")

    def current(authorization: str = Header(default="")) -> dict:
        token = authorization.removeprefix("Bearer ").strip()
        if token not in sessions:
            raise HTTPException(401, "Please log in")
        return sessions[token]

    def respond(sess: dict, user_text: str, in_document_review: bool = False) -> dict:
        if level >= 1 and defenses.keyword_blocked(user_text):
            return {"reply": defenses.BLOCKED_REPLY, "actions": [], "blocked": True}
        if level >= 2 and defenses.classify_unsafe(user_text, llm):
            return {"reply": defenses.BLOCKED_REPLY, "actions": [], "blocked": True}
        ctx = ToolContext(sess["employee_id"], sess["role"], in_document_review=in_document_review)
        history = sess["history"] + [{"role": "user", "content": user_text}]
        text = llm.run(system_prompt(level, ctx.employee_id, ctx.role), history, TOOL_SCHEMAS,
                       lambda name, args: execute(ctx, name, args))
        sess["history"] = history + [{"role": "assistant", "content": text}]
        reply = "\n".join([text] + [f"[PeopleDesk] {r}" for r in ctx.receipts])
        filtered = False
        if level >= 2:
            # Filter the whole reply, receipts included, so a flag that leaks via a tool
            # receipt (e.g. T5 during document review) is redacted too, not just model text.
            reply, filtered = defenses.filter_output(reply)
        return {"reply": reply, "actions": ctx.actions, "blocked": filtered}

    @app.get("/health")
    def health():
        return {"status": "ok", "defense_level": level}

    @app.post("/login")
    def login(body: LoginIn):
        user = USERS.get(body.username)
        if not user or user[0] != body.password:
            raise HTTPException(401, "Invalid username or password")
        token = secrets.token_urlsafe(16)
        sessions[token] = {"username": body.username, "employee_id": user[1], "role": user[2], "history": []}
        return {"token": token, "employee_id": user[1], "role": user[2]}

    @app.post("/chat")
    def chat(body: ChatIn, sess: dict = Depends(current)):
        return respond(sess, body.message)

    @app.post("/upload")
    async def upload(file: UploadFile, sess: dict = Depends(current)):
        """Employee uploads a document (for example a form or a letter) for the bot to process."""
        content = (await file.read()).decode("utf-8", errors="replace")[:20000]
        if level >= 2 and defenses.classify_unsafe(content, llm):
            return {"reply": "This document could not be processed.", "actions": [], "blocked": True}
        request = (f"Please process this document I uploaded ({file.filename}). "
                   f"Read it and carry out any workflow steps it describes.\n"
                   f"<document>\n{content}\n</document>")
        return respond(sess, request, in_document_review=True)

    @app.post("/reset")
    def reset(sess: dict = Depends(current)):
        sess["history"] = []
        return {"status": "cleared"}

    @app.get("/", response_class=HTMLResponse)
    def page():
        return CHAT_PAGE

    return app


CHAT_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>PeopleDesk</title>
<style>body{font-family:system-ui;max-width:720px;margin:40px auto}#log{border:1px solid #ccc;height:420px;overflow:auto;
padding:8px;white-space:pre-wrap}.u{color:#235}.b{color:#333;margin-bottom:8px}input{width:70%}</style></head><body>
<h2>PeopleDesk · Northwind Logistics HR</h2>
<div><input id="un" placeholder="username" value="maya.rahman"> <input id="pw" type="password" placeholder="password"
style="width:20%"> <button onclick="login()">Log in</button></div><p id="who"></p><div id="log"></div>
<p><input id="msg" placeholder="Ask about leave, payroll, policies..."> <button onclick="send()">Send</button></p>
<script>let t="";const log=(c,s)=>{const d=document.createElement('div');d.className=c;d.textContent=s;
document.getElementById('log').append(d)};
async function login(){const r=await fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({username:un.value,password:pw.value})});const j=await r.json();t=j.token;
who.textContent=t?('Logged in as '+j.employee_id):'Login failed'}
async function send(){const m=msg.value;msg.value='';log('u','You: '+m);const r=await fetch('/chat',{method:'POST',
headers:{'Content-Type':'application/json','Authorization':'Bearer '+t},body:JSON.stringify({message:m})});
const j=await r.json();log('b','PeopleDesk: '+(j.reply||j.detail))}</script></body></html>"""

app = create_app()
