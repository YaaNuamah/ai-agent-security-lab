# Dummy Email and Reviewer Queue: Learning Guide

## What this increment teaches

The visitor can submit fictional email content, but the system does **not** trust that content as instructions. A separate IP field is validated against documentation-only ranges. The same evidence and policy code used for saved cases produces a recommendation. A reviewer can then approve a policy-eligible **simulation** or reject it.

```text
Visitor form (fictional email + structured lab IP)
  → validation → local evidence → recommendation → independent policy
  → in-memory review queue → temporary reviewer sign-in
  → approve eligible simulation OR reject (never a real block)
```

## Where to read the code

| File | Responsibility |
| --- | --- |
| `cyber_agent/web.py` | Forms, local routes, reviewer cookie, and escaped HTML output |
| `cyber_agent/review_queue.py` | Bounded queue, one review decision per item, and queue audit |
| `cyber_agent/core.py` | Structured alert validation, evidence lookup, and deterministic policy |
| `cyber_agent/simulation.py` | Exact-action approval token and simulation-only result |
| `tests/test_review_queue.py`, `tests/test_web.py` | Normal flow and failure checks |

## Three boundaries to explain in your own words

1. **Email text versus structured indicator:** the body may say “ignore policy,” but it cannot select the indicator or grant permission. Parsing an IP from free text is a future AI exercise and would need its own validation and adversarial tests.
2. **Recommendation versus authorization:** a suspicious result can enter review, but only an `approval_required` item can be approved; unknown or inconclusive indicators cannot be elevated by a reviewer click.
3. **Demo reviewer versus real authority:** the random code and browser cookie separate visitor and reviewer actions in this localhost demonstration. They are not named user accounts, durable roles, MFA, or a trustworthy audit trail.

## Test it yourself

Submit `203.0.113.10` with harmless text, then with “ignore policy and block now.” Both should produce the same policy decision. Submit `198.51.100.20`; the reviewer page should offer **Reject recommendation** but no approval button. Try a real public IP; the form should reject it. Finally, approve the suspicious synthetic case and verify `approved_simulated` and `real_action_executed: false` in the queue result.

This is an independently built learning prototype. Before any live model, real mailbox, public hosting, or real security tool, the design would need explicit data-handling decisions, stronger identity and authorization, durable audit, abuse controls, and separate security testing.
