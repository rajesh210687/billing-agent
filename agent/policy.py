"""Billing policy as pure functions. No LLM, no I/O, no global clock.

Every function takes `today` explicitly so tests and evals are reproducible.
"""
import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from agent.data import PLANS

MONTHLY_REFUND_WINDOW_DAYS = 7
ANNUAL_REFUND_WINDOW_DAYS = 30
HUMAN_REVIEW_THRESHOLD_CENTS = 10_000  # refunds strictly over $100 need a human


def add_months(d: date, months: int) -> date:
    """Same day N months later, clamped to month end (Jan 31 + 1 month = Feb 28/29)."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def period_end(charge_date: date, cycle: str) -> date:
    """The date the next charge would happen (exclusive end of the paid period)."""
    return add_months(charge_date, 1 if cycle == "monthly" else 12)


def days_in_period(charge_date: date, cycle: str) -> int:
    return (period_end(charge_date, cycle) - charge_date).days


def latest_charge(account: dict) -> dict:
    return max(account["charges"], key=lambda c: c["date"])


def find_charge(account: dict, charge_id: str) -> dict | None:
    return next((c for c in account["charges"] if c["charge_id"] == charge_id), None)


def prorate_cents(price_cents: int, unused_days: int, total_days: int) -> int:
    """price x unused / total, rounded half-up to the cent."""
    exact = Decimal(price_cents) * unused_days / total_days
    return int(exact.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def check_refund_eligibility(account: dict, charge_id: str, today: date) -> dict:
    """Rules 2-4: window depends on cycle; only the latest charge is refundable."""
    if account["status"] == "cancelled":
        return {"eligible": False, "reason": "Account is already cancelled.", "unused_days": 0}
    charge = find_charge(account, charge_id)
    if charge is None:
        return {"eligible": False, "reason": f"Charge {charge_id} not found on this account.", "unused_days": 0}
    if charge["charge_id"] != latest_charge(account)["charge_id"]:
        return {"eligible": False, "reason": "Only the latest charge can be refunded.", "unused_days": 0}

    cycle = PLANS[charge["plan"]]["cycle"]
    used = (today - charge["date"]).days
    total = days_in_period(charge["date"], cycle)
    window = MONTHLY_REFUND_WINDOW_DAYS if cycle == "monthly" else ANNUAL_REFUND_WINDOW_DAYS
    if used < 0:
        return {"eligible": False, "reason": "Charge date is in the future.", "unused_days": 0}
    if used > window:
        return {"eligible": False,
                "reason": f"{cycle.capitalize()} refunds are only within {window} days of the charge; "
                          f"this charge was {used} days ago. Access continues until {period_end(charge['date'], cycle)}.",
                "unused_days": 0}
    return {"eligible": True, "reason": f"Within the {window}-day window ({used} days used).",
            "unused_days": total - used, "days_in_period": total}


def calculate_refund_cents(account: dict, charge_id: str, today: date) -> int:
    """Rule 4. Returns 0 when not eligible, so the caller can't skip eligibility."""
    elig = check_refund_eligibility(account, charge_id, today)
    if not elig["eligible"]:
        return 0
    charge = find_charge(account, charge_id)
    return prorate_cents(charge["amount_cents"], elig["unused_days"], elig["days_in_period"])


def needs_human_review(amount_cents: int) -> bool:
    """Rule 5: over $100 (strictly) goes to a human."""
    return amount_cents > HUMAN_REVIEW_THRESHOLD_CENTS


def plan_change(account: dict, new_plan: str, today: date) -> dict:
    """Rule 6. Upgrade = now + prorated difference. Downgrade = at renewal, no refund."""
    if new_plan not in PLANS:
        return {"ok": False, "reason": f"Unknown plan '{new_plan}'. Valid: {', '.join(PLANS)}."}
    if account["status"] == "cancelled":
        return {"ok": False, "reason": "Account is cancelled."}
    old = PLANS[account["plan"]]
    new = PLANS[new_plan]
    if new_plan == account["plan"]:
        return {"ok": False, "reason": "Already on that plan."}
    if old["cycle"] != new["cycle"]:
        return {"ok": False, "reason": "Switching between monthly and annual is not supported in chat; "
                                       "a person will help."}

    charge = latest_charge(account)
    end = period_end(charge["date"], old["cycle"])
    used = (today - charge["date"]).days
    if used < 0:
        return {"ok": False, "reason": "Latest charge date is in the future."}
    if today >= end:
        return {"ok": False, "reason": "No paid period is active (the latest charge has expired); "
                                       "a person will help."}
    if new["price_cents"] > old["price_cents"]:
        total = days_in_period(charge["date"], old["cycle"])
        unused = total - used
        diff = prorate_cents(new["price_cents"] - old["price_cents"], unused, total)
        return {"ok": True, "type": "upgrade", "effective_date": today, "charge_cents": diff}
    return {"ok": True, "type": "downgrade", "effective_date": end, "charge_cents": 0}

