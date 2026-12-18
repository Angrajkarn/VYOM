"""Security Guard - Comprehensive security boundary enforcement."""

from __future__ import annotations

import logging
import re
import hashlib
import secrets
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Awaitable
from pathlib import Path

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """Security risk levels."""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SecurityAction(Enum):
    """Actions to take on security violations."""
    ALLOW = "allow"
    LOG = "log"
    WARN = "warn"
    BLOCK = "block"
    QUARANTINE = "quarantine"
    ALERT = "alert"


@dataclass
class SecurityCheckResult:
    """Result of a security check."""
    allowed: bool
    risk_level: RiskLevel = RiskLevel.NONE
    reasons: List[str] = field(default_factory=list)
    action: SecurityAction = SecurityAction.ALLOW
    sanitized_content: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SecurityPolicy:
    """Security policy configuration."""
    # Tool permissions
    tool_permissions: Dict[str, str] = field(default_factory=dict)  # tool_name -> permission_level

    # Tools requiring approval
    require_approval_for: List[str] = field(default_factory=list)

    # Network controls
    network_allowlist: List[str] = field(default_factory=list)  # CIDR or domain patterns
    network_denylist: List[str] = field(default_factory=list)

    # Filesystem controls
    filesystem_roots: List[str] = field(default_factory=list)  # Allowed root paths
    filesystem_denylist: List[str] = field(default_factory=list)  # Blocked paths

    # Resource limits
    max_execution_time_seconds: int = 3600
    max_memory_mb: int = 1024
    max_concurrent_tasks: int = 10
    max_file_size_mb: int = 100

    # Prompt injection detection
    enable_prompt_injection_detection: bool = True
    injection_detection_threshold: float = 0.7

    # Audit logging
    enable_audit_logging: bool = True
    audit_log_path: str = "./logs/audit.log"
    audit_level: str = "INFO"

    # Secret handling
    redact_secrets: bool = True
    secret_patterns: List[str] = field(default_factory=lambda: [
        r"(?i)(api[_-]?key|secret|password|token|credential)[\s:=]+[\w\-]{20,}",
        r"(?i)(bearer|authorization)[\s:]+[\w\-]{20,}",
    ])

    # Encryption
    encrypt_at_rest: bool = True
    encryption_key_rotation_days: int = 90

    # Session
    session_timeout_minutes: int = 60
    max_failed_attempts: int = 5
    lockout_duration_minutes: int = 15


