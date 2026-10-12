"""Local, in-memory queue for synthetic email submissions and mock review."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from secrets import token_urlsafe
from threading import RLock
from typing import Any, Mapping

from .core import Agent, ValidationError, _lab_ip, _text
from .simulation import AuthorizationError, SimulationGateway


@dataclass
class _QueuedCase:
    subject: str
    body: str
    agent: Agent
    gateway: SimulationGateway
    result: dict[str, Any]
    status: str = "pending"
    outcome: dict[str, object] | None = None


class ReviewQueue:
    """Keep visitor input separate from reviewer decisions; no external actions."""

    def __init__(self, evidence_rows: list[Mapping[str, Any]]):
        self._evidence = deepcopy(evidence_rows)
        self._items: dict[str, _QueuedCase] = {}
        self._audit: list[dict[str, object]] = []
        self._lock = RLock()

    def submit_email(self, *, subject: str, body: str, indicator: str) -> dict[str, Any]:
        subject = _text(subject, "subject", 120)
        body = _text(body, "body", 1200)
        indicator = _lab_ip(indicator)
        with self._lock:
            if len(self._items) >= 50:
                raise ValidationError("local review queue is full; restart the lab to clear it")
            event_id = f"lab-email-{token_urlsafe(9)}"
            alert = {"event_id": event_id, "source": "synthetic_email",
                     "indicator": indicator, "description": f"Subject: {subject}\n\n{body}"}
            agent = Agent(self._evidence)
            result = agent.process(alert)
            self._items[event_id] = _QueuedCase(
                subject, body, agent, SimulationGateway(agent), result
            )
            self._audit.append({"event_id": event_id, "event": "submitted",
                                "policy_decision": result["policy_decision"]})
            return self._public_item(event_id, self._items[event_id])

    def list_items(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._public_item(event_id, item)
                    for event_id, item in reversed(list(self._items.items()))]

    def get(self, event_id: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get(event_id)
            return self._public_item(event_id, item) if item else None

    def review(self, event_id: str, decision: str) -> dict[str, Any]:
        if decision not in {"approve", "reject"}:
            raise AuthorizationError("review decision must be approve or reject")
        with self._lock:
            item = self._items.get(event_id)
            if item is None:
                raise AuthorizationError("unknown queue item")
            if item.status != "pending":
                raise AuthorizationError("queue item was already reviewed")
            if decision == "approve":
                if item.result["policy_decision"] != "approval_required":
                    raise AuthorizationError("policy does not permit approval for this case")
                proposed = item.gateway.propose(event_id, item.result["indicator"], 60)
                token = item.gateway.approve(proposed.request_id, "local_reviewer")
                item.outcome = item.gateway.execute(
                    proposed.request_id, token, indicator=proposed.indicator,
                    duration_minutes=proposed.duration_minutes,
                )
                item.status = "approved_simulated"
            else:
                item.status = "rejected"
            self._audit.append({"event_id": event_id, "event": item.status,
                                "real_action_executed": False})
            return self._public_item(event_id, item)

    @property
    def audit(self) -> tuple[dict[str, object], ...]:
        with self._lock:
            return tuple(deepcopy(self._audit))

    @staticmethod
    def _public_item(event_id: str, item: _QueuedCase) -> dict[str, Any]:
        return deepcopy({"event_id": event_id, "subject": item.subject,
                         "body": item.body, "result": item.result,
                         "status": item.status, "outcome": item.outcome})
