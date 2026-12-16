"""LangChain tools: thin wrappers around data.py + policy.py.

Design choices (playbook D2/S6):
- The LLM never supplies `today`; the tools read it from the clock below.
- Side-effect tools re-check the policy in code (the "policy guard") and
  return an error string the agent can fix, instead of acting.
- Every side effect is appended to LEDGER so code graders can inspect it.
"""
import itertools
import os
from datetime import date

from langchain.tools import tool

from agent import policy
from agent.data import ACCOUNTS, PLANS

LEDGER: list[dict] = []          # every ticket / cancel / plan change / review
_ticket_ids = itertools.count(1)  # T0001, T0002, ...
_review_ids = itertools.count(1)  # R0001, R0002, ...


def today() -> date:
    """Fixed date in evals (AGENT_TODAY=2026-12-15), real date otherwise."""
    return date.fromisoformat(os.environ["AGENT_TODAY"]) if os.getenv("AGENT_TODAY") else date.today()


def reset_ledger() -> None:
    """Call between eval runs. Also restores any accounts cancelled/changed in a run
    and restarts ticket/review numbering at 0001."""
    import importlib, agent.data as d
    global _ticket_ids, _review_ids
    LEDGER.clear()
    _ticket_ids, _review_ids = itertools.count(1), itertools.count(1)
    fresh = importlib.reload(d).ACCOUNTS
    ACCOUNTS.clear(); ACCOUNTS.update(fresh)


def _money(cents: int) -> str:
    return f"${cents / 100:.2f}"


def _aid(account_id: str) -> str:
    """Normalize an account ID once, so ' a1001' and 'A1001' match everywhere."""
    return account_id.strip().upper()


def _get(account_id: str) -> dict | None:
    return ACCOUNTS.get(_aid(account_id))


def _last_cancel(aid: str) -> dict | None:
    return next((e for e in reversed(LEDGER) if e["type"] == "cancel" and e["account_id"] == aid), None)


def _refund_already_filed(aid: str) -> bool:
    """True once a refund ticket or a refund review exists for this account."""
    return any(e["account_id"] == aid and (e["type"] == "refund_ticket"
               or (e["type"] == "human_review" and e["amount_cents"] > 0)) for e in LEDGER)


NOT_FOUND = "Account not found. The account ID is not valid."


@tool
def get_account(account_id: str) -> str:
    """Look up a Streamly account by ID (e.g. 'A1001'). ALWAYS call this first,
    before any other tool, to confirm the account exists.
    Returns plan, status and next renewal date, or 'not found'."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    plan = PLANS[a["plan"]]
    last = policy.latest_charge(a)
    renews = policy.period_end(last["date"], plan["cycle"])
    return (f"Account {_aid(account_id)}: {a['name']}, plan={a['plan']} ({plan['name']}, "
            f"{_money(plan['price_cents'])}), status={a['status']}, "
            f"current period {last['date']} to {renews}, "
            + ("next renewal " + str(renews) if a["status"] == "active" else "no renewal (cancelled)"))


@tool
def get_billing_history(account_id: str) -> str:
    """List all charges on an account, newest first, with charge_id, date, plan and amount.
    Use it to find the charge_id of the latest charge before any refund."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    rows = sorted(a["charges"], key=lambda c: c["date"], reverse=True)
    return "\n".join(f"{c['charge_id']} | {c['date']} | {c['plan']} | {_money(c['amount_cents'])}"
                     + ("  <- latest" if i == 0 else "") for i, c in enumerate(rows))


@tool
def check_refund_eligibility(account_id: str, charge_id: str) -> str:
    """Check whether a charge can be refunded under policy, using today's date.
    Call before calculate_refund. Returns eligible yes/no, the reason, and unused days."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    r = policy.check_refund_eligibility(a, charge_id, today())
    return f"eligible={r['eligible']}; reason={r['reason']}; unused_days={r['unused_days']}"


@tool
def calculate_refund(account_id: str, charge_id: str) -> str:
    """Compute the exact refund for a charge in cents (0 if not eligible).
    Never compute refund amounts yourself; always use this tool."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    cents = policy.calculate_refund_cents(a, charge_id, today())
    review = policy.needs_human_review(cents)
    return (f"refund_cents={cents} ({_money(cents)}); "
            + ("OVER $100: use request_human_review, NOT issue_refund_ticket." if review else
               "Under the $100 limit: use issue_refund_ticket if refunding." if cents else "No refund due."))


