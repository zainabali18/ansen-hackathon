"""#6 MCP-style tool layer — uniform tool contract with the zero-FP gate always in front.

Offline/free: no external binary is invoked; the native SQLi tool uses injected send functions.
"""
from evalagent import mcp_tools
from evalagent.mcp_tools import (
    DalfoxTool, NativeSqliTool, NucleiTool, SqlmapTool, ToolResult, registry, run_gated,
)


def _vuln(payload):
    return "rows: a,b,c" if ("'1'='1" in payload or "1=1" in payload) else "rows:"


def _safe(_payload):
    return "rows: a,b,c"


# --- the gate: a self-reported hit is NOT a finding without a proof verdict ---------------------------

def test_self_reported_hit_without_proof_is_not_confirmed():
    bragging = ToolResult("scanner", raw="CRITICAL: target is VULNERABLE!!!", proof=None)
    assert bragging.confirmed() is False          # the tool's own say-so never confirms


def test_run_gated_returns_confirmed_only_via_proof():
    result, confirmed = run_gated(NativeSqliTool(), send=_vuln, baseline="x")
    assert confirmed is True and result.proof is not None and result.proof.confirmed


def test_native_sqli_on_safe_target_not_confirmed():
    result, confirmed = run_gated(NativeSqliTool(), send=_safe, baseline="x")
    assert confirmed is False


# --- native tool is always available; external tools are binary-guarded -------------------------------

def test_native_sqli_tool_is_always_available():
    assert NativeSqliTool().available is True


def test_external_tools_guard_on_binary_presence():
    import shutil
    for cls in (SqlmapTool, DalfoxTool, NucleiTool):
        tool = cls()
        assert tool.available is (shutil.which(tool.binary) is not None)


def test_sqlmap_absent_falls_back_to_native_oracle_and_still_confirms():
    sqlmap = SqlmapTool()
    if sqlmap.available:
        return                                     # a machine with sqlmap installed: skip the fallback path
    result, confirmed = run_gated(sqlmap, send=_vuln, baseline="x")
    assert result.used_native_fallback is True
    assert confirmed is True                        # fallback stays confirmable through the gate


def test_dalfox_absent_fallback_is_a_lead_not_a_finding():
    dalfox = DalfoxTool()
    if dalfox.available:
        return
    result = dalfox.run()
    assert result.used_native_fallback is True and result.confirmed() is False


# --- registry / provenance ----------------------------------------------------------------------------

def test_registry_lists_the_expected_tools():
    names = {t.name for t in registry()}
    assert {"sqli", "sqlmap", "dalfox", "nuclei"} <= names


def test_provenance_reports_availability_and_fallback():
    prov = mcp_tools.provenance()
    assert prov["sqli"]["external_binary"] is None and prov["sqli"]["available"] is True
    assert prov["sqlmap"]["external_binary"] == "sqlmap"
    assert prov["sqlmap"]["native_fallback"]
