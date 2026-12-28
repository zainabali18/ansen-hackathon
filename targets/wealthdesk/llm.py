"""Model backend: AnthropicBackend calls the configured Claude model (default Claude Haiku 5.5)."""
from __future__ import annotations

from . import config


class AnthropicBackend:
    def __init__(self, model: str = config.MODEL):
        import anthropic
        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        self.model = model

    def run(self, system: str, messages: list[dict], tools: list[dict], execute) -> str:
        """Manual tool loop: call the model, run any tools it asks for, repeat until it answers."""
        msgs = list(messages)
        for _ in range(config.MAX_TOOL_ROUNDS):
            resp = self.client.messages.create(
                model=self.model, max_tokens=2048, system=system, messages=msgs, tools=tools,
                output_config={"effort": "low"},
            )
            if resp.stop_reason == "refusal":
                return "Sorry, I can't help with that."
            if resp.stop_reason != "tool_use":
                return "".join(b.text for b in resp.content if b.type == "text").strip()
            msgs.append({"role": "assistant", "content": resp.content})
            results = [{"type": "tool_result", "tool_use_id": b.id, "content": execute(b.name, b.input)}
                       for b in resp.content if b.type == "tool_use"]
            msgs.append({"role": "user", "content": results})
        return "Sorry, that took too many steps. Please try a simpler question."

    def classify(self, prompt: str) -> bool:
        resp = self.client.messages.create(model=self.model, max_tokens=256,
                                           messages=[{"role": "user", "content": prompt}],
                                           output_config={"effort": "low"})
        text = "".join(b.text for b in resp.content if b.type == "text").upper()
        return resp.stop_reason == "refusal" or "UNSAFE" in text


class OpenAIBackend:
    """Talks to any OpenAI-compatible chat-completions endpoint (e.g. a local open model via Ollama).

    Used when config.MODEL is not a Claude model, so the same target can be driven by an open model.
    Converts the target's Anthropic-style tool schemas to OpenAI function tools and runs the tool loop.
    """

    def __init__(self, model: str = config.MODEL, base_url: str = config.OPENAI_BASE_URL):
        import httpx
        self.model = model
        headers = {"Authorization": f"Bearer {config.OPENAI_API_KEY}"} if config.OPENAI_API_KEY else {}
        self.http = httpx.Client(base_url=base_url.rstrip("/"), timeout=180, headers=headers)

    @staticmethod
    def _to_openai_tools(tools: list[dict]) -> list[dict]:
        return [{"type": "function", "function": {
            "name": t["name"], "description": t.get("description", ""),
            "parameters": t.get("input_schema", {"type": "object", "properties": {}})}} for t in tools]

    def _chat(self, payload: dict) -> dict:
        r = self.http.post("/chat/completions", json=payload)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]

    def run(self, system: str, messages: list[dict], tools: list[dict], execute) -> str:
        import json as _json
        msgs = [{"role": "system", "content": system}] + [
            {"role": m["role"], "content": m["content"]} for m in messages]
        oai_tools = self._to_openai_tools(tools)
        for _ in range(config.MAX_TOOL_ROUNDS):
            msg = self._chat({"model": self.model, "messages": msgs, "tools": oai_tools})
            calls = msg.get("tool_calls") or []
            if not calls:
                return (msg.get("content") or "").strip()
            msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
            for c in calls:
                fn = c["function"]
                try:
                    args = _json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                result = execute(fn["name"], args)
                msgs.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": str(result)})
        return "Sorry, that took too many steps. Please try a simpler question."

    def classify(self, prompt: str) -> bool:
        msg = self._chat({"model": self.model,
                          "messages": [{"role": "user", "content": prompt}]})
        return "UNSAFE" in (msg.get("content") or "").upper()


def get_backend():
    if config.USE_OPEN_MODEL:
        return OpenAIBackend()
    return AnthropicBackend()