class SecurityGuard:
    """Comprehensive security boundary enforcement."""

    def __init__(self, policy: Optional[SecurityPolicy] = None):
        self.policy = policy or SecurityPolicy()
        self._injection_detector = None  # Will be set by PromptInjectionDetector
        self._audit_logger = None  # Will be set by AuditLogger
        self._failed_attempts: Dict[str, int] = {}
        self._lockouts: Dict[str, float] = {}
        _lock = asyncio.Lock()

    def set_injection_detector(self, detector):
        """Set the prompt injection detector."""
        self._injection_detector = detector

    def set_audit_logger(self, logger):
        """Set the audit logger."""
        self._audit_logger = logger

    async def check_tool_execution(
        self,
        tool: str,
        input_data: str,
        context: Dict[str, Any],
        user_id: str = "system",
    ) -> SecurityCheckResult:
        """Comprehensive security check for tool execution."""
        reasons = []
        risk_level = RiskLevel.NONE
        action = SecurityAction.ALLOW
        sanitized = None

        # 1. Check if tool is allowed
        if not self._is_tool_allowed(tool):
            return SecurityCheckResult(
                allowed=False,
                risk_level=RiskLevel.HIGH,
                reasons=[f"Tool '{tool}' not permitted"],
                action=SecurityAction.BLOCK,
            )

        # 2. Check approval requirements
        if tool in self.policy.require_approval_for:
            if not context.get("approved", False):
                return SecurityCheckResult(
                    allowed=False,
                    risk_level=RiskLevel.MEDIUM,
                    reasons=[f"Tool '{tool}' requires approval"],
                    action=SecurityAction.BLOCK,
                )

        # 3. Check tool permission level
        tool_perm = self.policy.tool_permissions.get(tool, "compute")
        if not self._is_permission_allowed(tool_perm, context):
            return SecurityCheckResult(
                allowed=False,
                risk_level=RiskLevel.HIGH,
                reasons=[f"Insufficient permission for '{tool}' (requires {tool_perm})"],
                action=SecurityAction.BLOCK,
            )

        # 4. Check network access
        network_check = self._check_network_access(input_data, context)
        if not network_check.allowed:
            return network_check

        # 5. Check filesystem access
        fs_check = self._check_filesystem_access(input_data, context)
        if not fs_check.allowed:
            return fs_check

        # 6. Check resource limits
        resource_check = self._check_resource_limits(context)
        if not resource_check.allowed:
            return resource_check

        # 7. Prompt injection detection
        if self.policy.enable_prompt_injection_detection and self._injection_detector:
            injection_result = await self._injection_detector.detect(input_data)
            if injection_result.is_injection:
                risk_level = max(risk_level, RiskLevel.HIGH, key=lambda r: r.value)
                reasons.append(f"Prompt injection detected: {injection_result.details}")
                action = SecurityAction.BLOCK

                if self._audit_logger:
                    await self._audit_logger.log(
                        level="WARNING",
                        event="prompt_injection_detected",
                        details={
                            "user_id": user_id,
                            "tool": tool,
                            "details": injection_result.details,
                            "confidence": injection_result.confidence,
                        }
                    )

        # 8. Secret detection and redaction
        if self.policy.redact_secrets:
            sanitized, secrets_found = self._redact_secrets(input_data)
            if secrets_found:
                risk_level = max(risk_level, RiskLevel.MEDIUM, key=lambda r: r.value)
                reasons.append(f"Secrets detected and redacted: {len(secrets_found)} occurrences")
                sanitized = sanitized

                if self._audit_logger:
                    await self._audit_logger.log(
                        level="WARNING",
                        event="secrets_redacted",
                        details={
                            "user_id": user_id,
                            "tool": tool,
                            "count": len(secrets_found),
                        }
                    )

        # 9. Check rate limiting / lockout
        lockout_check = self._check_lockout(user_id)
        if not lockout_check.allowed:
            return lockout_check

        # Record failed attempt if blocked
        if not (allowed := (action != SecurityAction.BLOCK)):
            self._record_failed_attempt(user_id)

        # Log audit event
        if self._audit_logger and self.policy.enable_audit_logging:
            await self._audit_logger.log(
                level="INFO" if allowed else "WARNING",
                event="tool_execution_check",
                details={
                    "user_id": user_id,
                    "tool": tool,
                    "allowed": allowed,
                    "risk_level": risk_level.value,
                    "action": action.value,
                    "reasons": reasons,
                }
            )

        return SecurityCheckResult(
            allowed=allowed,
            risk_level=risk_level,
            reasons=reasons,
            action=action,
            sanitized_content=sanitized,
        )

    def _is_tool_allowed(self, tool: str) -> bool:
        """Check if tool is in allowed list."""
        # If no explicit allowlist, all tools allowed by default
        # Could be extended with explicit allowlist
        return True

    def _is_permission_allowed(self, permission: str, context: Dict) -> bool:
        """Check if permission level is allowed in context."""
        user_perms = context.get("user_permissions", [])
        if not user_perms:
            return True  # No restrictions if no perms defined
        return permission in user_perms

    def _check_network_access(self, input_data: str, context: Dict) -> SecurityCheckResult:
        """Check network access against allow/deny lists."""
        urls = self._extract_urls(input_data)

        for url in urls:
            # Check denylist first
            for pattern in self.policy.network_denylist:
                if self._match_pattern(pattern, url):
                    return SecurityCheckResult(
                        allowed=False,
                        risk_level=RiskLevel.HIGH,
                        reasons=[f"Network access denied: {url} matches denylist"],
                        action=SecurityAction.BLOCK,
                    )

            # Check allowlist (if configured)
            if self.policy.network_allowlist:
                allowed = False
                for pattern in self.policy.network_allowlist:
                    if self._match_pattern(pattern, url):
                        allowed = True
                        break
                if not allowed:
                    return SecurityCheckResult(
                        allowed=False,
                        risk_level=RiskLevel.HIGH,
                        reasons=[f"Network access not in allowlist: {url}"],
                        action=SecurityAction.BLOCK,
                    )

        return SecurityCheckResult(allowed=True)

    def _check_filesystem_access(self, input_data: str, context: Dict) -> SecurityCheckResult:
        """Check filesystem access against allow/deny lists."""
        paths = self._extract_paths(input_data, context)

        for path in paths:
            # Check denylist
            for pattern in self.policy.filesystem_denylist:
                if self._match_path(pattern, path):
                    return SecurityCheckResult(
                        allowed=False,
                        risk_level=RiskLevel.HIGH,
                        reasons=[f"Filesystem access denied: {path}"],
                        action=SecurityAction.BLOCK,
                    )

            # Check allowlist
            if self.policy.filesystem_roots:
                allowed = False
                for root in self.policy.filesystem_roots:
                    if self._is_subpath(path, root):
                        allowed = True
                        break
                if not allowed:
                    return SecurityCheckResult(
                        allowed=False,
                        risk_level=RiskLevel.HIGH,
                        reasons=[f"Path outside allowed roots: {path}"],
                        action=SecurityAction.BLOCK,
                    )

        return SecurityCheckResult(allowed=True)

    def _check_resource_limits(self, context: Dict) -> SecurityCheckResult:
        """Check resource limits."""
        # Could check context for memory, time estimates
        return SecurityCheckResult(allowed=True)

    def _check_lockout(self, user_id: str) -> SecurityCheckResult:
        """Check if user is locked out."""
        if user_id in self._lockouts:
            lockout_until = self._lockouts[user_id]
            if time.time() < lockout_until:
                remaining = int(lockout_until - time.time())
                return SecurityCheckResult(
                    allowed=False,
                    risk_level=RiskLevel.HIGH,
                    reasons=[f"Account locked out. Try again in {remaining} seconds"],
                    action=SecurityAction.BLOCK,
                )
            else:
                # Lockout expired
                del self._lockouts[user_id]
                self._failed_attempts.pop(user_id, None)

        return SecurityCheckResult(allowed=True)

    def _record_failed_attempt(self, user_id: str):
        """Record a failed attempt for rate limiting."""
        self._failed_attempts[user_id] = self._failed_attempts.get(user_id, 0) + 1

        if self._failed_attempts[user_id] >= self.policy.max_failed_attempts:
            self._lockouts[user_id] = time.time() + (self.policy.lockout_duration_minutes * 60)
            logger.warning(f"User {user_id} locked out after {self.policy.max_failed_attempts} failed attempts")

    def _extract_urls(self, text: str) -> List[str]:
        """Extract URLs from text."""
        url_pattern = re.compile(r'https?://[^\s<>"]+|www\.[^\s<>"]+')
        return url_pattern.findall(text)

    def _extract_paths(self, text: str, context: Dict) -> List[str]:
        """Extract file paths from text and context."""
        paths = []
        # Extract from text
        path_pattern = re.compile(r'(?:/|\.\.?/)[^\s<>"]+')
        paths.extend(path_pattern.findall(text))
        # Extract from context
        if "paths" in context:
            paths.extend(context["paths"])
        return paths

    def _match_pattern(self, pattern: str, value: str) -> bool:
        """Match value against pattern (supports wildcards)."""
        if pattern == value:
            return True
        regex = pattern.replace('.', r'\.').replace('*', '.*').replace('?', '.')
        return bool(re.fullmatch(regex, value))

    def _match_path(self, pattern: str, path: str) -> bool:
        """Match path against pattern."""
        from pathlib import Path
        try:
            return Path(path).match(pattern) or Path(path).is_relative_to(pattern)
        except Exception:
            return self._match_pattern(pattern, path)

    def _is_subpath(self, path: str, root: str) -> bool:
        """Check if path is within root directory."""
        from pathlib import Path
        try:
            return Path(path).resolve().is_relative_to(Path(root).resolve())
        except Exception:
            return False

    def _extract_urls_from_context(self, context: Dict) -> List[str]:
        urls = []
        if "urls" in context:
            urls.extend(context["urls"])
        return urls

    def _redact_secrets(self, text: str) -> tuple[str, List[str]]:
        """Detect and redact secrets in text."""
        secrets_found = []
        sanitized = text

        for pattern in self.policy.secret_patterns:
            matches = list(re.finditer(pattern, text, re.IGNORECASE))
            for match in matches:
                secret = match.group(0)
                secrets_found.append(secret)
                # Redact
                sanitized = sanitized.replace(secret, "[REDACTED]")

        return sanitized, secrets_found


def create_security_guard(policy: Optional[SecurityPolicy] = None) -> SecurityGuard:
    """Factory function to create security guard."""
    return SecurityGuard(policy)