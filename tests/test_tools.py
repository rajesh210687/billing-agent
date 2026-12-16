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

