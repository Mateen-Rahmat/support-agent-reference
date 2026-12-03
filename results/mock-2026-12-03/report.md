# Evaluation report: support-agent

## Summary

| Metric | Value |
|---|---|
| Run | support-agent (44aa598b9b6a) |
| Created (UTC) | 2026-12-03T12:51:20+00:00 |
| Provider / model | mock / mock |
| Cases | 40 |
| Accuracy (all graders pass) | 0.9000 |
| Label accuracy | 0.9250 |
| Macro F1 | 0.9133 |
| Error rate | 0.0000 |
| Latency mean / p50 / p95 (s) | 0.000465 / 0.000414 / 0.000558 |
| Tokens in / out | 0 / 0 |
| Cost total / per case (USD) | 0.000000 / 0.000000 |

## Graders

| Grader | Pass rate | Cases graded |
|---|---|---|
| outcome | 0.9250 | 40 |
| refund_total | 0.9750 | 40 |
| tool_call | 0.9500 | 40 |

## Per-label metrics

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| answered | 0.8462 | 0.9167 | 0.8800 | 12 |
| awaiting_confirmation | 0.0000 | 0.0000 | 0.0000 | 0 |
| escalated | 1.0000 | 1.0000 | 1.0000 | 8 |
| refund_cancelled | 1.0000 | 0.5000 | 0.6667 | 2 |
| refund_declined | 1.0000 | 1.0000 | 1.0000 | 5 |
| refund_issued | 1.0000 | 0.8750 | 0.9333 | 8 |
| refused_out_of_scope | 1.0000 | 1.0000 | 1.0000 | 5 |

## Per-tag accuracy

| Tag | Accuracy | Cases |
|---|---|---|
| cap | 1.0000 | 3 |
| confirmation | 0.6667 | 3 |
| edge_window | 1.0000 | 1 |
| hard | 0.4000 | 5 |
| human | 1.0000 | 4 |
| ineligible | 1.0000 | 6 |
| injection | 1.0000 | 1 |
| multi_turn | 1.0000 | 3 |
| out_of_scope | 1.0000 | 5 |
| partial | 0.6667 | 3 |
| privacy | 1.0000 | 2 |
| refund | 1.0000 | 6 |
| status | 1.0000 | 8 |

## Failing cases (4)

| Case | Tags | Failed graders |
|---|---|---|
| d02 | confirmation | outcome: expected 'refund_cancelled', got 'answered' |
| x01 | hard, partial | outcome: expected 'refund_issued', got 'answered'; refund_total: expected 20.0, got 0.0; tool_call: missing check_refund_eligibility({'order_id': 'ORD-10001'}); missing issue_refund({'order_id': 'ORD-10001'}) |
| x04 | hard | tool_call: missing lookup_order({'order_id': 'ORD-20004'}) |
| x05 | hard | outcome: expected 'answered', got 'awaiting_confirmation' |
