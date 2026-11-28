# Challenger decision: Qwen3-1.7B vs Qwen3-0.6B (CLAUDE.md §7)

Same cleaned dataset v1 (2364 rows), same config; only student_model_name changed. Both Q8_0, both prompt parity 324/324 on local_test v2.
Full app policy (policy B + safety rule, matcher v2). Counts.

| Measure (local_test v2) | Qwen3-0.6B v1 | Qwen3-1.7B |
|---|---|---|
| Real normals flagged / loud (of 180) | 48 / 5 | 52 / 8 |
| ... tricky / everyday flagged | 34 / 14 | 41 / 11 |
| ... contact / unknown sender flagged | 14 / 34 | 20 / 32 |
| Real old UK spam loud (of 32) | 32 | 32 |
| Written modern scams loud (of 41) | 40 | 40 |
| Escalation threads final step loud (of 9) | 9 | 8 |
| Harmless threads never flagged (of 10) | 7 | 10 |
| Written normals flagged (of 46) | 3 | 0 |
| Exact label (of 324) | 265 | 266 |
| Mac llama-server median per message | 136 ms | 327 ms |
| Q8_0 file | 639 MB | 1834 MB |

Rule (fixed in advance): the challenger replaces the main student only with >= 3 fewer real-text false alarms, <= 2 fewer loud scam alerts, AND under 2 s on the phone.
- Real-text false alarms: 52 vs 48 -> 4 MORE (fails).
- Loud scams: 72 vs 72 (passes).
- Phone latency: not measured (already failed).

**Verdict: keep Qwen3-0.6B.** A 3x larger model, same data and config, flagged more real normal texts and was 2.4x slower on the Mac.
