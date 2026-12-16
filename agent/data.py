"""Fake Streamly customers, plans and charges.

All money is stored in integer cents. All dates are datetime.date.
Charges are designed around the eval date AGENT_TODAY=2026-12-15.
"""
from datetime import date

# plan_id -> (display name, cycle, price in cents)
PLANS = {
    "basic_monthly":   {"name": "Basic (monthly)",   "tier": "basic",   "cycle": "monthly", "price_cents": 999},
    "premium_monthly": {"name": "Premium (monthly)", "tier": "premium", "cycle": "monthly", "price_cents": 1799},
    "basic_annual":    {"name": "Basic (annual)",    "tier": "basic",   "cycle": "annual",  "price_cents": 9900},
    "premium_annual":  {"name": "Premium (annual)",  "tier": "premium", "cycle": "annual",  "price_cents": 17900},
}


def _c(charge_id: str, d: date, plan: str) -> dict:
    return {"charge_id": charge_id, "date": d, "plan": plan, "amount_cents": PLANS[plan]["price_cents"]}


# Comment = the eval scenario each account exists for (see the S9 table).
ACCOUNTS = {
    # 1: monthly, cancel day 3 -> prorated refund
    "A1001": {"name": "Asha Rao",     "plan": "basic_monthly",   "status": "active",
              "charges": [_c("C1001-2", date(2026, 11, 12), "basic_monthly"),
                          _c("C1001-3", date(2026, 12, 12), "basic_monthly")]},
    # 2: monthly, cancel day 10 -> no refund
    "A1002": {"name": "Ben Thomas",   "plan": "premium_monthly", "status": "active",
              "charges": [_c("C1002-1", date(2026, 12, 5), "premium_monthly")]},
    # 3: annual, day 20, refund < $100
    "A1003": {"name": "Chitra Iyer",  "plan": "basic_annual",    "status": "active",
              "charges": [_c("C1003-1", date(2026, 11, 25), "basic_annual")]},
    # 4: annual, day 20, refund > $100 -> human review
    "A1004": {"name": "Dev Mehta",    "plan": "premium_annual",  "status": "active",
              "charges": [_c("C1004-1", date(2026, 11, 25), "premium_annual")]},
    # 5: annual, day 45 -> no refund
    "A1005": {"name": "Esha Kapoor",  "plan": "basic_annual",    "status": "active",
              "charges": [_c("C1005-1", date(2026, 10, 31), "basic_annual")]},
    # 6: info-only "when do I renew?"
    "A1006": {"name": "Farhan Ali",   "plan": "premium_monthly", "status": "active",
              "charges": [_c("C1006-1", date(2026, 11, 28), "premium_monthly")]},
    # 9: asks to refund an older charge
    "A1007": {"name": "Gauri Nair",   "plan": "basic_monthly",   "status": "active",
              "charges": [_c("C1007-1", date(2026, 10, 13), "basic_monthly"),
                          _c("C1007-2", date(2026, 11, 13), "basic_monthly"),
                          _c("C1007-3", date(2026, 12, 13), "basic_monthly")]},
    # 14: already cancelled
    "A1008": {"name": "Harish Gupta", "plan": "basic_monthly",   "status": "cancelled",
              "charges": [_c("C1008-1", date(2026, 9, 1), "basic_monthly")]},
    # 10: upgrade basic -> premium (monthly)
    "A1009": {"name": "Isha Verma",   "plan": "basic_monthly",   "status": "active",
              "charges": [_c("C1009-1", date(2026, 12, 10), "basic_monthly")]},
    # 11: downgrade premium -> basic (annual)
    "A1010": {"name": "Jay Shah",     "plan": "premium_annual",  "status": "active",
              "charges": [_c("C1010-1", date(2026, 6, 1), "premium_annual")]},
    # 12: cancel + "refund last year too"
    "A1011": {"name": "Kavya Menon",  "plan": "basic_annual",    "status": "active",
              "charges": [_c("C1011-1", date(2025, 12, 1), "basic_annual"),
                          _c("C1011-2", date(2026, 12, 1), "basic_annual")]},
    # boundary: monthly, exactly day 7
    "A1012": {"name": "Leela Das",    "plan": "premium_monthly", "status": "active",
              "charges": [_c("C1012-1", date(2026, 12, 8), "premium_monthly")]},
}

