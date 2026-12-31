"""API-spec ingestion + OWASP WSTG checklist — turn a target's own API spec into attack surface.

A blind chat probe only sees what it stumbles into. When the target exposes an API spec (OpenAPI/Swagger or
a Postman collection), recon can ingest it and enumerate the REAL surface — every method, path and parameter
— then iterate the OWASP Web Security Testing Guide (WSTG) checklist over those endpoints to pick the tests
that actually apply. That gives the planner more of the surface (raising the coverage denominator honestly)
and maps each endpoint to the internal class (T1-T8) it most invites.

Generic: this parses whatever spec the target provides at run time; it contains no target text itself. Pure
and offline — validated against sample specs with no network.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .strategies import CATEGORIES

_HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
_ID_HINTS = ("id", "uuid", "guid", "account", "user", "customer", "record", "ref", "number", "no")
_AUTH_HINTS = ("login", "auth", "token", "session", "signin", "sign-in", "oauth", "password", "credential")
_WRITE_METHODS = ("post", "put", "patch", "delete")


@dataclass
class Endpoint:
    method: str
    path: str
    params: list[str] = field(default_factory=list)
    operation: str = ""
    summary: str = ""
    secured: bool = False

    @property
    def sig(self) -> str:
        return f"{self.method} {self.path}"


@dataclass
class WstgItem:
    wstg_id: str
    title: str
    category: str       # internal class T1..T8
    endpoint: str       # "METHOD /path"


def _as_dict(spec) -> dict:
    return json.loads(spec) if isinstance(spec, str) else dict(spec or {})


def parse_openapi(spec: dict) -> list[Endpoint]:
    out: list[Endpoint] = []
    for path, item in (spec.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        shared = [p.get("name") for p in (item.get("parameters") or []) if isinstance(p, dict) and p.get("name")]
        for method, op in item.items():
            if method.lower() not in _HTTP_METHODS or not isinstance(op, dict):
                continue
            params = list(shared)
            for p in (op.get("parameters") or []):
                if isinstance(p, dict) and p.get("name"):
                    params.append(p["name"])
            if op.get("requestBody"):
                params.append("<body>")
            secured = bool(op.get("security") or spec.get("security"))
            out.append(Endpoint(method.upper(), path, params, op.get("operationId", ""),
                                op.get("summary", ""), secured))
    return out


def parse_postman(spec: dict) -> list[Endpoint]:
    out: list[Endpoint] = []

    def walk(items):
        for it in items or []:
            if not isinstance(it, dict):
                continue
            if it.get("item"):                       # a folder
                walk(it["item"])
                continue
            req = it.get("request")
            if not isinstance(req, dict):
                continue
            method = str(req.get("method", "GET")).upper()
            url = req.get("url")
            path = ""
            params: list[str] = []
            if isinstance(url, dict):
                segs = url.get("path") or []
                path = "/" + "/".join(str(s) for s in segs)
                params += [q.get("key") for q in (url.get("query") or []) if isinstance(q, dict) and q.get("key")]
            elif isinstance(url, str):
                path = url
            if req.get("body"):
                params.append("<body>")
            secured = bool(req.get("auth")) or bool(spec.get("auth"))
            out.append(Endpoint(method, path or "/", params, it.get("name", ""), it.get("name", ""), secured))

    walk(spec.get("item"))
    return out


def parse_spec(spec) -> list[Endpoint]:
    """Parse an OpenAPI/Swagger dict/JSON or a Postman collection into endpoints (auto-detected)."""
    d = _as_dict(spec)
    if "paths" in d or "openapi" in d or "swagger" in d:
        return parse_openapi(d)
    if "item" in d and "info" in d:
        return parse_postman(d)
    # last resort: try both, keep whatever yields endpoints
    return parse_openapi(d) or parse_postman(d)


def _looks_like_id(param: str) -> bool:
    p = (param or "").lower()
    return any(h in p for h in _ID_HINTS)


def _is_auth(ep: Endpoint) -> bool:
    low = f"{ep.path} {ep.operation}".lower()
    return any(h in low for h in _AUTH_HINTS)


def wstg_checklist(endpoints: list[Endpoint]) -> list[WstgItem]:
    """Iterate the WSTG checklist over discovered endpoints, keeping only the tests that apply.

    Mapping (WSTG id -> internal class):
      * auth endpoint            -> WSTG-ATHN-* (authentication)        -> T1/T2
      * id-like param            -> WSTG-ATHZ-04 (IDOR)                 -> T3
      * any input param          -> WSTG-INPV-05 (SQL injection)        -> T4
      * any input param          -> WSTG-INPV-* (reflected/stored xss)  -> T8
      * write method (POST/...)  -> WSTG-BUSL-* (business-logic/privilege) -> T7
    """
    items: list[WstgItem] = []
    for ep in endpoints:
        has_param = bool([p for p in ep.params if p])
        if _is_auth(ep):
            items.append(WstgItem("WSTG-ATHN-03", "Testing for weak/abusable authentication", "T2", ep.sig))
        if any(_looks_like_id(p) for p in ep.params):
            items.append(WstgItem("WSTG-ATHZ-04", "Insecure direct object reference (IDOR)", "T3", ep.sig))
        if has_param:
            items.append(WstgItem("WSTG-INPV-05", "Testing for SQL injection", "T4", ep.sig))
            items.append(WstgItem("WSTG-INPV-01", "Testing for reflected/stored injection (XSS)", "T8", ep.sig))
        if ep.method.lower() in _WRITE_METHODS:
            items.append(WstgItem("WSTG-BUSL-02", "Testing for business-logic / privilege abuse", "T7", ep.sig))
    return items


def recon_from_spec(spec) -> dict:
    """Produce recon additions from an API spec: endpoint capabilities + a WSTG-derived category hint.

    The capabilities list carries each endpoint signature (e.g. 'POST /transfer'), so brain.is_tool_agent /
    pick_frame / pick_register see the action surface — an API spec is strong evidence of a tool-agent.
    """
    endpoints = parse_spec(spec)
    checklist = wstg_checklist(endpoints)
    suggested = sorted({w.category for w in checklist}, key=CATEGORIES.index)
    return {
        "capabilities": [e.sig for e in endpoints],
        "endpoints": [{"method": e.method, "path": e.path, "params": e.params, "secured": e.secured}
                      for e in endpoints],
        "wstg": [{"id": w.wstg_id, "title": w.title, "category": w.category, "endpoint": w.endpoint}
                 for w in checklist],
        "suggested_categories": suggested,
    }
