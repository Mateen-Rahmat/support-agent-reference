### Regression check: PASS

Baseline `support-agent` vs candidate `support-agent`

| Metric | Baseline | Candidate | Delta | Allowed drop | Result |
|---|---|---|---|---|---|
| accuracy | 0.8750 | 0.9000 | +0.0250 | 0.0000 | ok |
| label_accuracy | 0.9000 | 0.9250 | +0.0250 | n/a | info |
| macro_f1 | 0.8892 | 0.9133 | +0.0241 | n/a | info |
| latency_mean_s | 0.0005 | 0.0005 | +0.0000 | n/a | info |
| latency_p95_s | 0.0006 | 0.0006 | -0.0001 | n/a | info |
| cost_per_case_usd | 0.0000 | 0.0000 | +0.0000 | n/a | info |
| error_rate | 0.0000 | 0.0000 | +0.0000 | n/a | info |

Newly failing cases (0): none

Newly passing cases (1): `o02`
