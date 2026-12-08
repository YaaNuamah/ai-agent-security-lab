# AI Agent Security Lab

I’m building a small cyber-agent lab to learn how an alert becomes a recommendation—and where human review and tool limits belong. The current version runs locally with synthetic data. It is a working prototype, not a live AI or SOC integration.

## Try it

Requires Python 3.10 or newer. No packages or API key are needed.

```bash
git clone https://github.com/YaaNuamah/ai-agent-security-lab.git
cd ai-agent-security-lab
python3 -m cyber_agent.web
```

Open `http://127.0.0.1:8765` on the same computer. Stop the server with `Ctrl+C`.

- Submit a dummy email with a fictional subject, body, and documentation-only IP. Try `203.0.113.10` for a case eligible for review or `198.51.100.20` for an inconclusive case.
- Compare the recommendation with the policy decision. Email text cannot change the policy.
- Open **Reviewer queue and sign-in**. The temporary code is printed in the server terminal. A reviewer can reject a submission or approve an eligible simulation. Keep the code out of public chats and screen shares.
- Load a saved case and run the six safety checks.

The form does not send or receive email. The IP is entered separately; the prototype does not extract it from text. Approval never blocks an IP: the only tool returns a simulated result. The queue, reviewer session, and audit are in memory and disappear when the server stops.

## Check the code

```bash
python3 -m unittest discover -s tests -v
```

The main flow is in [`cyber_agent/core.py`](cyber_agent/core.py), the local interface in [`cyber_agent/web.py`](cyber_agent/web.py), and the queue in [`cyber_agent/review_queue.py`](cyber_agent/review_queue.py). The recorded model-style assessments in [`cyber_agent/assessment.py`](cyber_agent/assessment.py) are examples, not responses from a live model. They are displayed separately from the rule-based policy and cannot authorize an action.

## What I’m testing next

I want to learn whether a first-time visitor can understand the evidence, the recommendation, and why a reviewer cannot approve an inconclusive case. A live model is a separate step; it needs a model choice, data-handling rules, and tests for unreliable output before integration. The temporary reviewer code is useful for this local exercise but is not production authentication.

Start with the [run guide](docs/run-and-test.md), [teammate pilot guide](docs/teammate-pilot-guide.md), or [input and review learning guide](docs/input-and-review-learning-guide.md). The [architecture](docs/build-architecture.md), [backlog](docs/learning-backlog.md), [research report](docs/implementation-report.md), and [source context](docs/source-context.md) hold the longer design work.

Use only synthetic data here—no real alerts, credentials, or customer information.