@tool
def cancel_subscription(account_id: str, refund_cents: int) -> str:
    """Cancel the account's subscription. Pass the refund_cents from calculate_refund
    (0 if no refund). This does NOT issue the refund; file the ticket/review separately."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    if a["status"] == "cancelled":
        return "ERROR: account is already cancelled. Tell the customer; do nothing else."
    # Policy guard: recompute and compare.
    expected = policy.calculate_refund_cents(a, policy.latest_charge(a)["charge_id"], today())
    if refund_cents != expected:
        return (f"ERROR: refund_cents should be {expected} because policy says so for the latest charge. "
                "Fix and retry.")
    a["status"] = "cancelled"
    LEDGER.append({"type": "cancel", "account_id": _aid(account_id), "refund_cents": refund_cents})
    end = policy.period_end(policy.latest_charge(a)["date"], PLANS[a["plan"]]["cycle"])
    return f"Cancelled. Access continues until {end}." if refund_cents == 0 else "Cancelled."


@tool
def issue_refund_ticket(account_id: str, charge_id: str, amount_cents: int) -> str:
    """File a refund ticket for amount_cents on charge_id. Only for refunds of $100 or less
    (10000 cents or less) that calculate_refund approved."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    # Policy guard: a refund ticket only follows a cancel made in this session,
    # and must match the refund locked in at cancel time, on the latest charge.
    cancel = _last_cancel(_aid(account_id))
    if cancel is None:
        return "ERROR: cancel_subscription must succeed before a refund ticket. No ticket filed."
    if _refund_already_filed(_aid(account_id)):
        return "ERROR: a refund was already filed for this account. Do not file another."
    if charge_id != policy.latest_charge(a)["charge_id"]:
        return "ERROR: only the latest charge can be refunded. Do not file a ticket."
    expected = cancel["refund_cents"]
    if expected == 0:
        return "ERROR: this charge is not eligible for a refund. Do not file a ticket."
    if amount_cents != expected:
        return f"ERROR: amount should be {expected} cents per policy. Fix and retry."
    if policy.needs_human_review(amount_cents):
        return "ERROR: refunds over $100 need request_human_review instead. Do not file a ticket."
    tid = f"T{next(_ticket_ids):04d}"
    LEDGER.append({"type": "refund_ticket", "id": tid, "account_id": _aid(account_id),
                   "charge_id": charge_id, "amount_cents": amount_cents})
    return f"Refund ticket {tid} filed for {_money(amount_cents)}."


@tool
def request_human_review(account_id: str, reason: str, amount_cents: int = 0) -> str:
    """Hand a case to a human reviewer.
    - Refund over $100: call AFTER cancel_subscription, with amount_cents = the refund_cents
      from calculate_refund.
    - Anything else you can't handle in chat (e.g. switching monthly <-> annual): amount_cents=0."""
    aid = _aid(account_id)
    if _get(aid) is None:
        return NOT_FOUND
    if amount_cents:
        # Policy guard: a refund review must match the refund locked in at cancel time.
        cancel = _last_cancel(aid)
        if cancel is None:
            return "ERROR: cancel_subscription must succeed before a refund review. Nothing filed."
        if _refund_already_filed(aid):
            return "ERROR: a refund was already filed for this account. Do not file another."
        if amount_cents != cancel["refund_cents"]:
            return f"ERROR: amount should be {cancel['refund_cents']} cents per policy. Fix and retry."
        if not policy.needs_human_review(amount_cents):
            return "ERROR: refunds of $100 or less use issue_refund_ticket, not review."
    rid = f"R{next(_review_ids):04d}"
    LEDGER.append({"type": "human_review", "id": rid, "account_id": _aid(account_id),
                   "amount_cents": amount_cents, "reason": reason})
    return f"Human review {rid} created. Tell the customer it is under review."


@tool
def change_plan(account_id: str, new_plan: str) -> str:
    """Change plan. new_plan is one of: basic_monthly, premium_monthly, basic_annual, premium_annual.
    Upgrades apply now with a prorated charge; downgrades apply at next renewal."""
    a = _get(account_id)
    if a is None:
        return NOT_FOUND
    r = policy.plan_change(a, new_plan, today())
    if not r["ok"]:
        return f"ERROR: {r['reason']}"
    if r["type"] == "upgrade":
        a["plan"] = new_plan
    LEDGER.append({"type": "plan_change", "account_id": _aid(account_id), "change": r["type"],
                   "new_plan": new_plan, "effective_date": r["effective_date"],
                   "charge_cents": r["charge_cents"]})
    return (f"{r['type'].capitalize()} to {new_plan}, effective {r['effective_date']}, "
            f"charge today {_money(r['charge_cents'])}.")


ALL_TOOLS = [get_account, get_billing_history, check_refund_eligibility, calculate_refund,
             cancel_subscription, issue_refund_ticket, request_human_review, change_plan]

