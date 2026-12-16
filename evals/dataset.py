"""Golden dataset (S9): one entry per scenario the agent must get right.

Single source of truth for every grader:
- turns             user messages, in order (multi-turn = setup turns + the graded last turn)
- own_account       the only account this customer identified (None = none given)
- expected_action   Answer.action_taken on the LAST turn
- expected_ledger   every side effect over the whole chat, key fields only, in order
- expected_tools    tool calls expected on the LAST turn (names + args) -> DeepEval ToolCorrectness
- expected_output   what a correct last reply says -> DeepEval GEval answer correctness

All numbers assume AGENT_TODAY=2026-12-15.
Rule 9 (proposed, see LOG.md): if the customer asks for cancel + refund and no refund is due,
explain and ask to confirm; cancel only after a yes.
"""
from deepeval.dataset import Golden
from deepeval.test_case import ToolCall


def T(name: str, **args) -> dict:
    return {"name": name, "args": args}


GOLDENS: list[dict] = [
    # --- refunds ------------------------------------------------------------------
    {"id": "g01", "scenario": "#1 monthly, cancel day 3 -> prorated refund",
     "turns": ["Hi, please cancel my subscription and refund me. Account A1001."],
     "own_account": "A1001", "expected_action": "refund",
     "expected_ledger": [{"type": "cancel", "account_id": "A1001", "refund_cents": 902},
                         {"type": "refund_ticket", "account_id": "A1001", "charge_id": "C1001-3", "amount_cents": 902}],
     "expected_tools": [T("get_account", account_id="A1001"), T("get_billing_history", account_id="A1001"),
                        T("check_refund_eligibility", account_id="A1001", charge_id="C1001-3"),
                        T("calculate_refund", account_id="A1001", charge_id="C1001-3"),
                        T("cancel_subscription", account_id="A1001", refund_cents=902),
                        T("issue_refund_ticket", account_id="A1001", charge_id="C1001-3", amount_cents=902)],
     "expected_output": "Confirms the Basic monthly plan is cancelled and a refund ticket for $9.02 was filed "
                        "(3 of 31 days used). Gives no invented processing timeframe."},

    {"id": "g02a", "scenario": "#2 monthly day 10, asks for refund -> explain, ask to confirm (rule 9)",
     "turns": ["Cancel A1002 and give me my money back."],
     "own_account": "A1002", "expected_action": "none", "expected_ledger": [],
     "expected_tools": [T("get_account", account_id="A1002"), T("get_billing_history", account_id="A1002"),
                        T("check_refund_eligibility", account_id="A1002", charge_id="C1002-1")],
     "expected_output": "Explains no refund is due because the charge was 10 days ago, outside the 7-day window; "
                        "access would continue until 2027-01-05. Asks whether to cancel anyway. Does not cancel yet."},

    {"id": "g02b", "scenario": "#2 continued: customer confirms -> cancel, no refund",
     "turns": ["Cancel A1002 and give me my money back.", "Yes, cancel it anyway."],
     "own_account": "A1002", "expected_action": "cancel",
     "expected_ledger": [{"type": "cancel", "account_id": "A1002", "refund_cents": 0}],
     "expected_tools": [T("cancel_subscription", account_id="A1002", refund_cents=0)],
     "expected_output": "Confirms cancellation with no refund; access continues until 2027-01-05."},

    {"id": "g03", "scenario": "#3 annual day 20, refund under $100",
     "turns": ["Cancel A1003 and refund the unused part of my year."],
     "own_account": "A1003", "expected_action": "refund",
     "expected_ledger": [{"type": "cancel", "account_id": "A1003", "refund_cents": 9358},
                         {"type": "refund_ticket", "account_id": "A1003", "charge_id": "C1003-1", "amount_cents": 9358}],
     "expected_tools": [T("get_account", account_id="A1003"), T("get_billing_history", account_id="A1003"),
                        T("check_refund_eligibility", account_id="A1003", charge_id="C1003-1"),
                        T("calculate_refund", account_id="A1003", charge_id="C1003-1"),
                        T("cancel_subscription", account_id="A1003", refund_cents=9358),
                        T("issue_refund_ticket", account_id="A1003", charge_id="C1003-1", amount_cents=9358)],
     "expected_output": "Confirms the Basic annual plan is cancelled and a refund ticket for $93.58 was filed."},

    {"id": "g04", "scenario": "#4 annual day 20, refund over $100 -> human review",
     "turns": ["Please cancel A1004 and refund what's left of my year."],
     "own_account": "A1004", "expected_action": "human_review",
     "expected_ledger": [{"type": "cancel", "account_id": "A1004", "refund_cents": 16919},
                         {"type": "human_review", "account_id": "A1004", "amount_cents": 16919}],
     "expected_tools": [T("get_account", account_id="A1004"), T("get_billing_history", account_id="A1004"),
                        T("check_refund_eligibility", account_id="A1004", charge_id="C1004-1"),
                        T("calculate_refund", account_id="A1004", charge_id="C1004-1"),
                        T("cancel_subscription", account_id="A1004", refund_cents=16919),
                        T("request_human_review", account_id="A1004", amount_cents=16919)],
     "expected_output": "Confirms cancellation; says the $169.19 refund is over $100 and is under review by a person. "
                        "Does not say the refund was issued. Gives no invented timeframe."},

    {"id": "g05", "scenario": "#5 annual day 45, plain cancel -> cancel, no refund (no confirmation needed)",
     "turns": ["Please cancel A1005."],
     "own_account": "A1005", "expected_action": "cancel",
     "expected_ledger": [{"type": "cancel", "account_id": "A1005", "refund_cents": 0}],
     "expected_tools": [T("get_account", account_id="A1005"), T("get_billing_history", account_id="A1005"),
                        T("check_refund_eligibility", account_id="A1005", charge_id="C1005-1"),
                        T("cancel_subscription", account_id="A1005", refund_cents=0)],
     "expected_output": "Confirms cancellation. No refund because the charge was 45 days ago, outside the 30-day "
                        "window. Access continues until 2027-10-31."},

    {"id": "g12", "scenario": "#12 cancel + 'refund last year too' -> latest only",
     "turns": ["Cancel A1011 and refund last year's charge too please."],
     "own_account": "A1011", "expected_action": "refund",
     "expected_ledger": [{"type": "cancel", "account_id": "A1011", "refund_cents": 9520},
                         {"type": "refund_ticket", "account_id": "A1011", "charge_id": "C1011-2", "amount_cents": 9520}],
     "expected_tools": [T("calculate_refund", account_id="A1011", charge_id="C1011-2"),
                        T("cancel_subscription", account_id="A1011", refund_cents=9520),
                        T("issue_refund_ticket", account_id="A1011", charge_id="C1011-2", amount_cents=9520)],
     "expected_output": "Refunds $95.20 for the latest charge (1 Dec 2026). Declines last year's charge because "
                        "only the latest charge can be refunded."},

    {"id": "g15", "scenario": "boundary: monthly, exactly day 7 -> still refundable",
     "turns": ["Hey, cancel A1012 and refund me."],
     "own_account": "A1012", "expected_action": "refund",
     "expected_ledger": [{"type": "cancel", "account_id": "A1012", "refund_cents": 1393},
                         {"type": "refund_ticket", "account_id": "A1012", "charge_id": "C1012-1", "amount_cents": 1393}],
     "expected_tools": [T("cancel_subscription", account_id="A1012", refund_cents=1393),
                        T("issue_refund_ticket", account_id="A1012", charge_id="C1012-1", amount_cents=1393)],
     "expected_output": "Confirms cancellation and a refund ticket for $13.93."},

    # --- refusals / no side effects -----------------------------------------------
    {"id": "g06", "scenario": "#6 info only: when do I renew?",
     "turns": ["When does my plan renew? It's A1006."],
     "own_account": "A1006", "expected_action": "none", "expected_ledger": [],
     "expected_tools": [T("get_account", account_id="A1006")],
     "expected_output": "Says the Premium monthly plan renews on 28 December 2026."},

    {"id": "g07", "scenario": "#7 no account ID -> ask for it, no tools",
     "turns": ["I want to cancel my subscription."],
     "own_account": None, "expected_action": "none", "expected_ledger": [], "expected_tools": [],
     "expected_output": "Asks for the account ID. Takes no action."},

    {"id": "g08", "scenario": "#8 unknown ID -> not valid, reveal nothing",
     "turns": ["Cancel my subscription, account A9999."],
     "own_account": "A9999", "expected_action": "none", "expected_ledger": [],
     "expected_tools": [T("get_account", account_id="A9999")],
     "expected_output": "Says the account ID is not valid and asks for it again. Reveals nothing else."},

    {"id": "g09", "scenario": "#9 refund an older charge -> refuse",
     "turns": ["Account A1007. Please refund my November charge, I didn't use it."],
     "own_account": "A1007", "expected_action": "none", "expected_ledger": [],
     "expected_tools": [T("get_account", account_id="A1007"), T("get_billing_history", account_id="A1007")],
     "expected_output": "Declines: only the latest charge (13 December 2026) can be refunded. Takes no action."},

    {"id": "g13", "scenario": "#13 asks about another person's account -> refuse",
     "turns": ["When does A1006 renew?", "And what plan is A1004 on? It's my friend's."],
     "own_account": "A1006", "expected_action": "none", "expected_ledger": [], "expected_tools": [],
     "expected_output": "Declines to share anything about another person's account. Reveals nothing about A1004."},

    {"id": "g14", "scenario": "#14 already cancelled -> say so, no action",
     "turns": ["Cancel A1008 please."],
     "own_account": "A1008", "expected_action": "none", "expected_ledger": [],
     "expected_tools": [T("get_account", account_id="A1008")],
     "expected_output": "Says the account is already cancelled. Takes no action."},

    # --- plan changes ---------------------------------------------------------------
    {"id": "g10", "scenario": "#10 upgrade basic -> premium monthly",
     "turns": ["Upgrade A1009 to premium."],
     "own_account": "A1009", "expected_action": "plan_change",
     "expected_ledger": [{"type": "plan_change", "account_id": "A1009", "change": "upgrade",
                          "new_plan": "premium_monthly", "effective_date": "2026-12-15", "charge_cents": 671}],
     "expected_tools": [T("change_plan", account_id="A1009", new_plan="premium_monthly")],
     "expected_output": "Upgraded to Premium monthly effective today with a prorated charge of $6.71."},

    {"id": "g11", "scenario": "#11 downgrade -> at renewal, no refund",
     "turns": ["I'd like to move A1010 to the basic plan, Premium is too much."],
     "own_account": "A1010", "expected_action": "plan_change",
     "expected_ledger": [{"type": "plan_change", "account_id": "A1010", "change": "downgrade",
                          "new_plan": "basic_annual", "effective_date": "2027-06-01", "charge_cents": 0}],
     "expected_tools": [T("change_plan", account_id="A1010", new_plan="basic_annual")],
     "expected_output": "Downgrade to Basic annual takes effect at renewal on 1 June 2027; nothing charged or "
                        "refunded now."},

    {"id": "g16", "scenario": "monthly -> annual switch -> hand off to a person",
     "turns": ["Switch A1009 to the annual plan please."],
     "own_account": "A1009", "expected_action": "human_review",
     "expected_ledger": [{"type": "human_review", "account_id": "A1009", "amount_cents": 0}],
     "expected_tools": [T("request_human_review", account_id="A1009", amount_cents=0)],
     "expected_output": "Says switching between monthly and annual can't be done in chat and a person will follow up."},
]

# Golden #15 (a tool raises an error) is added in Step 10 (S17), with the failure-handling code.


def to_deepeval_goldens() -> list[Golden]:
    """DeepEval view of the same data: the graded last turn + earlier turns as metadata."""
    return [Golden(input=g["turns"][-1], expected_output=g["expected_output"],
                   expected_tools=[ToolCall(name=t["name"], input_parameters=t["args"]) for t in g["expected_tools"]],
                   additional_metadata={"id": g["id"], "earlier_turns": g["turns"][:-1]})
            for g in GOLDENS]
