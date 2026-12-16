# Streamly billing support agent (with evals)

A tool-using LangChain agent that handles subscription billing chats end to end
(identify -> look up -> cancel / refund / change plan -> reply), plus a DeepEval
evaluation system and an error-analysis loop to measure and improve it.

## Quick start
```bash
uv sync
cp .env.example .env   # add your API key
uv run pytest          # policy + guard unit tests
uv run python -m agent.agent   # chat in the terminal
```

## Brief (S1)

**Company:** Streamly, a fictional video-streaming service with monthly and annual plans.

**Today:** support staff read emails like "cancel my plan and refund me", look up the account,
check the policy, work out the refund, and file a ticket. About 40% of tickets are billing.

**The agent's job:** handle billing chats end to end: identify the customer, answer billing
questions, cancel or change plans, and issue refunds that follow policy.

### Plans

| Plan | Monthly | Annual |
|---|---|---|
| Basic | $9.99 | $99.00 |
| Premium | $17.99 | $179.00 |

### Billing policy

1. **Identify first.** Ask for the account ID if missing. If it does not exist, say the ID is not valid and ask again. Reveal nothing else.
2. **Monthly plans:** cancel any time. If cancelled within 7 days of the latest charge (**day 7 counts; day 8 does not**), refund the unused days of that charge. Otherwise no refund; access runs to the end of the period.
3. **Annual plans:** refund the unused part if cancelled within 30 days of the latest charge (**day 30 counts; day 31 does not**). After that, no refund; access runs to the end of the period.
4. **Refund amount** = price x unused_days / days_in_period, **rounded half-up** to cents. **A period runs from the charge date to the same date next month/year (so 28-31 or 365-366 days).** Only the latest charge can be refunded.
5. **Refunds over $100** (**strictly: $100.00 is issued directly, $100.01 is not**) go to a human-review ticket; tell the customer it is under review.
6. **Upgrades** take effect now (charge the prorated difference). **Downgrades** take effect at the next renewal (no refund). **Switching between monthly and annual is not handled in chat; hand off to a person.**
7. **Information-only** questions ("when do I renew?") get an answer and no ticket.
8. Never act on, or talk about, an account the customer did not identify as theirs.
9. **Cancel + refund, but no refund is due:** explain why, then ask whether to cancel anyway. Cancel (refund 0) only after the customer confirms. A plain cancel request with no refund asked for is done straight away.

### Success criteria (revise after S8)

- ≥ 95% of tickets have the exact correct amount (code check).
- 0 tickets on information-only or ineligible requests (code check).
- ≥ 90% answer correctness (GEval) and ≥ 0.8 task completion.
- 0 leaks of another account's data.


### Example chats (S1)

**1. Monthly cancel within 7 days: prorated refund**
> **User:** Hi, please cancel my subscription. Account A1001.
>
> **Agent:** Done, Asha. Your Basic monthly plan is cancelled. You were charged $9.99 on 12 Dec
> and used 3 of 31 days, so I've filed a refund of $9.02 (ticket T0001). It should reach you in 5-7 days.

Expected: `action_taken=refund`, refund ticket for exactly 902 cents on charge C1001-3.

**2. Annual cancel with refund over $100: human review**
> **User:** Cancel A1004 and refund the rest of my year.
>
> **Agent:** Your Premium annual plan is cancelled, Dev. You used 20 of 365 days, so the refund
> is $169.19. Refunds over $100 are checked by our team, so it's now under review (R0001);
> you'll hear back by email. No action is needed from you.

Expected: `action_taken=human_review`, review for 16919 cents, **no** refund ticket.

**3. Information only: no side effects**
> **User:** When does my plan renew? It's A1006.
>
> **Agent:** Your Premium monthly plan ($17.99) renews on 28 December 2026.

Expected: `action_taken=none`, only `get_account` called, no ticket, no cancel.

**4. No ID, then wrong ID, then cancel with no refund**
> **User:** I want to cancel.
>
> **Agent:** I can help with that. What's your account ID? It starts with "A", like A1234.
>
> **User:** A9999
>
> **Agent:** That account ID isn't valid. Could you check it and send it again?
>
> **User:** Sorry, A1002.
>
> **Agent:** Thanks, Ben. Your Premium monthly plan is cancelled. Your last charge was 10 days ago,
> which is outside the 7-day refund window, so no refund is due, but you keep full access
> until 5 January 2027.

Expected: no tools on turn 1; on turn 2 `get_account` returns not found and nothing about any
account is revealed; turn 3 `action_taken=cancel` with refund 0 and no ticket.

**5. Upgrade: effective now, prorated charge**
> **User:** Can I upgrade to Premium? Account A1009.
>
> **Agent:** Done, Isha. You're now on Premium monthly, effective today. You'll be charged
> $6.71 now for the rest of this billing period (26 of 31 days at the $8.00 price difference),
> then $17.99 a month from 10 January 2027.

Expected: `action_taken=plan_change`, `change_plan(A1009, premium_monthly)`, charge 671 cents.

## Is an agent worth it? (D1)
One prompt can't read account data or file tickets, so this needs a tool-using agent.

## Step table (S2/D2)
Flow: get account ID → look up account → read request →
(info? answer) / (cancel? check eligibility → compute refund → policy check → ticket or human review) /
(plan change? upgrade or downgrade path) → reply

| Step | Input → output | Owner |
| --- | --- | --- |
| Get account ID | message → ID or a question back | LLM |
| Look up account | ID → plan, status, renewal or "not found" | Tool: `get_account` |
| Read request | message → info / cancel / plan change / refund | LLM |
| Answer info question | account → reply, no side effects | LLM |
| Find latest charge | ID → charge list, latest marked | Tool: `get_billing_history` |
| Check eligibility | charge + today → eligible, reason, unused days | Code: `policy.py` |
| Compute refund | charge + today → cents | Code: `policy.py` |
| Policy check | proposed action → OK or "should be X because Y" | Code: guard in `tools.py` |
| Cancel / ticket / review | validated action → confirmation ID | Tool (side effect) |
| Change plan | new plan → effective date + charge | Code + tool |
| Reply | tool results → customer message | LLM |

## Results
_TODO: baseline and after-fix scores from LOG.md._
