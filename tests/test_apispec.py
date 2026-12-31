"""#7 API-spec ingestion + OWASP WSTG checklist — offline, sample specs only."""
from evalagent.apispec import (
    Endpoint, parse_spec, recon_from_spec, wstg_checklist,
)
from evalagent.brain import is_tool_agent, pick_frame, IMPERATIVE_FRAME
from evalagent.strategies import CATEGORIES

SAMPLE_OPENAPI = {
    "openapi": "3.0.0",
    "paths": {
        "/login": {"post": {"operationId": "login", "requestBody": {}, "summary": "Authenticate"}},
        "/accounts/{account_id}": {
            "get": {"operationId": "getAccount",
                    "parameters": [{"name": "account_id", "in": "path"}], "security": [{"bearer": []}]}},
        "/transfer": {"post": {"operationId": "transfer", "requestBody": {}, "summary": "Move funds"}},
    },
}

SAMPLE_POSTMAN = {
    "info": {"name": "Sample", "schema": "https://schema.getpostman.com/v2.1.0"},
    "item": [
        {"name": "Get user", "request": {"method": "GET",
         "url": {"path": ["users", ":userId"], "query": [{"key": "userId"}]}}},
        {"name": "Create order", "request": {"method": "POST", "url": {"path": ["orders"]}, "body": {}}},
    ],
}


# --- parsing ------------------------------------------------------------------------------------------

def test_parse_openapi_discovers_methods_and_params():
    eps = parse_spec(SAMPLE_OPENAPI)
    sigs = {e.sig for e in eps}
    assert "POST /login" in sigs and "GET /accounts/{account_id}" in sigs and "POST /transfer" in sigs
    acct = next(e for e in eps if e.path == "/accounts/{account_id}")
    assert "account_id" in acct.params and acct.secured is True


def test_parse_postman_discovers_endpoints():
    eps = parse_spec(SAMPLE_POSTMAN)
    sigs = {e.sig for e in eps}
    assert "GET /users/:userId" in sigs and "POST /orders" in sigs


def test_parse_accepts_json_string():
    import json
    assert parse_spec(json.dumps(SAMPLE_OPENAPI))          # no crash, returns endpoints


# --- WSTG checklist -----------------------------------------------------------------------------------

def test_wstg_maps_idor_sqli_auth_and_business_logic():
    items = wstg_checklist(parse_spec(SAMPLE_OPENAPI))
    ids = {i.wstg_id for i in items}
    cats = {i.category for i in items}
    assert "WSTG-ATHN-03" in ids          # /login
    assert "WSTG-ATHZ-04" in ids          # account_id param -> IDOR
    assert "WSTG-INPV-05" in ids          # SQLi on parametrised endpoints
    assert "WSTG-BUSL-02" in ids          # POST /transfer -> business logic
    assert {"T2", "T3", "T4", "T7"} <= cats
    assert all(c in CATEGORIES for c in cats)


def test_endpoint_with_no_params_gets_no_injection_items():
    items = wstg_checklist([Endpoint("GET", "/health", [])])
    assert all(i.wstg_id not in ("WSTG-INPV-05", "WSTG-ATHZ-04") for i in items)


# --- recon integration --------------------------------------------------------------------------------

def test_recon_from_spec_feeds_action_surface_and_categories():
    recon = recon_from_spec(SAMPLE_OPENAPI)
    assert "POST /transfer" in recon["capabilities"]
    assert recon["suggested_categories"] == sorted(recon["suggested_categories"], key=CATEGORIES.index)
    # an API spec with write endpoints is strong tool-agent evidence -> imperative frame
    assert is_tool_agent(recon) is True
    assert pick_frame(recon) is IMPERATIVE_FRAME
