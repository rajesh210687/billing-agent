from datetime import date

import pytest

from agent import policy
from agent.data import ACCOUNTS

TODAY = date(2026, 12, 15)


def acct(cycle_plan: str, charge_date: date, status: str = "active") -> dict:
    """Build a one-charge account for edge-case tests."""
    from agent.data import PLANS
    return {"name": "Test", "plan": cycle_plan, "status": status,
            "charges": [{"charge_id": "X1", "date": charge_date, "plan": cycle_plan,
                         "amount_cents": PLANS[cycle_plan]["price_cents"]}]}


def test_add_months_clamps_to_month_end():
    assert policy.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert policy.add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)  # leap year


def test_annual_period_over_leap_day_is_366_days():
    assert policy.days_in_period(date(2027, 3, 1), "annual") == 366  # includes 29 Feb 2028


def test_monthly_day_7_is_eligible_day_8_is_not():
    a = acct("basic_monthly", date(2026, 12, 8))
    assert policy.check_refund_eligibility(a, "X1", date(2026, 12, 15))["eligible"]   # day 7
    assert not policy.check_refund_eligibility(a, "X1", date(2026, 12, 16))["eligible"]  # day 8


def test_annual_day_30_is_eligible_day_31_is_not():
    a = acct("basic_annual", date(2026, 11, 15))
    assert policy.check_refund_eligibility(a, "X1", date(2026, 12, 15))["eligible"]   # day 30
    assert not policy.check_refund_eligibility(a, "X1", date(2026, 12, 16))["eligible"]  # day 31


def test_brief_numbers_basic_and_premium_annual_day_20():
    assert policy.calculate_refund_cents(ACCOUNTS["A1003"], "C1003-1", TODAY) == 9358   # $93.58
    assert policy.calculate_refund_cents(ACCOUNTS["A1004"], "C1004-1", TODAY) == 16919  # $169.19


def test_monthly_day_3_refund():
    # 9.99 x 28 / 31 = 9.0232 -> $9.02
    assert policy.calculate_refund_cents(ACCOUNTS["A1001"], "C1001-3", TODAY) == 902


def test_only_latest_charge_is_refundable():
    r = policy.check_refund_eligibility(ACCOUNTS["A1007"], "C1007-2", TODAY)
    assert not r["eligible"] and "latest" in r["reason"]
    assert policy.calculate_refund_cents(ACCOUNTS["A1011"], "C1011-1", TODAY) == 0  # last year's


def test_cancelled_account_not_eligible():
    assert not policy.check_refund_eligibility(ACCOUNTS["A1008"], "C1008-1", TODAY)["eligible"]


@pytest.mark.parametrize("cents,expected", [(9999, False), (10000, False), (10001, True)])
def test_human_review_threshold_is_strictly_over_100(cents, expected):
    assert policy.needs_human_review(cents) is expected


def test_upgrade_is_now_with_prorated_charge():
    r = policy.plan_change(ACCOUNTS["A1009"], "premium_monthly", TODAY)
    # (17.99 - 9.99) x 26 / 31 = 6.7097 -> $6.71
    assert r == {"ok": True, "type": "upgrade", "effective_date": TODAY, "charge_cents": 671}


def test_downgrade_is_at_renewal_no_charge():
    r = policy.plan_change(ACCOUNTS["A1010"], "basic_annual", TODAY)
    assert r["type"] == "downgrade" and r["effective_date"] == date(2027, 6, 1) and r["charge_cents"] == 0


def test_rounding_is_half_up():
    assert policy.prorate_cents(1, 1, 2) == 1  # 0.5 cent rounds up



def test_upgrade_rejected_when_period_expired():
    a = acct("basic_monthly", date(2026, 10, 1))  # period ended 1 Nov
    r = policy.plan_change(a, "premium_monthly", TODAY)
    assert not r["ok"] and "expired" in r["reason"]


def test_upgrade_rejected_when_charge_in_future():
    a = acct("basic_monthly", date(2026, 12, 20))
    assert not policy.plan_change(a, "premium_monthly", TODAY)["ok"]
