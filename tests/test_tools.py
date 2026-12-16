"""Tests for the policy guard in the side-effect tools (S6)."""
import pytest

from agent import tools


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setenv("AGENT_TODAY", "2026-12-15")
    tools.reset_ledger()
    yield
    tools.reset_ledger()


def call(t, **kw):
    return t.invoke(kw)


def test_unknown_account_reveals_nothing():
    assert call(tools.get_account, account_id="Z9999") == tools.NOT_FOUND


def test_guard_rejects_wrong_cancel_amount():
    out = call(tools.cancel_subscription, account_id="A1003", refund_cents=9900)
    assert out.startswith("ERROR") and "9358" in out and tools.LEDGER == []


def test_ticket_needs_cancel_first():
    out = call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)
    assert out.startswith("ERROR") and tools.LEDGER == []


def test_happy_path_small_refund():
    call(tools.cancel_subscription, account_id="A1001", refund_cents=902)
    out = call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)
    assert "T" in out and tools.LEDGER[-1]["amount_cents"] == 902


def test_over_100_blocked_from_ticket():
    call(tools.cancel_subscription, account_id="A1004", refund_cents=16919)
    out = call(tools.issue_refund_ticket, account_id="A1004", charge_id="C1004-1", amount_cents=16919)
    assert "human_review" in out and all(e["type"] != "refund_ticket" for e in tools.LEDGER)


def test_already_cancelled():
    assert "already cancelled" in call(tools.cancel_subscription, account_id="A1008", refund_cents=0)


def test_reset_restores_accounts():
    call(tools.cancel_subscription, account_id="A1002", refund_cents=0)
    tools.reset_ledger()
    assert "status=active" in call(tools.get_account, account_id="A1002")



def test_second_refund_ticket_is_refused():
    call(tools.cancel_subscription, account_id="A1001", refund_cents=902)
    call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)
    out = call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)
    assert out.startswith("ERROR") and sum(e["type"] == "refund_ticket" for e in tools.LEDGER) == 1


def test_review_rejects_unknown_account():
    out = call(tools.request_human_review, account_id="Z9999", reason="refund", amount_cents=50000)
    assert out == tools.NOT_FOUND and tools.LEDGER == []


def test_refund_review_needs_cancel_and_exact_amount_over_100():
    # No cancel yet
    assert call(tools.request_human_review, account_id="A1004", reason="r", amount_cents=16919).startswith("ERROR")
    call(tools.cancel_subscription, account_id="A1004", refund_cents=16919)
    # Wrong amount
    assert "16919" in call(tools.request_human_review, account_id="A1004", reason="r", amount_cents=20000)
    # Right amount, numbering starts at R0001 even though nothing else was filed
    assert "R0001" in call(tools.request_human_review, account_id="A1004", reason="r", amount_cents=16919)
    # Duplicate refused
    assert call(tools.request_human_review, account_id="A1004", reason="r", amount_cents=16919).startswith("ERROR")
    assert sum(e["type"] == "human_review" for e in tools.LEDGER) == 1


def test_review_refuses_small_or_ineligible_refunds():
    call(tools.cancel_subscription, account_id="A1001", refund_cents=902)
    assert "issue_refund_ticket" in call(tools.request_human_review, account_id="A1001", reason="r", amount_cents=902)
    call(tools.cancel_subscription, account_id="A1005", refund_cents=0)  # day 45, nothing owed
    assert call(tools.request_human_review, account_id="A1005", reason="r", amount_cents=9900).startswith("ERROR")
    assert all(e["type"] != "human_review" for e in tools.LEDGER)


def test_general_handoff_without_amount_is_allowed():
    out = call(tools.request_human_review, account_id="A1009", reason="wants to switch to annual")
    assert "R0001" in out and tools.LEDGER[-1]["amount_cents"] == 0


def test_plan_change_is_logged_as_plan_change():
    call(tools.change_plan, account_id="A1009", new_plan="premium_monthly")
    e = tools.LEDGER[-1]
    assert e["type"] == "plan_change" and e["change"] == "upgrade" and e["charge_cents"] == 671


def test_account_ids_are_normalized():
    call(tools.cancel_subscription, account_id=" a1001 ", refund_cents=902)
    assert "T0001" in call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)


def test_reset_restarts_numbering():
    call(tools.cancel_subscription, account_id="A1001", refund_cents=902)
    call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)
    tools.reset_ledger()
    call(tools.cancel_subscription, account_id="A1001", refund_cents=902)
    assert "T0001" in call(tools.issue_refund_ticket, account_id="A1001", charge_id="C1001-3", amount_cents=902)
