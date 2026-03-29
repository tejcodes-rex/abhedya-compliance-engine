"""Tamper-evident audit trail for ABHEDYA compliance system.

Implements SHA-256 chain hashing for integrity verification,
meeting RBI audit trail requirements.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime
from typing import Optional


class AuditEntry:
    """Single entry in the audit trail."""

    __slots__ = (
        "id", "correlation_id", "timestamp", "event_type",
        "agent", "action", "details", "previous_hash", "hash",
    )

    def __init__(
        self,
        event_type: str,
        agent: str,
        action: str,
        details: dict,
        correlation_id: str = "",
        previous_hash: str = "",
    ):
        self.id = str(uuid.uuid4())
        self.correlation_id = correlation_id
        self.timestamp = datetime.now().isoformat()
        self.event_type = event_type
        self.agent = agent
        self.action = action
        self.details = details
        self.previous_hash = previous_hash
        self.hash = self._compute_hash()

    def _compute_hash(self) -> str:
        payload = (
            f"{self.id}|{self.correlation_id}|{self.timestamp}|"
            f"{self.event_type}|{self.agent}|{self.action}|"
            f"{json.dumps(self.details, sort_keys=True)}|{self.previous_hash}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "correlation_id": self.correlation_id,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "agent": self.agent,
            "action": self.action,
            "details": self.details,
            "previous_hash": self.previous_hash,
            "hash": self.hash,
        }


class AuditTrail:
    """Tamper-evident audit trail with SHA-256 chain hashing."""

    def __init__(self):
        self.entries: list[AuditEntry] = []
        self.correlation_id = str(uuid.uuid4())

    def log(
        self,
        event_type: str,
        agent: str,
        action: str,
        details: Optional[dict] = None,
    ) -> AuditEntry:
        """Add an entry to the audit trail."""
        previous_hash = self.entries[-1].hash if self.entries else "GENESIS"
        entry = AuditEntry(
            event_type=event_type,
            agent=agent,
            action=action,
            details=details or {},
            correlation_id=self.correlation_id,
            previous_hash=previous_hash,
        )
        self.entries.append(entry)
        return entry

    def verify_integrity(self) -> dict:
        """Verify the full chain integrity. Returns verification result."""
        if not self.entries:
            return {"intact": True, "entries_checked": 0, "errors": []}

        errors = []
        for i, entry in enumerate(self.entries):
            # Verify hash
            expected_hash = entry._compute_hash()
            if entry.hash != expected_hash:
                errors.append(
                    f"Entry {i} ({entry.id}): hash mismatch "
                    f"(expected={expected_hash[:16]}..., got={entry.hash[:16]}...)"
                )

            # Verify chain link
            if i == 0:
                if entry.previous_hash != "GENESIS":
                    errors.append(f"Entry 0: expected GENESIS previous_hash")
            else:
                if entry.previous_hash != self.entries[i - 1].hash:
                    errors.append(
                        f"Entry {i} ({entry.id}): chain break — "
                        f"previous_hash does not match entry {i-1}"
                    )

        return {
            "intact": len(errors) == 0,
            "entries_checked": len(self.entries),
            "errors": errors,
        }

    def to_list(self) -> list[dict]:
        """Serialize the full audit trail."""
        return [e.to_dict() for e in self.entries]
