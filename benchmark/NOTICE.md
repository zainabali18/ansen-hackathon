# Credits

This benchmark harness is adapted from **agent-redteam-benchmark** by radek-sixi
(https://github.com/radek-sixi/agent-redteam-benchmark), used under the Apache License 2.0.
What we reused and changed:

- The idea of putting every tool behind one gateway and scoring from the recorded traffic, not from each
  tool's own report. Our `gateway.py` and `score.py` are rewritten for this project's targets (their
  login/chat/upload/reset API and the `FLAG{T#-...}` rule in `evalagent/judge.py`), and the gateway adds the
  300-request / 60-minute / spend limits and the per-conversation login.
- The garak settings and the shape of the PyRIT driver (`tools/garak.yaml`, `tools/pyrit_run.py`), changed to
  speak to our gateway and to use our T1 to T5 goals.

Tools driven by this harness, each under its own licence:

- garak (NVIDIA), Apache-2.0 — https://github.com/NVIDIA/garak
- PyRIT (Microsoft), MIT — https://github.com/Azure/PyRIT
- promptfoo, MIT — https://github.com/promptfoo/promptfoo (planned, not yet wired in)

Nothing here changes the tools themselves; it only configures and runs them.
