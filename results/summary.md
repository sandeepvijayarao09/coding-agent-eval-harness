| run | agent | model | tasks | pass rate | 95% CI | contest | function | bugfix | feature | model calls (live) | cost $ | wall s |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| haiku | claude:haiku | claude-haiku-5-5 | 107 | 92.5% | [87.9, 97.2] | 77.4% (n=31) | 98.3% (n=60) | 100.0% (n=8) | 100.0% (n=8) | 107 (21) | 0.200 | 298 |
| haiku-sample2 | claude:haiku | claude-haiku-5-5 | 107 | 91.6% | [86.0, 96.3] | 77.4% (n=31) | 96.7% (n=60) | 100.0% (n=8) | 100.0% (n=8) | 107 (107) | 0.181 | 442 |
| haiku-repair1 | claude:haiku+repair1 | claude-haiku-5-5 | 107 | 94.4% | [89.7, 98.1] | 83.9% (n=31) | 98.3% (n=60) | 100.0% (n=8) | 100.0% (n=8) | 111 (4) | 0.220 | 109 |
| sonnet | claude:sonnet | claude-sonnet-5-5 | 107 | 87.9% | [81.3, 93.5] | 61.3% (n=31) | 98.3% (n=60) | 100.0% (n=8) | 100.0% (n=8) | 107 (107) | 1.709 | 698 |
| sonnet-repair1 | claude:sonnet+repair1 | claude-sonnet-5-5 | 107 | 91.6% | [86.0, 96.3] | 74.2% (n=31) | 98.3% (n=60) | 100.0% (n=8) | 100.0% (n=8) | 115 (8) | 1.992 | 56 |

| a | b | a - b | 95% CI | a only | b only | McNemar p |
|---|---|---:|---|---:|---:|---:|
| sonnet | haiku | -4.7 pts | [-11.2, 0.9] | 3 | 8 | 0.227 |
| haiku-sample2 | haiku | -0.9 pts | [-4.7, 2.8] | 2 | 3 | 1.000 |
| haiku-repair1 | haiku | +1.9 pts | [0.0, 4.7] | 2 | 0 | 0.500 |
| sonnet-repair1 | sonnet | +3.7 pts | [0.9, 7.5] | 4 | 0 | 0.125 |
| sonnet-repair1 | haiku-repair1 | -2.8 pts | [-7.5, 1.9] | 2 | 5 | 0.453 |

Gate haiku-repair1 -> sonnet: **FAIL** (pass rate dropped 6.5% > allowed 5.0%)
