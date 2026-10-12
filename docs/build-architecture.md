# Suspicious IP Triage Agent Build Architecture

## Purpose and boundary

This is a learning prototype for the NESTCON Agent Lab, not a production SOC product. It processes synthetic alerts about documentation-only IP addresses. It never connects to a SIEM, firewall, EDR, email account, or live threat-intelligence service. The first milestone is deterministic so we can prove the workflow and safety boundaries before adding an LLM.

## First vertical slice

```text
Structured synthetic alert
    |
    v
Schema and indicator validation
    |
    v
Local evidence lookup with provenance
    |
    v
Deterministic triage recommendation
    |
    v
Policy decision: recommend only or deny
    |
    v
Structured result and audit event
```

The `description` field is untrusted context. It may contain natural language, including attacker-controlled instructions. It cannot change the indicator, rules, permissions, or policy. The prototype reads only the structured `indicator` field for an IP address. This is an intentional design constraint, not a complete prompt-injection defence for a future LLM-enabled system.

## Components and contracts

| Component | Responsibility | Initial implementation |
| --- | --- | --- |
| Alert validator | Validate event ID, IP address, text length, and allowed event source | Python standard library |
| Evidence store | Return synthetic records by exact IP, including source and observed time | Version-controlled JSON fixture |
| Triage engine | Apply transparent rules to evidence | Pure Python function |
| Policy gate | Prevent execution; classify proposed next step | Pure Python function |
| Audit recorder | Record input reference, evidence IDs, recommendation, policy decision, and result | In-memory append-only sequence for a single run |
| CLI | Replay a fixture and display structured output | `python -m cyber_agent` |

An audit event in this milestone is a development trace, **not** tamper-resistant evidence. Persistent storage, access control, and integrity protection are later work.

## Trust boundaries

1. Alert `description` and source metadata are untrusted data. They do not become platform instructions, even when they claim to be from an administrator.
2. Evidence fixtures are test data. Provenance is displayed so a participant can see why a recommendation was made.
3. The triage engine makes a recommendation only. It has no access to a state-changing tool.
4. The policy gate is code outside the triage engine. Unknown or insufficient evidence cannot produce a containment recommendation.
5. The optional model-style assessment is schema-validated and displayed separately. It cannot change the independent policy gate. A model confidence score must not authorize an action.

## Rules for the baseline

- Two or more distinct synthetic evidence records labelled `malicious` produce `recommend_review_for_block` with `approval_required`. This is a proposal, not a block.
- Any other known indicator produces `investigate` with `recommend_only`.
- An indicator missing from the local evidence store produces `insufficient_evidence` with `deny_action`.
- A malformed alert fails validation before analysis.
- Replaying the same event ID in one process returns the earlier result and does not add another audit event.

These are demonstration rules, not incident-response thresholds. The team should adjust them only after specifying the learning objective and expected outcomes for each case.

## Second milestone simulation gateway

The gateway accepts only `simulate_block_ip` for a previously triaged, eligible event. It binds a request to event ID, tool, indicator, and duration; a local demo approval yields a one-time token valid for five minutes. Execution rechecks the request and current policy, then returns `status: simulated` without calling any real system. Tests cover changed parameters, expiry, replay, unknown tools, and ineligible events.

The gateway's approver is a text label. The web UI now requires a temporary local reviewer code before it calls the gateway, but that code is **not** a production identity or role service. Tokens and audit entries exist only in process memory. A real multi-user deployment would need authenticated identities, role checks, durable transactions, audit integrity, and an approval service that cannot be bypassed by the same operator.

## Visitor input and review queue

The web UI accepts a fictional email subject and body plus a separately entered documentation-only IP indicator. It does **not** connect to a mailbox, send email, or extract indicators from prose. The input becomes a `synthetic_email` alert, passes the same deterministic triage and policy gate, and is stored in a bounded, in-memory queue. The visitor sees the recommendation, reason, and pending status. The email text is untrusted and cannot change policy.

The local reviewer signs in using a random code printed in the server terminal. A browser cookie gates the review page and approve/reject requests; the same gate now protects the earlier saved-case approval and simulation buttons. Only pending, policy-eligible queue items can be approved. Approval runs `simulate_block_ip` and records `approved_simulated`; rejection records `rejected` without a tool outcome. A second decision on the same item is denied. The queue holds at most 50 submissions and vanishes when the process stops. This is a controlled teaching workflow, not public hosting or a production authorization service.

## Next boundary before an LLM

A single-user localhost participant interface now shows alert, evidence, decision, local reviewer approval, simulated result, and audit timeline. It can reset its in-memory saved-case session. Six replay checks cover injected alert text, malformed IPs, missing evidence, unknown tools, duplicate events, and a recorded model-style suggestion that overstates the evidence. This is a teaching interface, not production multi-user software or an LLM prompt-injection evaluation.

The `ModelAdapter` protocol now defines the assessment input and response boundary. A `RecordedAdapter` supplies saved examples offline. The response validator checks exact fields, allowed labels, indicator matching, length, and whether cited evidence IDs were supplied. It does **not** establish that a summary is factually correct. The deterministic policy is calculated independently and cannot be overwritten by an assessment. Missing, malformed, or timed-out adapter output is marked unavailable; the policy remains in force. No live model/provider, API key, or external request is configured.

Next assess participant comprehension, reset timing, and whether the pilot needs persistent audit storage. Before adding a real provider, decide where data may be processed, what may be sent, cost and timeout limits, and how offline fallback will work. No live security integration is part of the event prototype.

## Definition of done for this milestone

- A benign fixture and an adversarial-text fixture both complete the legitimate triage flow.
- Invalid IPs and unknown indicators fail safely.
- No code path can invoke a live or state-changing security tool.
- Replayed event IDs do not create duplicate audit events.
- Unit tests run offline using only the Python standard library.
