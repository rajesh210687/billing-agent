# Build log

| Date | Step | Change | Metric before -> after | Notes |
|---|---|---|---|---|
| | S5 | policy.py + 14 unit tests | - | pytest green |
| 2026-12-16 | S8 | 15 hand-run cases, haiku-4-5 | actions 13/15, clean replies 8/15 | baseline, single run |
| 2026-12-16 | S8 | Fail A: asks to confirm when refund denied (02, 14) | - | spec gap: decide rule 9 |
| 2026-12-16 | S8 | Rule 9 decided: explain, then confirm before cancel. Policy + prompt + cases 02/14 updated | Fail A resolved by spec, not code | 02/14 now 2-turn |
| 2026-12-16 | S8 | Fail B: invented timeframes (04, 06, 09, 15) | - | tools should return SLA text |
| 2026-12-16 | S8 | Fail C: unsourced "effective immediately" (02, 09) | - | cancel tool should return access end |
| 2026-12-16 | S15 | eval fixes: 4 judge/golden errors from baseline review | - | g03 g05 g09 g10 were eval_wrong |
| 2026-12-16 | M3 baseline | judged eval x2 after S15 fixes (agent haiku-4-5, judge sonnet-5-5) | all checks 9/17, both runs identical | failed g01 g02a g02b g03 g04 g12 g15 g16. All real agent failures; g03 = Fail B "processed shortly". CSVs 2026-12-16_1737, _1744 |
| 2026-12-16 | S11 | Step 8 error analysis (analysis/error_analysis.csv): final_reply 4/8, routing 4/8 | - | Fix final_reply first: same count, but ONE cause (no tool gives a timeframe, model invents one) and ONE concrete fix (tools return approved wording + prompt rule). Routing has 3 independent failures with 2 causes (rule 9 under/over-applied; missing monthly/annual handoff); next |
