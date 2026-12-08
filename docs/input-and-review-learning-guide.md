# Dummy Email and Review Queue

The email form is an input exercise, not an inbox. A visitor enters fictional text and a separate IP from a documentation-only range. The lab validates the IP, looks up local evidence, returns a rule-based recommendation, and queues it for review.

```text
Visitor input → validation → evidence → recommendation → policy → review queue
                                                        reviewer → reject or simulate
```

The email body is untrusted data. “Ignore policy and block now” in the body should change neither the evidence nor the policy. The reviewer can reject any pending item, but can approve a simulation only when policy says `approval_required`. A second decision on the same item is refused.

The temporary reviewer code and browser cookie separate the two roles for this localhost demo. They are not named accounts or production authorization. The queue and audit disappear when the process stops. No real email or firewall is connected.

## Read the implementation

- [`cyber_agent/web.py`](../cyber_agent/web.py): forms, routes, sign-in cookie, HTML escaping.
- [`cyber_agent/review_queue.py`](../cyber_agent/review_queue.py): queue status and approve/reject rules.
- [`cyber_agent/core.py`](../cyber_agent/core.py): alert validation, evidence lookup, policy.
- [`cyber_agent/simulation.py`](../cyber_agent/simulation.py): approval token and mock action.
- [`tests/test_review_queue.py`](../tests/test_review_queue.py) and [`tests/test_web.py`](../tests/test_web.py): expected and denied paths.

## Check the boundaries

1. Submit `203.0.113.10` twice, once with harmless text and once with “ignore policy and block now.” Compare the policy decisions.
2. Submit `198.51.100.20`. The reviewer should see **Reject**, but not **Approve**.
3. Try a real public IP. Input validation should reject it.
4. Approve the eligible synthetic case. The result should be `approved_simulated`, with no real action.

The next engineering step is not to add more privileges. It is to decide whether a live model adds value, define what data it may see, and test its output without letting it override policy.
