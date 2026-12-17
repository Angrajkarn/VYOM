"""VYOM Model Router - dynamic model selection based on task, cost, latency."""

from __future__ import annotations

import asyncio
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from collections import defaultdict

from packages.shared.types import (
    ModelConfig, ProviderConfig, ModelCapability, ExecutionMode
)
from packages.shared.contracts import ProviderRequest, ProviderResponse


@dataclass
class RoutingDecision:
    """Decision from model router."""
    model: ModelConfig
    provider: ProviderConfig
    reasoning: str
    estimated_cost: float
    estimated_latency_ms: int
from packages.shared.contracts import ProviderRequest, ProviderResponse
from .providers import BaseProvider, create_provider


@dataclass
class ModelMetrics:
    """Runtime metrics for a model."""
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    total_latency_ms: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    last_used: float = 0
    avg_latency_ms: float = 0.0
    success_rate: float = 1.0

    def record_call(self, latency_ms: int, tokens: int, cost: float, success: bool):
        self.total_calls += 1
        self.total_latency_ms += latency_ms
        self.total_tokens += tokens
        self.total_cost += cost
        self.last_used = time.time()
        if success:
            self.successful_calls += 1
        else:
            self.failed_calls += 1
        self.avg_latency_ms = self.total_latency_ms / self.total_calls
        self.success_rate = self.successful_calls / self.total_calls if self.total_calls > 0 else 1.0


