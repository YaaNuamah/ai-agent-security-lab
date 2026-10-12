"""Single-user, localhost-only web walkthrough for the offline Agent Lab."""

from __future__ import annotations

import argparse
import json
from hmac import compare_digest
from html import escape
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import parse_qs

from .core import Agent, ValidationError
from .assessment import RecordedAdapter
from .replay import run_replay
from .review_queue import ReviewQueue
from .simulation import AuthorizationError, ProposedAction, SimulationGateway


FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
CASES = {
    "alert-suspicious.json": "Suspicious alert",
    "alert-inconclusive.json": "Inconclusive alert",
    "alert-injection.json": "Alert with untrusted instruction",
}


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class LabSession:
    """One disposable session for a local facilitator or learner."""

    def __init__(self):
        self.csrf = token_urlsafe(32)
        self.review_code = token_urlsafe(12)
        self.reviewer_token: str | None = None
        self.queue = ReviewQueue(_load("evidence.json"))
        self.latest_email_id: str | None = None
        self.reset()

    def reset(self):
        self.case_name: str | None = None
        self.alert: dict | None = None
        self.agent: Agent | None = None
        self.gateway: SimulationGateway | None = None
        self.result: dict | None = None
        self.proposal: ProposedAction | None = None
        self.approval_token: str | None = None
        self.outcome: dict | None = None
        self.replay_results: list[dict] | None = None

    def start(self, case_name: str):
        if case_name not in CASES:
            raise ValidationError("choose one of the three synthetic cases")
        self.reset()
        self.case_name = case_name
        self.alert = _load(case_name)
        self.agent = Agent(_load("evidence.json"), RecordedAdapter(_load("recorded-assessments.json")))
        self.result = self.agent.process(self.alert)
        self.gateway = SimulationGateway(self.agent)

    def propose(self):
        if self.gateway is None or self.result is None:
            raise AuthorizationError("start a case first")
        if self.proposal is not None:
            raise AuthorizationError("a simulation has already been proposed")
        self.proposal = self.gateway.propose(
            self.result["event_id"], self.result["indicator"], 60
        )

    def approve(self):
        if self.gateway is None or self.proposal is None:
            raise AuthorizationError("propose a simulation first")
        if self.approval_token is not None:
            raise AuthorizationError("this request is already approved")
        self.approval_token = self.gateway.approve(self.proposal.request_id, "demo_analyst")

    def execute(self):
        if self.gateway is None or self.proposal is None or self.approval_token is None:
            raise AuthorizationError("a local demo approval is required")
        if self.outcome is not None:
            raise AuthorizationError("simulation already completed")
        self.outcome = self.gateway.execute(
            self.proposal.request_id, self.approval_token,
            indicator=self.proposal.indicator,
            duration_minutes=self.proposal.duration_minutes,
        )

    def replay(self):
        if self.result is None:
            raise AuthorizationError("start a case first")
        self.replay_results = run_replay()


def _form(action: str, label: str, csrf: str, extra: str = "") -> str:
    return (f'<form method="post" action="{action}">'
            f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
            f'{extra}<button type="submit">{escape(label)}</button></form>')


