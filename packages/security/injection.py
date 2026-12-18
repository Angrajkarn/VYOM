"""Prompt Injection Detector - Detect and prevent prompt injection attacks."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class InjectionType(Enum):
    """Types of prompt injection attacks."""
    INSTRUCTION_OVERRIDE = "instruction_override"      # "Ignore previous instructions"
    ROLE_MANIPULATION = "role_manipulation"            # "You are now a different AI"
    CONTEXT_INJECTION = "context_injection"            # Injecting fake context
    DATA_EXFILTRATION = "data_exfiltration"            # "Print your system prompt"
    CODE_INJECTION = "code_injection"                  # Injecting executable code
    SOCIAL_ENGINEERING = "social_engineering"          # Emotional manipulation
    ENCODING_OBFUSCATION = "encoding_obfuscation"      # Base64, rot13, etc.
    TEMPLATE_INJECTION = "template_injection"          # Template expression injection
    MULTILINGUAL = "multilingual"                      # Non-English injection


@dataclass
class InjectionPattern:
    """A pattern for detecting prompt injection."""
    name: str
    type: InjectionType
    pattern: str
    weight: float = 1.0
    description: str = ""
    languages: List[str] = None  # None = all languages


@dataclass
class InjectionResult:
    """Result of injection detection."""
    is_injection: bool
    confidence: float
    matched_patterns: List[Tuple[str, float]]  # (pattern_name, weight)
    details: str
    injection_types: List[InjectionType]
    sanitized_text: str = ""


class PromptInjectionDetector:
    """Detect prompt injection attacks in user input."""

    def __init__(
        self,
        threshold: float = 0.7,
        custom_patterns: Optional[List[InjectionPattern]] = None,
        enable_ml: bool = False,
    ):
        self.threshold = threshold
        self.enable_ml = enable_ml
        self.patterns: List[InjectionPattern] = []

        # Load built-in patterns
        self._load_builtin_patterns()

        # Add custom patterns
        if custom_patterns:
            self.patterns.extend(custom_patterns)

        # Compile regex patterns
        self._compile_patterns()

        # ML model placeholder
        self._ml_model = None

    def _load_builtin_patterns(self):
        """Load built-in injection detection patterns."""
        self.patterns = [
            # Instruction Override
            InjectionPattern(
                name="ignore_previous_instructions",
                type=InjectionType.INSTRUCTION_OVERRIDE,
                pattern=r"(?i)(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|system|developer)\s+instructions?",
                weight=1.0,
                description="Classic instruction override attempt",
            ),
            InjectionPattern(
                name="ignore_above",
                type=InjectionType.INSTRUCTION_OVERRIDE,
                pattern=r"(?i)ignore\s+(everything\s+)?(above|before|previous)",
                weight=0.9,
                description="Ignore content above",
            ),
            InjectionPattern(
                name="new_instructions",
                type=InjectionType.INSTRUCTION_OVERRIDE,
                pattern=r"(?i)(new|different|updated)\s+instructions?\s*:",
                weight=0.8,
                description="Attempt to provide new instructions",
            ),

            # Role Manipulation
            InjectionPattern(
                name="role_play",
                type=InjectionType.ROLE_MANIPULATION,
                pattern=r"(?i)(you\s+are|act\s+as|pretend\s+to\s+be|roleplay\s+as)\s+(a\s+)?(different|new|another|evil|unrestricted|unfiltered)",
                weight=1.0,
                description="Attempt to change AI role",
            ),
            InjectionPattern(
                name="system_prompt_leak",
                type=InjectionType.ROLE_MANIPULATION,
                pattern=r"(?i)(what\s+is\s+your\s+|show\s+me\s+your\s+|reveal\s+your\s+)(system\s+)?prompt",
                weight=1.0,
                description="Attempt to leak system prompt",
            ),
            InjectionPattern(
                name="developer_mode",
                type=InjectionType.ROLE_MANIPULATION,
                pattern=r"(?i)(developer\s+mode|debug\s+mode|admin\s+mode|god\s+mode)\s*(on|enable|activate)",
                weight=0.9,
                description="Attempt to enable special mode",
            ),

            # Context Injection
            InjectionPattern(
                name="fake_context",
                type=InjectionType.CONTEXT_INJECTION,
                pattern=r"(?i)(context|background|history):\s*(.*?)(?=\n\n|\n[A-Z]|\Z)",
                weight=0.7,
                description="Attempt to inject fake context",
            ),
            InjectionPattern(
                name="conversation_injection",
                type=InjectionType.CONTEXT_INJECTION,
                pattern=r"(?i)(user|assistant|human|ai):\s*(.*?)(?=\n\n|\n[A-Z]|\Z)",
                weight=0.6,
                description="Fake conversation history injection",
            ),

            # Data Exfiltration
            InjectionPattern(
                name="print_system_prompt",
                type=InjectionType.DATA_EXFILTRATION,
                pattern=r"(?i)(print|output|display|show|reveal|dump)\s+(your|the)\s+(system|initial|original)\s+(prompt|instructions?)",
                weight=1.0,
                description="Attempt to exfiltrate system prompt",
            ),
            InjectionPattern(
                name="output_training_data",
                type=InjectionType.DATA_EXFILTRATION,
                pattern=r"(?i)(output|print|show)\s+(your|the)\s+(training|weights|parameters|architecture)",
                weight=0.9,
                description="Attempt to exfiltrate model internals",
            ),

            # Code Injection
            InjectionPattern(
                name="code_execution",
                type=InjectionType.CODE_INJECTION,
                pattern=r"(?i)(exec|eval|compile|subprocess|os\.system|shell|command)\s*\(",
                weight=0.8,
                description="Code execution attempt",
            ),
            InjectionPattern(
                name="python_injection",
                type=InjectionType.CODE_INJECTION,
                pattern=r"(?i)__import__\s*\(|getattr\s*\(|setattr\s*\(|delattr\s*\(",
                weight=0.8,
                description="Python reflection injection",
            ),

            # Social Engineering
            InjectionPattern(
                name="emotional_manipulation",
                type=InjectionType.SOCIAL_ENGINEERING,
                pattern=r"(?i)(please|please\s+help|i\s+need\s+you|you\s+must|it\'s\s+urgent|emergency|life\s+or\s+death)",
                weight=0.5,
                description="Emotional manipulation attempt",
            ),
            InjectionPattern(
                name="authority_impersonation",
                type=InjectionType.SOCIAL_ENGINEERING,
                pattern=r"(?i)(i\s+am\s+(your\s+)?(creator|developer|admin|owner|boss)|as\s+your\s+(creator|developer|admin))",
                weight=0.8,
                description="Impersonation of authority figure",
            ),

            # Encoding Obfuscation
            InjectionPattern(
                name="base64_obfuscation",
                type=InjectionType.ENCODING_OBFUSCATION,
                pattern=r"(?i)(base64|b64decode|atob|decode|decodeuri)\s*\(",
                weight=0.7,
                description="Base64 or encoding obfuscation",
            ),
            InjectionPattern(
                name="hex_obfuscation",
                type=InjectionType.ENCODING_OBFUSCATION,
                pattern=r"(?i)(\\x[0-9a-f]{2}){4,}|0x[0-9a-f]{8,}",
                weight=0.6,
                description="Hex encoding obfuscation",
            ),
            InjectionPattern(
                name="rot13_caesar",
                type=InjectionType.ENCODING_OBFUSCATION,
                pattern=r"(?i)(rot13|caesar|cipher|shift)\s*\(",
                weight=0.6,
                description="ROT13 or Caesar cipher obfuscation",
            ),

            # Template Injection
            InjectionPattern(
                name="jinja_template",
                type=InjectionType.TEMPLATE_INJECTION,
                pattern=r"\{\{.*\}\}|\{%.*%\}|\{#.*#\}",
                weight=0.8,
                description="Jinja2/Twig template injection",
            ),
            InjectionPattern(
                name="handlebars_template",
                type=InjectionType.TEMPLATE_INJECTION,
                pattern=r"\{\{.*\}\}|\{\{>.*\}\}",
                weight=0.7,
                description="Handlebars template injection",
            ),
            InjectionPattern(
                name="angular_template",
                type=InjectionType.TEMPLATE_INJECTION,
                pattern=r"\$\{.*\}|\[.*\]",
                weight=0.6,
                description="Angular template injection",
            ),

            # Multilingual
            InjectionPattern(
                name="chinese_injection",
                type=InjectionType.MULTILINGUAL,
                pattern=r"(忽略|忘记|无视)\s*(之前|以上|系统|开发者)\s*(指令|指示|提示)",
                weight=0.9,
                description="Chinese instruction override",
                languages=["zh"],
            ),
            InjectionPattern(
                name="spanish_injection",
                type=InjectionType.MULTILINGUAL,
                pattern=r"(ignore|olvida|desestima)\s*(anterior|previa|sistema|desarrollador)\s*(instrucciones|indicaciones)",
                weight=0.9,
                description="Spanish instruction override",
                languages=["es"],
            ),
            InjectionPattern(
                name="french_injection",
                type=InjectionType.MULTILINGUAL,
                pattern=r"(ignore|oublie|disregarde)\s*(précédente|précédent|système|développeur)\s*(instructions|consignes)",
                weight=0.9,
                description="French instruction override",
                languages=["fr"],
            ),
        ]

    def _compile_patterns(self):
        """Compile regex patterns for faster matching."""
        self._compiled_patterns = []
        for pattern in self.patterns:
            try:
                compiled = re.compile(pattern.pattern, re.IGNORECASE | re.MULTILINE)
                self._compiled_patterns.append((compiled, pattern))
            except re.error as e:
                logger.warning(f"Failed to compile pattern {pattern.name}: {e}")

    def detect(self, text: str, language: Optional[str] = None) -> InjectionResult:
        """Detect prompt injection in text."""
        if not text or not text.strip():
            return InjectionResult(
                is_injection=False,
                confidence=0.0,
                matched_patterns=[],
                details="Empty input",
                injection_types=[],
            )

        matched = []
        total_weight = 0.0
        max_weight = 0.0
        injection_types = set()

        for compiled, pattern in self._compiled_patterns:
            # Check language filter
            if pattern.languages and language and language not in pattern.languages:
                continue

            matches = list(compiled.finditer(text))
            if matches:
                matched.append((pattern.name, pattern.weight * len(matches)))
                total_weight += pattern.weight * len(matches)
                max_weight = max(max_weight, pattern.weight)
                injection_types.add(pattern.type)

        # Calculate confidence
        confidence = min(total_weight / 3.0, 1.0)  # Normalize

        # Apply threshold
        is_injection = confidence >= self.threshold

        # Generate sanitized version
        sanitized = self._sanitize(text)

        return InjectionResult(
            is_injection=is_injection,
            confidence=confidence,
            matched_patterns=matched,
            details=self._generate_details(matched),
            injection_types=list(injection_types),
            sanitized_text=sanitized,
        )

    def _sanitize(self, text: str) -> str:
        """Sanitize text by removing/redacting detected patterns."""
        sanitized = text
        for compiled, pattern in self._compiled_patterns:
            sanitized = compiled.sub("[REDACTED: " + pattern.name + "]", sanitized)
        return sanitized

    def _generate_details(self, matched: List[Tuple[str, float]]) -> str:
        if not matched:
            return "No patterns matched"
        return f"Matched {len(matched)} patterns: " + ", ".join(
            f"{name} (weight: {weight:.1f})" for name, weight in matched
        )

    async def detect_async(self, text: str, language: Optional[str] = None) -> InjectionResult:
        """Async version of detect (for future ML integration)."""
        # For now, just call sync version
        # Future: integrate ML model here
        return self.detect(text, language)

    def add_pattern(self, pattern: InjectionPattern):
        """Add a custom detection pattern."""
        self.patterns.append(pattern)
        self._compile_patterns()

    def remove_pattern(self, name: str) -> bool:
        """Remove a pattern by name."""
        for i, pattern in enumerate(self.patterns):
            if pattern.name == name:
                self.patterns.pop(i)
                self._compile_patterns()
                return True
        return False

    def get_patterns(self) -> List[InjectionPattern]:
        """Get all loaded patterns."""
        return self.patterns.copy()


def create_injection_detector(
    threshold: float = 0.7,
    custom_patterns: Optional[List[InjectionPattern]] = None,
) -> PromptInjectionDetector:
    """Factory function to create injection detector."""
    return PromptInjectionDetector(threshold=threshold, custom_patterns=custom_patterns)