class ModelRouter:
    """Routes requests to optimal model based on task requirements, cost, latency."""

    def __init__(self, providers: List[ProviderConfig]):
        self.providers = {p.name: p for p in providers}
        self.provider_instances: Dict[str, BaseProvider] = {}
        self.model_metrics: Dict[str, ModelMetrics] = defaultdict(ModelMetrics)
        self._initialized = False

    async def initialize(self):
        """Initialize provider connections."""
        if self._initialized:
            return

        for name, config in self.providers.items():
            try:
                provider = create_provider(config)
                await provider.__aenter__()
                self.provider_instances[name] = provider
                # Initialize metrics for each model
                for model in config.models:
                    self.model_metrics[model.name] = ModelMetrics()
            except Exception as e:
                print(f"Failed to initialize provider {name}: {e}")

        self._initialized = True

    async def close(self):
        """Close all provider connections."""
        for provider in self.provider_instances.values():
            await provider.__aexit__(None, None, None)
        self.provider_instances.clear()
        self._initialized = False

    def _filter_candidates(
        self,
        required_caps: List[ModelCapability],
        mode: ExecutionMode
    ) -> List[ModelConfig]:
        """Filter models by capabilities and mode constraints."""
        candidates = []

        for provider_name, provider in self.providers.items():
            if provider_name not in self.provider_instances:
                continue

            for model in provider.models:
                # Check capabilities
                if not all(cap in model.capabilities for cap in required_caps):
                    continue

                # Mode constraints
                if mode == ExecutionMode.FULLY_LOCAL:
                    if provider.type not in ("ollama", "llamacpp", "vllm", "sglang"):
                        continue
                elif mode == ExecutionMode.ULTRA_FAST:
                    # Prefer small, fast models
                    if model.context_window > 32000:
                        continue

                candidates.append(model)

        return candidates

    def _score_model(
        self,
        model: ModelConfig,
        provider: ProviderConfig,
        task_type: str,
        mode: ExecutionMode,
        context: Dict
    ) -> float:
        """Score model for task (higher = better)."""
        metrics = self.model_metrics.get(model.name, ModelMetrics())

        # Base weights by mode
        weights = {
            ExecutionMode.ULTRA_FAST: {"latency": 0.6, "cost": 0.2, "success": 0.2, "capability": 0.0},
            ExecutionMode.BALANCED: {"latency": 0.3, "cost": 0.2, "success": 0.3, "capability": 0.2},
            ExecutionMode.DEEP_REASONING: {"latency": 0.1, "cost": 0.1, "success": 0.3, "capability": 0.5},
            ExecutionMode.RESEARCH: {"latency": 0.2, "cost": 0.2, "success": 0.3, "capability": 0.3},
            ExecutionMode.COMPUTER_USE: {"latency": 0.2, "cost": 0.2, "success": 0.4, "capability": 0.2},
            ExecutionMode.FULLY_LOCAL: {"latency": 0.3, "cost": 0.4, "success": 0.3, "capability": 0.0},
            ExecutionMode.COST_OPTIMIZED: {"latency": 0.1, "cost": 0.6, "success": 0.2, "capability": 0.1},
        }

        w = weights.get(mode, weights[ExecutionMode.BALANCED])

        # Normalize metrics (lower is better for latency/cost)
        max_latency = 30000  # 30s
        max_cost = 0.10  # $0.10 per 1k tokens

        latency_score = 1.0 - min(metrics.avg_latency_ms / max_latency, 1.0) if metrics.total_calls > 0 else 0.5
        cost_score = 1.0 - min((model.cost_per_1k_input + model.cost_per_1k_output) / max_cost, 1.0)
        success_score = metrics.success_rate
        capability_score = len(model.capabilities) / len(ModelCapability)

        score = (
            w["latency"] * latency_score +
            w["cost"] * cost_score +
            w["success"] * success_score +
            w["capability"] * capability_score
        )

        return score

    async def route(
        self,
        task_type: str,
        required_caps: List[ModelCapability],
        mode: ExecutionMode,
        context: Dict
    ) -> RoutingDecision:
        """Select optimal model for task."""
        await self.initialize()

        candidates = self._filter_candidates(required_caps, mode)

        if not candidates:
            # Fallback: any available model
            for provider in self.providers.values():
                if provider.name in self.provider_instances and provider.models:
                    candidates = provider.models
                    break

        if not candidates:
            raise RuntimeError("No available models")

        # Score all candidates
        scored = []
        for model in candidates:
            provider = self.providers[model.provider] if hasattr(model, 'provider') else \
                next(p for p in self.providers.values() if model in p.models)
            score = self._score_model(model, provider, task_type, mode, context)
            scored.append((model, provider, score))

        # Select best
        best_model, best_provider, best_score = max(scored, key=lambda x: x[2])

        # Estimate cost and latency
        metrics = self.model_metrics[best_model.name]
        estimated_latency = metrics.avg_latency_ms if metrics.total_calls > 0 else 5000
        estimated_cost = (best_model.cost_per_1k_input + best_model.cost_per_1k_output) * \
                         context.get("estimated_tokens", 1000) / 1000

        return RoutingDecision(
            model=best_model,
            provider=best_provider,
            reasoning=f"Selected {best_model.name} ({best_provider.name}) for {task_type} in {mode.value} mode (score: {best_score:.2f})",
            estimated_cost=estimated_cost,
            estimated_latency_ms=int(estimated_latency)
        )

    async def call(
        self,
        routing: RoutingDecision,
        request: ProviderRequest
    ) -> ProviderResponse:
        """Execute request using routed model."""
        provider = self.provider_instances.get(routing.provider.name)
        if not provider:
            raise RuntimeError(f"Provider {routing.provider.name} not initialized")

        request.model = routing.model.name

        try:
            response = await provider.complete(request)
            # Record metrics
            metrics = self.model_metrics[routing.model.name]
            metrics.record_call(
                response.latency_ms,
                response.usage.get("total_tokens", 0),
                self._estimate_cost(routing, response.usage),
                True
            )
            return response
        except Exception as e:
            metrics = self.model_metrics[routing.model.name]
            metrics.record_call(0, 0, 0, False)
            raise

    async def call_structured(
        self,
        provider_name: str,
        model_name: str,
        prompt: str,
        schema: Dict[str, Any],
        temperature: float = 0.0,
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """Call model with structured output and parse result."""
        provider = self.provider_instances.get(provider_name)
        if not provider:
            raise RuntimeError(f"Provider {provider_name} not initialized")

        request = ProviderRequest(
            model=model_name,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": "Generate the structured output."}
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )

        response = await provider.structured_complete(request, schema)

        # Record metrics
        metrics = self.model_metrics[model_name]
        metrics.record_call(
            response.latency_ms,
            response.usage.get("total_tokens", 0),
            self._estimate_cost_simple(model_name, response.usage),
            True
        )

        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            import re
            match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if match:
                return json.loads(match.group())
            raise

    def _estimate_cost(self, routing: RoutingDecision, usage: Dict) -> float:
        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        return (input_tokens * routing.model.cost_per_1k_input +
                output_tokens * routing.model.cost_per_1k_output) / 1000

    def _estimate_cost_simple(self, model_name: str, usage: Dict) -> float:
        metrics = self.model_metrics[model_name]
        # Rough estimate
        return usage.get("total_tokens", 0) * 0.00001

    def get_metrics(self) -> Dict[str, Dict]:
        """Get current metrics for all models."""
        return {
            name: {
                "total_calls": m.total_calls,
                "success_rate": m.success_rate,
                "avg_latency_ms": m.avg_latency_ms,
                "total_cost": m.total_cost,
                "total_tokens": m.total_tokens,
            }
            for name, m in self.model_metrics.items()
        }

    def get_available_models(self) -> List[Dict]:
        """List all available models with capabilities."""
        models = []
        for provider_name, provider in self.providers.items():
            if provider_name not in self.provider_instances:
                continue
            for model in provider.models:
                models.append({
                    "name": model.name,
                    "provider": provider_name,
                    "capabilities": [c.value for c in model.capabilities],
                    "context_window": model.context_window,
                    "cost_per_1k_input": model.cost_per_1k_input,
                    "cost_per_1k_output": model.cost_per_1k_output,
                    "metrics": self.get_metrics().get(model.name, {})
                })
        return models


def create_router_from_env() -> ModelRouter:
    """Create router from environment variables (VYOM compatible)."""
    import os

    providers = []

    # OpenAI-compatible (OpenAI, Together, Groq, OpenRouter, DeepSeek)
    for prefix in ["OPENAI", "TOGETHER", "GROQ", "OPENROUTER", "DEEPSEEK"]:
        url = os.getenv(f"VYOM_{prefix}_URL")
        key = os.getenv(f"VYOM_{prefix}_KEY")
        if url:
            providers.append(ProviderConfig(
                name=prefix.lower(),
                type="openai",
                base_url=url,
                api_key=key,
                models=[
                    ModelConfig(
                        name=os.getenv(f"VYOM_{prefix}_MODEL", "gpt-4o-mini"),
                        provider=prefix.lower(),
                        capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING,
                                    ModelCapability.STRUCTURED_OUTPUT, ModelCapability.VISION],
                        cost_per_1k_input=0.00015,
                        cost_per_1k_output=0.0006,
                        context_window=128000,
                    )
                ]
            ))

    # Anthropic
    if os.getenv("VYOM_ANTHROPIC_URL"):
        providers.append(ProviderConfig(
            name="anthropic",
            type="anthropic",
            base_url=os.getenv("VYOM_ANTHROPIC_URL"),
            api_key=os.getenv("VYOM_ANTHROPIC_KEY"),
            models=[
                ModelConfig(
                    name=os.getenv("VYOM_ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
                    provider="anthropic",
                    capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING,
                                ModelCapability.STRUCTURED_OUTPUT, ModelCapability.VISION],
                    cost_per_1k_input=0.003,
                    cost_per_1k_output=0.015,
                    context_window=200000,
                )
            ]
        ))

    # Ollama (local)
    if os.getenv("VYOM_OLLAMA_URL"):
        providers.append(ProviderConfig(
            name="ollama",
            type="ollama",
            base_url=os.getenv("VYOM_OLLAMA_URL"),
            models=[
                ModelConfig(
                    name=os.getenv("VYOM_OLLAMA_MODEL", "llama3.1:8b"),
                    provider="ollama",
                    capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING,
                                ModelCapability.STRUCTURED_OUTPUT, ModelCapability.CODE],
                    cost_per_1k_input=0.0,
                    cost_per_1k_output=0.0,
                    context_window=128000,
                )
            ]
        ))

    # Gemini
    if os.getenv("VYOM_GEMINI_URL"):
        providers.append(ProviderConfig(
            name="gemini",
            type="gemini",
            base_url=os.getenv("VYOM_GEMINI_URL"),
            api_key=os.getenv("VYOM_GEMINI_KEY"),
            models=[
                ModelConfig(
                    name=os.getenv("VYOM_GEMINI_MODEL", "gemini-1.5-flash"),
                    provider="gemini",
                    capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING,
                                ModelCapability.STRUCTURED_OUTPUT, ModelCapability.VISION],
                    cost_per_1k_input=0.000075,
                    cost_per_1k_output=0.0003,
                    context_window=1000000,
                )
            ]
        ))

    return ModelRouter(providers)