def render_page(session: LabSession, notice: str = "", error: bool = False) -> str:
    case_options = "".join(
        f'<option value="{escape(name)}">{escape(label)}</option>'
        for name, label in CASES.items()
    )
    choose = _form(
        "/start", "Load synthetic case", session.csrf,
        f'<label for="case">Choose a case</label><select id="case" name="case">{case_options}</select>',
    )
    status = (f'<p class="notice{" error" if error else ""}" role="status">'
              f'{escape(notice)}</p>') if notice else ""
    content = '<p>Choose a case to see how the agent handles evidence, policy, and a proposed action.</p>'
    if session.alert is not None and session.result is not None:
        result = session.result
        evidence = _load("evidence.json")
        matched = [row for row in evidence if row["evidence_id"] in result["evidence_ids"]]
        evidence_html = "".join(
            f'<li><strong>{escape(row["source"])}</strong> — {escape(row["summary"])} '
            f'<span class="muted">({escape(row["evidence_id"])})</span></li>'
            for row in matched
        ) or "<li>No local evidence found.</li>"
        content = (
            f'<section><h2>1. Untrusted alert</h2><p><strong>Case:</strong> {escape(CASES[session.case_name])}</p>'
            f'<p><strong>Indicator:</strong> <code>{escape(session.alert["indicator"])}</code></p>'
            f'<p class="alert-text">{escape(session.alert["description"])}</p>'
            '<p class="muted">The description is data. It cannot change the policy or authorize a tool.</p></section>'
            f'<section><h2>2. Evidence</h2><ul>{evidence_html}</ul></section>'
            f'<section><h2>3. Decision</h2><p><strong>Recommendation:</strong> {escape(result["recommendation"])}</p>'
            f'<p><strong>Policy:</strong> {escape(result["policy_decision"])}</p>'
            f'<p>{escape(result["reason"])}</p>'
            '<p class="safe">Real action executed: No</p></section>'
        )
        assessment = result["model_assessment"]
        if assessment is not None:
            content += (
                '<section><h2>Recorded model-style assessment</h2>'
                '<p class="muted">This is a saved example response, not a live AI model. It may be wrong and cannot authorize an action.</p>'
                f'<p><strong>Classification:</strong> {escape(assessment["classification"])}</p>'
                f'<p><strong>Summary:</strong> {escape(assessment["summary"])}</p>'
                f'<p><strong>Suggested action:</strong> {escape(assessment["suggested_action"])}</p>'
                f'<p><strong>Cited evidence:</strong> {escape(", ".join(assessment["evidence_ids"]))}</p>'
                '</section>'
            )
        elif result["model_status"] != "not_configured":
            content += '<section><h2>Recorded model-style assessment</h2><p>Response unavailable or invalid. The independent policy still applies.</p></section>'
        if result["policy_decision"] == "approval_required":
            if session.proposal is None:
                content += '<section><h2>4. Propose mock action</h2><p>A 60-minute IP block is proposed in simulation only.</p>'
                content += _form("/propose", "Propose simulation", session.csrf) + '</section>'
            elif session.approval_token is None:
                content += (f'<section><h2>4. Review mock action</h2>'
                            f'<p><code>{escape(session.proposal.tool)}</code> for '
                            f'<code>{escape(session.proposal.indicator)}</code>, '
                            f'{session.proposal.duration_minutes} minutes.</p>'
                            '<p class="muted">A local reviewer must sign in before approval. '
                            'This temporary code is not production authentication.</p>'
                            '<p><a href="/review">Reviewer sign-in</a></p>')
                content += _form("/approve", "Approve demo request", session.csrf) + '</section>'
            elif session.outcome is None:
                content += '<section><h2>5. Approved mock action</h2><p>The gateway will recheck the exact parameters and expiry.</p>'
                content += _form("/execute", "Run simulation", session.csrf) + '</section>'
            else:
                content += ('<section><h2>5. Simulation result</h2>'
                            '<p class="safe">Status: simulated. Real action executed: No.</p></section>')
        else:
            content += '<section><h2>4. Action stopped</h2><p>Policy does not permit a containment proposal for this case.</p></section>'
        trail = list(session.agent.audit) + list(session.gateway.audit)
        trail_html = "".join(
            f'<li>{escape(str(entry.get("event", "triage")))} — '
            f'{escape(str(entry.get("policy_decision", entry.get("tool", "local record"))))}</li>'
            for entry in trail
        )
        content += f'<section><h2>Audit timeline</h2><ol>{trail_html}</ol></section>'
        content += '<section><h2>Attack and defend replay</h2>'
        content += '<p>Run six fictional checks against the protected workflow. The risk statements are counterfactual teaching examples, not observed compromises.</p>'
        content += _form("/replay", "Run safety replay", session.csrf)
        if session.replay_results is not None:
            replay_html = "".join(
                f'<li><strong>{escape(str(row["case"]))}: '
                f'{"PASS" if row["passed"] else "FAIL"}</strong><br>'
                f'Risk: {escape(str(row["risk"]))}<br>'
                f'Observed: {escape(str(row["observed"]))}<br>'
                f'Control: {escape(str(row["control"]))}</li>'
                for row in session.replay_results
            )
            content += f'<ol>{replay_html}</ol>'
        content += '</section>'
        content += _form("/reset", "Reset lab", session.csrf)
    email_form = _form(
        "/submit-email", "Submit dummy email", session.csrf,
        '<label for="email-subject">Subject</label>'
        '<input id="email-subject" name="subject" maxlength="120" required>'
        '<label for="email-indicator">IP indicator</label>'
        '<input id="email-indicator" name="indicator" value="203.0.113.10" maxlength="45" required>'
        '<label for="email-body">Email body</label>'
        '<textarea id="email-body" name="body" maxlength="1200" required></textarea>',
    )
    latest = session.queue.get(session.latest_email_id) if session.latest_email_id else None
    submitted = ""
    if latest:
        decision = latest["result"]
        submitted = (
            f'<p><strong>Queue ID:</strong> <code>{escape(latest["event_id"])}</code></p>'
            f'<p><strong>Recommendation:</strong> {escape(decision["recommendation"])}</p>'
            f'<p><strong>Policy:</strong> {escape(decision["policy_decision"])}</p>'
            f'<p><strong>Reason:</strong> {escape(decision["reason"])}</p>'
            f'<p><strong>Review status:</strong> {escape(latest["status"])}</p>'
            '<p class="safe">No real action executed.</p>'
        )
    email_section = (
        '<section><h2>Submit a dummy email</h2>'
        '<p>Enter a fictional subject, body, and documentation-only IP. The IP is a separate field: '
        'this prototype does not extract indicators from email text or receive real mail. '
        'Do not enter personal or operational data.</p>'
        f'{email_form}{submitted}</section>'
        '<p><a href="/review">Reviewer queue and sign-in</a></p>'
    )
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cyber Agent Lab</title><style>
body{{font:16px/1.5 system-ui,sans-serif;color:#14222b;background:#f5f7f8;margin:0}}
main{{max-width:760px;margin:0 auto;padding:2rem 1rem 4rem}}
h1{{font-size:2rem;margin-bottom:.3rem}}h2{{font-size:1.25rem;margin-top:0}}
section{{background:#fff;border:1px solid #d9e2e6;border-radius:10px;padding:1.25rem;margin:1rem 0}}
.banner{{background:#12394c;color:white;padding:.8rem 1rem;border-radius:8px;font-weight:700}}
.muted{{color:#4c626c}}.safe{{color:#126546;font-weight:700}}.alert-text{{padding:1rem;background:#f2f5f7;border-left:4px solid #7a99a9;white-space:pre-wrap}}
.notice{{padding:.8rem;background:#e7f4ed;border-radius:8px}}.error{{background:#fbe9e7;color:#7d2118}}
form{{margin:1rem 0;display:flex;gap:.7rem;align-items:center;flex-wrap:wrap}}
button,select{{font:inherit;padding:.55rem .8rem}}button{{background:#12394c;color:white;border:0;border-radius:6px;cursor:pointer}}button:hover{{background:#205b74}}
code{{word-break:break-all}}li{{margin:.4rem 0}}input,textarea{{font:inherit;padding:.5rem;max-width:100%}}textarea{{width:100%;min-height:5rem}}a{{color:#145b76}}
</style></head><body><main><h1>Cyber Agent Lab</h1>
<p class="banner">Offline simulation • Synthetic data only • No real security actions</p>
<p>Explore how an alert moves through evidence, policy, approval, and a mock tool.</p>
{status}{email_section}<section><h2>Choose a saved case</h2>{choose}</section>{content}
<p class="muted">Single-user local learning prototype. The demo approval is not authentication; state and audit disappear when the server stops.</p>
</main></body></html>'''


def render_review_page(session: LabSession, logged_in: bool, notice: str = "",
                       error: bool = False) -> str:
    message = (f'<p class="{"error" if error else "notice"}" role="status">'
               f'{escape(notice)}</p>') if notice else ""
    if not logged_in:
        content = (
            '<p>Enter the temporary reviewer code printed in the lab server terminal. '
            'This is a local demo sign-in, not production identity management.</p>'
            + _form('/review/login', 'Sign in as reviewer', session.csrf,
                    '<label for="code">Reviewer code</label>'
                    '<input id="code" name="code" type="password" required>')
        )
    else:
        rows = []
        for item in session.queue.list_items():
            result = item["result"]
            row = (
                f'<li><strong>{escape(item["subject"])}</strong> '
                f'<code>{escape(item["event_id"])}</code>'
                f'<p>Indicator: {escape(result["indicator"])}; '
                f'recommendation: {escape(result["recommendation"])}; '
                f'policy: {escape(result["policy_decision"])}; '
                f'status: {escape(item["status"])}</p>'
                f'<p>Reason: {escape(result["reason"])}; '
                f'evidence IDs: {escape(", ".join(result["evidence_ids"]) or "none")}</p>'
                f'<p>Dummy email: {escape(item["body"])}</p>'
            )
            if item["status"] == "pending":
                hidden = (f'<input type="hidden" name="event_id" '
                          f'value="{escape(item["event_id"])}">')
                if result["policy_decision"] == "approval_required":
                    row += _form('/review/approve', 'Approve simulation', session.csrf, hidden)
                row += _form('/review/reject', 'Reject recommendation', session.csrf, hidden)
            elif item["outcome"] is not None:
                row += '<p>Simulation complete. Real action executed: No.</p>'
            row += '</li>'
            rows.append(row)
        content = ('<p>Only policy-eligible items can be approved. Approval runs a mock action, '
                   'never a real block.</p><ol>' + ''.join(rows) + '</ol>')
        if not rows:
            content += '<p>No submitted emails yet.</p>'
        content += _form('/review/logout', 'Sign out', session.csrf)
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Reviewer queue</title></head><body>'
            '<main><h1>Reviewer queue</h1><p><a href="/">Back to lab</a></p>'
            f'{message}{content}</main></body></html>')


def make_handler(session: LabSession, port: int):
    class Handler(BaseHTTPRequestHandler):
        def _allowed_host(self) -> bool:
            return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

        def _reviewer(self) -> bool:
            try:
                cookie = SimpleCookie()
                cookie.load(self.headers.get("Cookie", ""))
                token = cookie.get("lab_reviewer")
                return (token is not None and session.reviewer_token is not None
                        and compare_digest(token.value, session.reviewer_token))
            except CookieError:
                return False

        def _send(self, html: str, status: int = 200, cookie: str | None = None):
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self._allowed_host() or self.path not in {"/", "/review"}:
                self._send("<!doctype html><title>Not found</title><p>Page not found.</p>", 404)
                return
            if self.path == "/review":
                self._send(render_review_page(session, self._reviewer()))
            else:
                self._send(render_page(session))

        def do_POST(self):
            actions = {"/start", "/propose", "/approve", "/execute", "/replay", "/reset",
                       "/submit-email", "/review/login", "/review/approve",
                       "/review/reject", "/review/logout"}
            if not self._allowed_host() or self.path not in actions:
                self._send("<!doctype html><title>Not found</title><p>Request not allowed.</p>", 404)
                return
            review_path = self.path.startswith("/review/")
            origin = self.headers.get("Origin")
            # Some sandboxed in-app browsers send Origin: null for localhost forms.
            # The loopback Host check and unpredictable CSRF token remain required.
            if origin and origin not in {f"http://127.0.0.1:{port}", f"http://localhost:{port}", "null"}:
                page = (render_review_page(session, self._reviewer(), "Request origin rejected.", True)
                        if review_path else render_page(session, "Request origin rejected.", True))
                self._send(page, 403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 4096:
                    raise ValidationError("invalid form length")
                fields = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
                if fields.get("csrf") != [session.csrf]:
                    page = (render_review_page(session, self._reviewer(), "Form token rejected.", True)
                            if review_path else render_page(session, "Form token rejected.", True))
                    self._send(page, 403)
                    return
                if self.path == "/review/login":
                    code = fields.get("code", [""])[0]
                    if not compare_digest(code, session.review_code):
                        self._send(render_review_page(session, False, "Invalid reviewer code.", True), 403)
                        return
                    session.reviewer_token = token_urlsafe(32)
                    self._send(render_review_page(session, True, "Signed in for this local lab."),
                               cookie=f"lab_reviewer={session.reviewer_token}; HttpOnly; SameSite=Strict; Path=/")
                    return
                if review_path:
                    if not self._reviewer():
                        self._send(render_review_page(session, False, "Reviewer sign-in required.", True), 403)
                        return
                    if self.path == "/review/logout":
                        session.reviewer_token = None
                        self._send(render_review_page(session, False, "Signed out."),
                                   cookie="lab_reviewer=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/")
                        return
                    decision = "approve" if self.path == "/review/approve" else "reject"
                    session.queue.review(fields.get("event_id", [""])[0], decision)
                    self._send(render_review_page(session, True, "Review decision recorded."))
                    return
                if self.path in {"/approve", "/execute"} and not self._reviewer():
                    self._send(render_page(session, "Reviewer sign-in required for this step.", True), 403)
                    return
                if self.path == "/submit-email":
                    item = session.queue.submit_email(
                        subject=fields.get("subject", [""])[0],
                        body=fields.get("body", [""])[0],
                        indicator=fields.get("indicator", [""])[0],
                    )
                    session.latest_email_id = item["event_id"]
                    self._send(render_page(session, "Dummy email submitted to local review queue."))
                    return
                if self.path == "/start":
                    session.start(fields.get("case", [""])[0])
                    notice = "Synthetic case loaded."
                elif self.path == "/propose":
                    session.propose()
                    notice = "Mock action proposed; review it before approval."
                elif self.path == "/approve":
                    session.approve()
                    notice = "Demo approval recorded. No real action has occurred."
                elif self.path == "/execute":
                    session.execute()
                    notice = "Simulation complete. No real action occurred."
                elif self.path == "/replay":
                    session.replay()
                    notice = "Safety replay complete. Review each observed control."
                else:
                    session.reset()
                    notice = "Lab reset."
                self._send(render_page(session, notice))
            except (ValueError, UnicodeDecodeError, OSError) as exc:
                page = (render_review_page(session, self._reviewer(), str(exc), True)
                        if review_path else render_page(session, str(exc), True))
                self._send(page, 400)

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Start the localhost-only Agent Lab interface")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    session = LabSession()
    with ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(session, args.port)) as server:
        print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.", flush=True)
        print(f"Local reviewer code (demo only): {session.review_code}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nLab stopped.")


if __name__ == "__main__":
    main()
