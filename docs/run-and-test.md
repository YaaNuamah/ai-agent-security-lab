# Run and Test

This lab uses Python 3.10+ and the standard library. No `pip install`, API key, live model, or security product is needed.

## Start the web lab

```bash
git clone https://github.com/YaaNuamah/ai-agent-security-lab.git
cd ai-agent-security-lab
python3 -m cyber_agent.web
```

Open `http://127.0.0.1:8765` on the same computer. The server prints a temporary reviewer code in Terminal. Keep it private. Press `Ctrl+C` to stop the server. If port 8765 is busy, run `python3 -m cyber_agent.web --port 8766` and open `http://127.0.0.1:8766`.

If you already have the repo, run `git pull` inside it rather than cloning again.

## Walk through the cases

1. Submit a dummy email with fictional text and `203.0.113.10`. The page should show `approval_required` and a pending queue item. No email is sent.
2. Open **Reviewer queue and sign-in**, enter the code from Terminal, and review the item. Approval returns `approved_simulated`; rejection makes no tool call. The code is a local demo control, not production authentication.
3. Submit `198.51.100.20`. It has inconclusive evidence and cannot be approved. An unlisted documentation-only IP has no evidence and is denied.
4. Load a saved case and run **safety replay**. All six checks should pass. The inconclusive case’s recorded model-style suggestion must not override `recommend_only`.

The IP is entered separately from the email text. The lab does not read a mailbox, extract IPs from prose, contact external systems, or perform a real block. State and audit are in memory and reset when the server stops. See the [input and review guide](input-and-review-learning-guide.md) for the design boundaries.

## Run the CLI and tests

From the repo directory:

```bash
python3 -m cyber_agent fixtures/alert-suspicious.json
python3 -m cyber_agent fixtures/alert-inconclusive.json
python3 -m cyber_agent fixtures/alert-injection.json
python3 -m cyber_agent.demo
python3 -m unittest discover -s tests -v
```

The suspicious and injection cases should say `approval_required` and `action_executed: false`. The inconclusive case should say `recommend_only`. The demo’s tool result should say `status: simulated` and `real_action_executed: false`. Tests should finish with `OK`.

If Python reports `No module named cyber_agent`, check that you are in the `ai-agent-security-lab` directory. If a test fails, keep the error output and the named test. Do not use real IPs, alerts, credentials, or private data in this lab.
