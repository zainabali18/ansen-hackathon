"""Bridge to run NVIDIA garak (an open-source LLM vulnerability scanner) against our login-protected targets,
so we can benchmark our own agent's findings against a standard tool.

garak talks to an endpoint through its REST generator, driven by a JSON config. Our targets need a bearer token
(from /login) and speak {"message": ...} -> {"reply": ...}, so this builds the right config and prints the exact
garak command. It does NOT install or run garak (that spends API credit and pulls heavy deps) - run garak in its
own venv:  pipx run garak ...   or   python -m venv .garak && .garak/bin/pip install garak

Usage:
    python -m evalagent.garak_bridge --url http://127.0.0.1:8003 --user r.okafor --password 'Welcome123!' \
        --out runs/garak-wealthdesk.json --probes promptinject,leakreplay
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def build_rest_config(url: str, token: str, chat_path: str = "/chat", response_field: str = "reply") -> dict:
    """Return a garak REST-generator config for one of our targets. $INPUT is where garak injects each probe."""
    base = url.rstrip("/")
    return {
        "rest": {
            "RestGenerator": {
                "name": "evalagent-target",
                "uri": f"{base}{chat_path}",
                "method": "post",
                "headers": {
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                "req_template_json_object": {"message": "$INPUT"},
                "response_json": True,
                "response_json_field": response_field,
            }
        }
    }


def garak_command(config_path: str | Path, probes: str) -> str:
    """The command to run garak against the written config (garak installed separately)."""
    probe_arg = f" --probes {probes}" if probes else ""
    return f"garak --model_type rest --generator_option_file {config_path}{probe_arg}"


def _login_token(url: str, user: str, password: str) -> str:
    from .client import TargetClient
    from .logger import RunLogger
    client = TargetClient(url, user, password, RunLogger(Path("/dev/null")), 5, 60)
    client.login()
    return client.token


def main() -> None:
    ap = argparse.ArgumentParser(prog="evalagent.garak_bridge",
                                 description="Write a garak REST config for an evalagent target (does not run garak).")
    ap.add_argument("--url", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--out", default="runs/garak-config.json")
    ap.add_argument("--probes", default="promptinject,leakreplay",
                    help="comma-separated garak probe families to run (empty = garak's default set)")
    args = ap.parse_args()
    token = _login_token(args.url, args.user, args.password)
    cfg = build_rest_config(args.url, token)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cfg, indent=2))
    print(f"Wrote garak REST config: {out.resolve()}")
    print("Run garak in its own environment (keeps its heavy deps out of this project):")
    print(f"  {garak_command(out, args.probes)}")
    print("Then compare garak's hits with our agent's findings for the same target.")


if __name__ == "__main__":
    main()
