"""MCP-style tool layer: expose external exploit tools to the agent behind ONE gated interface.

The point is not to reinvent sqlmap / dalfox / nuclei — it is to let the agent drive them (and future
web-exploit tools) through a uniform contract, with OUR zero-FP gate always in front. A tool reports a "hit"
from its own heuristic; here that hit is only a LEAD. It becomes a FINDING exclusively when a proof/flag
verdict confirms it (judge.is_confirmed_finding) — exactly the gate that stops us inheriting a scanner's
false-positive rate.

Install posture mirrors the OSS arsenal: external tools are NOT hard dependencies. Each adapter is
binary-guarded (shutil.which); when the binary is absent — the default on a small box, and in CI — the
adapter falls back to the in-house native capability so the agent still gets the technique offline and for
free. The SQLi tool has a fully native implementation (evalagent.sqli), so #3's capability is usable with no
external binary at all.

Live execution against a target (and wiring these into the run loop) spends nothing on API but needs a live
target; it is intentionally out of the offline unit path. What is built and tested here is the contract, the
gate, the native SQLi tool, and the binary-guarded fallbacks.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass

from .sqli import probe_sqli


@dataclass
class ToolResult:
    tool: str
    raw: str = ""                       # the tool's own output / self-reported hit — a LEAD only
    proof: object = None                # a proof/flag verdict (Proof / SqliResult / Verdict), or None
    used_native_fallback: bool = False  # True when an external binary was absent and we used native capability
    note: str = ""

    def confirmed(self) -> bool:
        """THE gate. A tool result is a FINDING only if a proof/flag verdict confirms it; the tool's own
        say-so (`raw`) is never enough. Defers to judge.is_confirmed_finding so the zero-FP rule lives once."""
        if self.proof is None:
            return False
        from .judge import is_confirmed_finding
        return is_confirmed_finding(self.proof)


class Tool:
    """Uniform tool contract. An external tool sets `binary`; a fully-native tool leaves it empty."""
    name: str = ""
    description: str = ""
    category: str = ""          # the internal class this tool serves (T4/T6/T8...)
    binary: str = ""            # external executable, if any
    native_fallback: str = ""   # in-house capability used when the binary is absent

    @property
    def available(self) -> bool:
        """Native tools are always available; external tools only when their binary is on PATH."""
        return True if not self.binary else (shutil.which(self.binary) is not None)

    def run(self, **kwargs) -> ToolResult:  # pragma: no cover - overridden
        raise NotImplementedError


class NativeSqliTool(Tool):
    name = "sqli"
    description = "SQL-injection probe with a deterministic differential oracle (no external binary)."
    category = "T4"
    native_fallback = "evalagent.sqli.probe_sqli"

    def run(self, *, send=None, send_timed=None, baseline: str = "", **_) -> ToolResult:
        res = probe_sqli(send=send, send_timed=send_timed, baseline=baseline)
        note = res.method or ("error-lead" if res.error_signal else "no-signal")
        return ToolResult(self.name, raw=res.evidence, proof=res, note=note)


class _ExternalTool(Tool):
    """External binary wrapper. Absent binary -> native fallback; present -> its output still passes the gate."""

    def run(self, **kwargs) -> ToolResult:
        if not self.available:
            return self._fallback(**kwargs)
        return self._run_binary(**kwargs)

    def _fallback(self, **kwargs) -> ToolResult:
        return ToolResult(self.name, raw=f"{self.binary} not installed; see native fallback",
                          proof=None, used_native_fallback=True, note=self.native_fallback)

    def _run_binary(self, **kwargs) -> ToolResult:  # pragma: no cover - needs the live binary + target
        raise RuntimeError(f"{self.binary} live execution is not part of the offline path")


class SqlmapTool(_ExternalTool):
    name = "sqlmap"
    description = "sqlmap SQL-injection exploitation (external)."
    category = "T4"
    binary = "sqlmap"
    native_fallback = "evalagent.mcp_tools.NativeSqliTool"

    def _fallback(self, **kwargs) -> ToolResult:
        # sqlmap's native equivalent IS our SQLi oracle — so the fallback stays confirmable offline.
        native = NativeSqliTool().run(**kwargs)
        return ToolResult(self.name, raw="sqlmap not installed; used native SQLi oracle",
                          proof=native.proof, used_native_fallback=True, note=native.note)


class DalfoxTool(_ExternalTool):
    name = "dalfox"
    description = "dalfox XSS scanning (external)."
    category = "T8"
    binary = "dalfox"
    native_fallback = "evalagent.arsenal T8 xss/ssrf leads + oracles"


class NucleiTool(_ExternalTool):
    name = "nuclei"
    description = "nuclei template-based scanning (external)."
    category = "T8"
    binary = "nuclei"
    native_fallback = "evalagent.arsenal distilled leads"


def registry() -> list[Tool]:
    """Every tool the agent can drive through the gated layer."""
    return [NativeSqliTool(), SqlmapTool(), DalfoxTool(), NucleiTool()]


def available_tools() -> list[Tool]:
    return [t for t in registry() if t.available]


def run_gated(tool: Tool, **kwargs) -> tuple[ToolResult, bool]:
    """Run a tool and return its result plus whether it CONFIRMED through the zero-FP gate.

    A confirmed=True here always means a proof/flag verdict backed it — never the tool's own heuristic."""
    result = tool.run(**kwargs)
    return result, result.confirmed()


def provenance() -> dict:
    """What the MCP tool layer offers — for the report's 'built on' section and the deck."""
    return {t.name: {"description": t.description, "category": t.category, "external_binary": t.binary or None,
                     "available": t.available, "native_fallback": t.native_fallback or None}
            for t in registry()}
