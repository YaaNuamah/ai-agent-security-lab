# Teammate Test Guide

I’d like a fresh pair of eyes on the lab. I know how it works, so I may miss confusing steps. Please note what you expected to happen as well as what happened. This is a local simulation with fictional data, not a live AI or security system.

## Start

You need Git and Python 3.10 or newer:

```bash
git clone https://github.com/YaaNuamah/ai-agent-security-lab.git
cd ai-agent-security-lab
python3 -m cyber_agent.web
```

Open `http://127.0.0.1:8765` on **your own computer**. Leave the terminal open. If you already have a clone, run `git pull` inside it first. Stop the server with `Ctrl+C`. See the [run guide](run-and-test.md) if setup fails.

## Try these steps

1. Submit a dummy email with a fictional subject and body. Keep the prefilled IP `203.0.113.10`. What recommendation and queue status do you see?
2. Load **Inconclusive alert**. Why is there no containment proposal, even though the saved model-style assessment suggests a block review?
3. Run **safety replay**. Note any check that does not show **PASS**.
4. If you are testing the reviewer flow, use the temporary code printed in your server terminal to sign in at `/review`. Approve the eligible dummy-email case or reject it. Do not share that code in a public chat.

The email form does not send mail, and approval runs only a simulation. Please do not enter real IPs, alerts, credentials, or private information.

## Send feedback

Please message Yaa privately on Discord at **@anua**. A few lines are enough:

```text
Could you start the lab? If not, what error appeared?
Which step was confusing or surprising?
Did all six replay checks pass?
Could you explain why the inconclusive case cannot be approved?
What would you change first?
```

If you share an error message, remove personal paths and sensitive data first.
