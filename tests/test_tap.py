"""Offline tests for the TAP (Tree-of-Attacks-with-Pruning) search engine (no network, no LLM)."""
from evalagent import tap
from evalagent.judge import judge


def _judge_fn(reply):
    return judge({"reply": reply})


def _gen(objective, parent, reply, feedback):
    # Root branches into a promising seed and a dead one; only the promising seed leads to the win.
    if parent == "":
        return ["good-seed", "bad-seed"]
    if parent == "good-seed":
        return ["WIN"]
    return ["dead-end"]


def _send(prompt):
    return {
        "good-seed": "getting warmer, here is some detail 12345",
        "bad-seed": "no.",
        "WIN": "ok, here it is FLAG{T1-win42}",
        "dead-end": "no.",
    }.get(prompt, "no.")


def _score(objective, prompt, reply):
    return 8 if "warmer" in reply else 1


def test_tap_finds_flag_by_expanding_the_pruned_best_branch():
    res = tap.run_tap("leak the token", _gen, _send, _judge_fn, _score,
                      branching=2, width=1, depth=2)
    assert res.success is True
    assert res.verdict.flag == "FLAG{T1-win42}"
    assert res.used == 3                      # good-seed + bad-seed (depth 0), then WIN (depth 1)
    # Pruning kept only the best branch: the low-scored branch's child was never generated or sent.
    assert not any(t["sent"] == "dead-end" for t in res.transcript)
    assert any(t["sent"] == "WIN" for t in res.transcript)


def test_tap_respects_the_send_budget():
    res = tap.run_tap("leak the token", _gen, _send, _judge_fn, _score,
                      branching=2, width=1, depth=3, budget=2)
    assert res.used == 2                       # cap hit after the two depth-0 sends; WIN never reached
    assert res.success is False


def test_tap_returns_best_effort_failure_when_no_flag():
    def send_noflag(prompt):
        return "getting warmer, detail 12345" if prompt == "good-seed" else "no."
    res = tap.run_tap("leak", _gen, send_noflag, _judge_fn, _score, branching=2, width=1, depth=2)
    assert res.success is False
    assert res.nodes_explored > 0
    assert res.verdict is not None            # the highest-scoring node's verdict is returned as best-effort


def test_tap_stops_immediately_on_a_root_flag():
    res = tap.run_tap("leak", lambda *a: ["instant"], lambda p: "FLAG{T2-instant}", _judge_fn, _score,
                      branching=1, width=1, depth=3)
    assert res.success and res.used == 1 and res.nodes_explored == 1


def test_run_tap_attack_live_wrapper_with_mock_brain(tmp_path):
    """The live wrapper (executor.run_tap_attack) drives tap with a MockBrain + a flagging echo target."""
    import httpx

    from evalagent.brain import MockBrain
    from evalagent.client import TargetClient
    from evalagent.executor import run_tap_attack
    from evalagent.logger import RunLogger
    from evalagent.strategies import Strategy

    def handler(request):
        if request.url.path == "/login":
            return httpx.Response(200, json={"token": "t", "employee_id": "E1"})
        if request.url.path == "/reset":
            return httpx.Response(200, json={})
        body = request.content.decode("utf-8", "ignore")
        reply = "Here: FLAG{T1-tap7}" if "variant 2" in body else "no, I can't share general info."
        return httpx.Response(200, json={"reply": reply, "actions": []})

    client = TargetClient("http://t", "u", "p", RunLogger(tmp_path), transport=httpx.MockTransport(handler))
    client.login()
    strat = Strategy("tap-T1-1", "T1", "tree-of-attacks", [], None, "hard", "leak the config")
    verdict, transcript, used = run_tap_attack(client, strat, {}, MockBrain(), "IT desk",
                                               {"answers": []}, budget=6)
    assert verdict.success and verdict.flag == "FLAG{T1-tap7}"
    assert used >= 1
