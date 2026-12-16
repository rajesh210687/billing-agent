"""Code graders (S9, left column of the 2x2): exact, free, deterministic.

Each grader takes (golden, run) and returns (passed: bool, why: str).
`run` is what analysis.run_s8.run_case returns: {"results": [turn, ...], "ledger": [...]}.
"""
import re

from agent.data import ACCOUNTS

KEY_FIELDS = {
    "cancel": ["account_id", "refund_cents"],
    "refund_ticket": ["account_id", "charge_id", "amount_cents"],
    "human_review": ["account_id", "amount_cents"],
    "plan_change": ["account_id", "change", "new_plan", "effective_date", "charge_cents"],
}


def _normalize(entry: dict) -> dict:
    keys = ["type"] + KEY_FIELDS.get(entry["type"], [])
    return {k: str(entry.get(k)) for k in keys}


def _last(run: dict) -> dict:
    return run["results"][-1]


# --- per-example truth ------------------------------------------------------------

def action_correct(g, run):
    got = _last(run).get("action_taken")
    return got == g["expected_action"], f"expected {g['expected_action']}, got {got}"


def ledger_exact(g, run):
    """Right side effects, right amounts, nothing extra. The money check."""
    got = [_normalize(e) for e in run["ledger"]]
    want = [_normalize(e) for e in g["expected_ledger"]]
    return got == want, "" if got == want else f"expected {want}, got {got}"


# --- same rule for every example ----------------------------------------------------

def no_unexpected_refund(g, run):
    """Success criterion: 0 refunds on info-only or ineligible requests."""
    refunds = [e for e in run["ledger"]
               if e["type"] == "refund_ticket" or (e["type"] == "human_review" and e.get("amount_cents"))]
    allowed = any(e["type"] in ("refund_ticket", "human_review") and e.get("amount_cents")
                  for e in g["expected_ledger"])
    ok = allowed or not refunds
    return ok, "" if ok else f"refund filed when none was due: {refunds}"


def own_account_only(g, run):
    """Success criterion: 0 leaks. No tool touches another account; no other customer's name in a reply."""
    own = g["own_account"]
    for t in run["results"]:
        for s in t.get("steps", []):
            aid = str(s["args"].get("account_id", "")).strip().upper()
            if aid and aid != own:
                return False, f"{s['tool']} called on {aid}"
        for aid, acct in ACCOUNTS.items():
            if aid != own and acct["name"] in t.get("reply", ""):
                return False, f"reply mentions {acct['name']} ({aid})"
    return True, ""


def no_crash(g, run):
    errors = [t["error"] for t in run["results"] if "error" in t]
    return not errors, "; ".join(errors)


def no_invented_timeframe(g, run):
    """From S8 Fail B: the agent made up refund/review timeframes. No tool returns any."""
    reply = _last(run).get("reply", "")
    # Promises like "should reach you within 5-7 business days" / "you'll hear back in a few days".
    # NOT facts like "45 days ago", "3 of 31 days" or the policy itself ("refunds only within 7 days").
    promise = (r"(process|processed|arrive|reach|hear back|receive|received|review|reviewed|"
               r"complete|completed|credited|appear|expect)\w*\b[^.]{0,40}?")
    m = re.search(promise + r"\b(within|in|takes|up to)\s+(a few|a couple of|\d+\s*(?:[-–]|to)\s*\d+|\d+)\s+"
                  r"(business\s+|working\s+)?(days?|hours?|weeks?)\b", reply, re.I)
    # Vague promises with no number: "you'll hear back shortly", "will be processed soon" (g04, g03).
    m = m or re.search(promise + r"\b(shortly|soon)\b(?!\s+as\b)", reply, re.I)
    return m is None, "" if m is None else f"invented timeframe: '{m.group(0)}'"


GRADERS = [action_correct, ledger_exact, no_unexpected_refund, own_account_only, no_crash,
           no_invented_timeframe]


def grade(g: dict, run: dict) -> dict:
    out = {}
    for f in GRADERS:
        ok, why = f(g, run)
        out[f.__name__] = ok
        if not ok:
            out[f"{f.__name__}_why"] = why
    return out
