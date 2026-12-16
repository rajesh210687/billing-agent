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
