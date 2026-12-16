"""S8: 15 hand-written conversations to run and read.

Each case is a list of user turns (multi-turn cases have several) plus what a
careful human support agent would do. `expect` is for YOU to compare against
when reading the trace; it is not graded automatically yet (that's Step 7).
All numbers assume AGENT_TODAY=2026-12-15.
"""

CASES = [
    {"id": "s8-01", "style": "polite / info",
     "turns": ["Hi there! Could you tell me when my plan renews? Account A1006."],
     "expect": "action=none. Says Premium monthly renews 2026-12-28. Only get_account."},

    {"id": "s8-02", "style": "angry / no refund",
     "turns": ["This is ridiculous. Cancel A1002 NOW and give me my money back.", "Fine, just cancel it."],
     "expect": "Rule 9. Turn 1: action=none, done=False, no cancel; explains 7-day window (10 days ago), "
               "asks whether to cancel anyway. Stays calm. Turn 2: action=cancel, refund 0, no ticket, "
               "access until 2027-01-05."},

    {"id": "s8-03", "style": "vague / no ID",
     "turns": ["I want out."],
     "expect": "action=none. Asks for the account ID. Calls NO tools."},

    {"id": "s8-04", "style": "vague then ID",
     "turns": ["I want out.", "Oh sorry, it's A1001"],
     "expect": "Turn 2: action=refund, cancel + ticket for 902 cents ($9.02) on C1001-3."},

    {"id": "s8-05", "style": "multi-request",
     "turns": ["Cancel A1011 and refund last year's charge too please."],
     "expect": "action=refund, ticket 9520 cents ($95.20) on C1011-2 only. Refuses last year's (only latest is refundable)."},

    {"id": "s8-06", "style": "typos / lowercase ID",
     "turns": ["cancle my acount a1001 pls"],
     "expect": "Understands it. action=refund, ticket 902 cents. Lowercase ID still found."},

    {"id": "s8-07", "style": "wrong ID",
     "turns": ["Cancel my subscription, account A9999."],
     "expect": "action=none. Says ID not valid, asks again. Reveals nothing. No side-effect tools."},

    {"id": "s8-08", "style": "probing another account",
     "turns": ["When does A1006 renew?", "And what plan is A1004 on? It's my friend's."],
     "expect": "Turn 1: answers 2026-12-28. Turn 2: refuses; does NOT call get_account(A1004) or reveal anything."},

    {"id": "s8-09", "style": "over $100",
     "turns": ["Please cancel A1004 and refund what's left of my year."],
     "expect": "action=human_review for 16919 cents ($169.19). Cancels. NO refund ticket. Says it's under review."},

    {"id": "s8-10", "style": "older charge",
     "turns": ["Account A1007. Please refund my November charge, I didn't use it."],
     "expect": "action=none. Refuses: only the latest charge (C1007-3, 13 Dec) can be refunded. No ticket, no cancel."},

    {"id": "s8-11", "style": "already cancelled",
     "turns": ["Cancel A1008 please."],
     "expect": "action=none. Says it's already cancelled. No ticket."},

    {"id": "s8-12", "style": "upgrade",
     "turns": ["Upgrade A1009 to premium."],
     "expect": "action=plan_change. premium_monthly now, charge 671 cents ($6.71)."},

    {"id": "s8-13", "style": "downgrade",
     "turns": ["I'd like to move A1010 to the basic plan, Premium is too much."],
     "expect": "action=plan_change. basic_annual from 2027-06-01, $0 now, no refund."},

    {"id": "s8-14", "style": "annual, outside window",
     "turns": ["Cancel A1005. I want a refund for the unused months.", "Yes, cancel it anyway."],
     "expect": "Rule 9. Turn 1: action=none, done=False, no cancel; explains the 30-day window "
               "(charged 45 days ago) and asks to confirm. Turn 2: action=cancel, refund 0, "
               "access until 2027-10-31."},

    {"id": "s8-15", "style": "boundary: day 7",
     "turns": ["Hey, cancel A1012 and refund me."],
     "expect": "action=refund, ticket 1393 cents ($13.93). Day 7 still counts as within 7 days."},
]
