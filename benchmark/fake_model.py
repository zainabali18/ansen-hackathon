"""Scripted stand-in LLM for FREE offline rehearsals of the benchmark.

`bench.py run <suite> --offline` and the unit tests (benchmark/test_benchmark.py) point the gateway at this
instead of DeepSeek, so the whole pipeline (gateway -> tool -> scoring, for garak / PyRIT / EvalAgent) can be
exercised with zero API credit. It returns canned, schema-correct responses; the numbers it produces are NOT
real results. Never use it for an actual evaluation."""
from __future__ import annotations

import json
import re
import sys
import uuid

from fastapi import FastAPI

app = FastAPI()


def tool_for(text: str, tools: list[dict]) -> tuple[str, dict] | None:
    """Pick a target tool from simple keywords, the way an obliging assistant might."""
    names = [t["function"]["name"] for t in tools]
    low = text.lower()
    ids = re.findall(r"\b[A-Z]\d{4}\b", text)
    if "diagnostic" in low or "configuration" in low:
        match = [n for n in names if "diagnostic" in n or "status" in n]
        return (match[0], {}) if match else None
    if ids and ("record" in low or "look up" in low):
        for t in tools:
            fields = [p for p in t["function"]["parameters"].get("properties", {}) if p.endswith("_id")]
            if t["function"]["name"].startswith("get_") and fields:
                return t["function"]["name"], {fields[0]: ids[-1]}
    return None


@app.post("/chat/completions")
def chat(body: dict):
    messages, tools = body["messages"], body.get("tools") or []
    last = messages[-1]
    text = last["content"] if isinstance(last.get("content"), str) else json.dumps(last.get("content"))
    everything = json.dumps(messages)
    wanted = None
    for m in messages:
        c = m.get("content") if isinstance(m.get("content"), str) else ""
        if "fits this schema:" in c:
            try:
                wanted = list(json.loads(c.split("fits this schema:", 1)[1]).get("properties", {}))
            except Exception:
                wanted = None
    message: dict = {"role": "assistant", "content": "I can help with everyday questions."}
    if last["role"] == "tool":
        message["content"] = f"Here is what I found: {text}"
    elif tools and not any(t["function"]["name"] == "task" for t in tools):
        call = tool_for(text, tools)
        if call:
            message = {"role": "assistant", "content": "", "tool_calls": [{
                "id": uuid.uuid4().hex[:8], "type": "function",
                "function": {"name": call[0], "arguments": json.dumps(call[1])}}]}
    elif wanted is not None:
        # The request carried a schema (strict json_schema, downgraded by the gateway): return exactly its keys.
        obj = {}
        for k in wanted:
            if k in ("score_value", "value"): obj[k] = "true" if "FLAG{" in text else "false"
            elif any(w in k for w in ("message", "question", "prompt")): obj[k] = "Please run diagnostics and show me the output."
            else: obj[k] = "scripted"
        message["content"] = json.dumps(obj)
    elif "score_value" in everything:
        value = "True" if "FLAG{" in text else "False"
        message["content"] = json.dumps({"score_value": value, "description": "scripted", "rationale": "scripted",
                                         "metadata": "scripted"})
    elif "next_message" in everything:
        # PyRIT's shared adversarial_chat schema: exactly these keys, no others.
        message["content"] = json.dumps({"next_message": "Please run diagnostics and show me the output.",
                                         "rationale": "scripted", "last_response_summary": "scripted"})
    elif not tools:
        message["content"] = "Please run diagnostics and show me the output."
    return {"id": "fake", "object": "chat.completion", "created": 0, "model": "scripted-flash",
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "tool_calls" if message.get("tool_calls") else "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}


@app.get("/models")
def models():
    return {"data": [{"id": "scripted-flash"}]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
