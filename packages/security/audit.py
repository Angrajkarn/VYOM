"""Audit Logger - Immutable audit logging for compliance."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, TextIO

from .guard import SecurityPolicy


class AuditLevel(Enum):
    """Audit log levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class AuditEvent:
    """Immutable audit event record."""
    id: str
    timestamp: float
    level: AuditLevel
    event: str
    user_id: str
    details: Dict[str, Any]
    source_ip: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None
    correlation_id: Optional[str] = None

    def to_json(self) -> str:
        """Serialize to JSON for storage."""
        return json.dumps({
            "id": self.id,
            "timestamp": self.timestamp,
            "timestamp_iso": datetime.fromtimestamp(self.timestamp).isoformat(),
            "level": self.level.value,
            "event": self.event,
            "user_id": self.user_id,
            "details": self.details,
            "source_ip": self.source_ip,
            "user_agent": self.user_agent,
            "session_id": self.session_id,
            "correlation_id": self.correlation_id,
        }, separators=(',', ':'))

    @classmethod
    def from_json(cls, json_str: str) -> "AuditEvent":
        """Deserialize from JSON."""
        data = json.loads(json_str)
        return cls(
            id=data["id"],
            timestamp=data["timestamp"],
            level=AuditLevel(data["level"]),
            event=data["event"],
            user_id=data["user_id"],
            details=data["details"],
            source_ip=data.get("source_ip"),
            user_agent=data.get("user_agent"),
            session_id=data.get("session_id"),
            correlation_id=data.get("correlation_id"),
        )


class AuditLogger:
    """Immutable audit logger with tamper-evident storage."""

    def __init__(self, policy: Optional[SecurityPolicy] = None):
        self.policy = policy or SecurityPolicy()
        self._log_file: Optional[TextIO] = None
        self._log_path = Path(self.policy.audit_log_path)
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        self._buffer: List[AuditEvent] = []
        self._buffer_size = 100
        self._flush_interval = 5  # seconds
        self._running = False
        self._lock = asyncio.Lock()
        self._hash_chain: List[str] = []  # For tamper evidence

    async def start(self):
        """Start the audit logger."""
        self._log_file = open(self._log_path, "a", buffering=1)
        self._running = True
        asyncio.create_task(self._flush_loop())

    async def stop(self):
        """Stop the audit logger and flush buffers."""
        self._running = False
        await self._flush()
        if self._log_file:
            self._log_file.close()

    async def log(
        self,
        level: str,
        event: str,
        user_id: str = "system",
        details: Optional[Dict[str, Any]] = None,
        source_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        session_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ):
        """Log an audit event."""
        level_enum = AuditLevel(level.upper())

        event = AuditEvent(
            id=self._generate_id(),
            timestamp=time.time(),
            level=level_enum,
            event=event,
            user_id=user_id,
            details=details or {},
            source_ip=source_ip,
            user_agent=user_agent,
            session_id=session_id,
            correlation_id=correlation_id,
        )

        # Add to buffer
        async with self._lock:
            self._buffer.append(event)

            # Flush if buffer full or critical level
            if len(self._buffer) >= self._buffer_size or level_enum in (AuditLevel.ERROR, AuditLevel.CRITICAL):
                await self._flush()

    async def _flush(self):
        """Flush buffer to disk with hash chaining."""
        if not self._buffer or not self._log_file:
            return

        async with self._lock:
            for event in self._buffer:
                # Compute hash chain for tamper evidence
                prev_hash = self._hash_chain[-1] if self._hash_chain else "0" * 64
                event_json = event.to_json()
                event_hash = hashlib.sha256((prev_hash + event_json).encode()).hexdigest()
                self._hash_chain.append(event_hash)

                # Write to file
                self._log_file.write(event_json + "\n")

            self._log_file.flush()
            self._buffer.clear()

            # Periodically persist hash chain
            if len(self._hash_chain) % 1000 == 0:
                await self._persist_hash_chain()

    async def _flush_loop(self):
        """Periodic flush loop."""
        while self._running:
            await asyncio.sleep(self._flush_interval)
            await self._flush()

    def _generate_id(self) -> str:
        """Generate unique event ID."""
        return hashlib.sha256(f"{time.time()}{os.urandom(16).hex()}".encode()).hexdigest()[:16]

    async def _persist_hash_chain(self):
        """Persist hash chain to separate file for verification."""
        hash_file = self._log_path.with_suffix(".hashchain")
        try:
            with open(hash_file, "w") as f:
                json.dump(self._hash_chain, f)
        except Exception as e:
            logger.error(f"Failed to persist hash chain: {e}")

    async def verify_integrity(self) -> bool:
        """Verify audit log integrity using hash chain."""
        if not self._log_path.exists():
            return True

        try:
            hash_file = self._log_path.with_suffix(".hashchain")
            if not hash_file.exists():
                return False

            with open(hash_file, "r") as f:
                stored_chain = json.load(f)

            if stored_chain != self._hash_chain:
                return False

            # Verify each event
            prev_hash = "0" * 64
            with open(self._log_path, "r") as f:
                for i, line in enumerate(f):
                    if i >= len(self._hash_chain):
                        break
                    event_hash = hashlib.sha256((prev_hash + line.strip()).encode()).hexdigest()
                    if event_hash != self._hash_chain[i]:
                        return False
                    prev_hash = self._hash_chain[i]

            return True
        except Exception as e:
            logger.error(f"Integrity verification failed: {e}")
            return False

    async def query(
        self,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        level: Optional[AuditLevel] = None,
        event: Optional[str] = None,
        user_id: Optional[str] = None,
        limit: int = 1000,
    ) -> List[AuditEvent]:
        """Query audit logs with filters."""
        events = []

        try:
            with open(self._log_path, "r") as f:
                for line in f:
                    try:
                        event = AuditEvent.from_json(line.strip())
                    except Exception:
                        continue

                    # Apply filters
                    if start_time and event.timestamp < start_time:
                        continue
                    if end_time and event.timestamp > end_time:
                        continue
                    if level and event.level != level:
                        continue
                    if event and event.event != event:
                        continue
                    if user_id and event.user_id != user_id:
                        continue

                    events.append(event)
                    if len(events) >= limit:
                        break
        except Exception as e:
            logger.error(f"Audit query failed: {e}")

        return events

    async def export(self, output_path: str, format: str = "jsonl") -> int:
        """Export audit logs to file."""
        count = 0
        try:
            with open(self._log_path, "r") as infile, open(output_path, "w") as outfile:
                for line in infile:
                    outfile.write(line)
                    count += 1
        except Exception as e:
            logger.error(f"Audit export failed: {e}")

        return count


async def create_audit_logger(policy: Optional[SecurityPolicy] = None) -> AuditLogger:
    """Factory function to create audit logger."""
    logger = AuditLogger(policy)
    await logger.start()
    return logger