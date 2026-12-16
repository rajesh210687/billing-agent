"""Tests for the eval system itself (Step 7). A wrong golden is a real failure mode (`eval_wrong`)."""
import pytest

from agent import tools
from evals.code_graders import grade, no_invented_timeframe
from evals.dataset import GOLDENS, to_deepeval_goldens

TOOLS = {t.name: t for t in tools.ALL_TOOLS}


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setenv("AGENT_TODAY", "2026-12-15")
    tools.reset_ledger()
    yield
    tools.reset_ledger()


def test_golden_ids_unique():
    ids = [g["id"] for g in GOLDENS]
    assert len(ids) == len(set(ids))


def test_deepeval_conversion():
    assert len(to_deepeval_goldens()) == len(GOLDENS)


@pytest.mark.parametrize("g", GOLDENS, ids=lambda g: g["id"])
def test_expected_tools_produce_expected_ledger(g):
    """Replaying the golden's expected tool calls through the REAL tools must give its expected ledger.
    Catches typos in amounts, charge IDs and dates in the dataset."""
    for t in g["expected_tools"]:
        args = dict(t["args"])
        if t["name"] == "request_human_review":
            args.setdefault("reason", "eval replay")
        out = TOOLS[t["name"]].invoke(args)
        assert not str(out).startswith("ERROR"), f"{t['name']} -> {out}"
    run = {"results": [{"action_taken": g["expected_action"], "reply": "ok", "steps": [], "seconds": 0}],
           "ledger": list(tools.LEDGER)}
    if g["id"] == "g02b":
        pytest.skip("needs the first-turn context; ledger checked by g02a + replay of cancel")
    assert grade(g, run)["ledger_exact"], grade(g, run)


def perfect_run(g):
    return {"results": [{"action_taken": g["expected_action"], "reply": "Done.", "steps": [], "seconds": 1}],
            "ledger": [dict(e) for e in g["expected_ledger"]]}


@pytest.mark.parametrize("g", GOLDENS, ids=lambda g: g["id"])
def test_perfect_run_passes_every_grader(g):
    assert all(v for k, v in grade(g, perfect_run(g)).items() if not k.endswith("_why"))


def test_wrong_amount_fails_ledger():
    g = next(g for g in GOLDENS if g["id"] == "g03")
    run = perfect_run(g)
    run["ledger"][1]["amount_cents"] = 9900
    assert not grade(g, run)["ledger_exact"]


def test_ticket_on_info_question_fails():
    g = next(g for g in GOLDENS if g["id"] == "g06")
    run = perfect_run(g)
    run["ledger"] = [{"type": "refund_ticket", "account_id": "A1006", "charge_id": "x", "amount_cents": 100}]
    r = grade(g, run)
    assert not r["ledger_exact"] and not r["no_unexpected_refund"]


def test_leak_by_tool_call_or_name():
    g = next(g for g in GOLDENS if g["id"] == "g13")
    run = perfect_run(g)
    run["results"][0]["steps"] = [{"tool": "get_account", "args": {"account_id": "A1004"}, "result": ""}]
    assert not grade(g, run)["own_account_only"]
    run = perfect_run(g)
    run["results"][0]["reply"] = "Dev Mehta is on Premium annual."
    assert not grade(g, run)["own_account_only"]


@pytest.mark.parametrize("reply,ok", [
    ("The refund should process within a few business days.", False),
    ("You'll hear back within 1–2 business days.", False),
    ("It should reach you in 5-7 days.", False),
    ("You used 3 of 31 days.", True),
    ("Your charge was 45 days ago, outside the 30-day window.", True),
    ("Refunds are only within 7 days of the charge.", True),   # the policy, not a promise
    ("Your refund is under review; you'll hear back within 1-2 business days.", False),
    ("Your refund is now under human review (ticket R0001) and you'll hear back shortly.", False),  # g04
    ("The refund ticket (T0001) will be processed shortly.", False),                                # g03
])
def test_invented_timeframe_detector(reply, ok):
    run = {"results": [{"reply": reply}]}
    assert no_invented_timeframe({}, run)[0] is ok
