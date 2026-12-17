"""Tests for VYOM Model Router."""

import pytest
from packages.model_router import (
    ModelRouter, ModelConfig, ProviderConfig, ModelCapability,
    ExecutionMode, create_router_from_env
)
from packages.model_router.router import RoutingDecision
from packages.model_router.providers import (
    OpenAIProvider, AnthropicProvider, OllamaProvider, GeminiProvider, create_provider
)


class TestModelConfig:
    """Tests for model configuration."""

    def test_model_config_creation(self):
        config = ModelConfig(
            name="gpt-4o-mini",
            provider="openai",
            capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING],
            cost_per_1k_input=0.00015,
            cost_per_1k_output=0.0006,
            context_window=128000,
        )
        assert config.name == "gpt-4o-mini"
        assert ModelCapability.TEXT in config.capabilities
        assert ModelCapability.VISION not in config.capabilities


class TestProviderConfig:
    """Tests for provider configuration."""

    def test_provider_config_creation(self):
        config = ProviderConfig(
            name="openai",
            type="openai",
            base_url="https://api.openai.com/v1",
            api_key="test-key",
            models=[
                ModelConfig(
                    name="gpt-4o-mini",
                    provider="openai",
                    capabilities=[ModelCapability.TEXT],
                )
            ]
        )
        assert config.name == "openai"
        assert config.type == "openai"
        assert len(config.models) == 1


class TestProviderFactory:
    """Tests for provider factory."""

    def test_create_openai_provider(self):
        config = ProviderConfig(
            name="test",
            type="openai",
            base_url="https://api.openai.com/v1",
        )
        provider = create_provider(config)
        assert isinstance(provider, OpenAIProvider)

    def test_create_anthropic_provider(self):
        config = ProviderConfig(
            name="test",
            type="anthropic",
            base_url="https://api.anthropic.com",
        )
        provider = create_provider(config)
        assert isinstance(provider, AnthropicProvider)

    def test_create_ollama_provider(self):
        config = ProviderConfig(
            name="test",
            type="ollama",
            base_url="http://localhost:11434",
        )
        provider = create_provider(config)
        assert isinstance(provider, OllamaProvider)

    def test_create_gemini_provider(self):
        config = ProviderConfig(
            name="test",
            type="gemini",
            base_url="https://generativelanguage.googleapis.com",
        )
        provider = create_provider(config)
        assert isinstance(provider, GeminiProvider)

    def test_unknown_provider_raises(self):
        config = ProviderConfig(
            name="test",
            type="unknown",
            base_url="https://example.com",
        )
        with pytest.raises(ValueError, match="Unknown provider type"):
            create_provider(config)


class TestModelRouter:
    """Tests for model router."""

    def setup_method(self):
        self.providers = [
            ProviderConfig(
                name="ollama",
                type="ollama",
                base_url="http://localhost:11434",
                models=[
                    ModelConfig(
                        name="llama3.1:8b",
                        provider="ollama",
                        capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING],
                        cost_per_1k_input=0.0,
                        cost_per_1k_output=0.0,
                        context_window=128000,
                    ),
                    ModelConfig(
                        name="llama3.1:70b",
                        provider="ollama",
                        capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING, ModelCapability.REASONING],
                        cost_per_1k_input=0.0,
                        cost_per_1k_output=0.0,
                        context_window=128000,
                    ),
                ]
            ),
            ProviderConfig(
                name="openai",
                type="openai",
                base_url="https://api.openai.com/v1",
                api_key="test-key",
                models=[
                    ModelConfig(
                        name="gpt-4o-mini",
                        provider="openai",
                        capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING, ModelCapability.VISION],
                        cost_per_1k_input=0.00015,
                        cost_per_1k_output=0.0006,
                        context_window=128000,
                    ),
                    ModelConfig(
                        name="gpt-4o",
                        provider="openai",
                        capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING, ModelCapability.VISION, ModelCapability.REASONING],
                        cost_per_1k_input=0.005,
                        cost_per_1k_output=0.015,
                        context_window=128000,
                    ),
                ]
            ),
        ]
        self.router = ModelRouter(self.providers)

    def test_filter_candidates_local_mode(self):
        """Test FULLY_LOCAL mode filters to local providers."""
        import asyncio
        asyncio.run(self.router.initialize())
        candidates = self.router._filter_candidates(
            [ModelCapability.TEXT],
            ExecutionMode.FULLY_LOCAL
        )
        # Should only include ollama models
        # Check provider by finding which provider config contains the model
        ollama_provider = self.router.providers["ollama"]
        ollama_model_names = {m.name for m in ollama_provider.models}
        assert all(c.name in ollama_model_names for c in candidates)
        assert len(candidates) == 2

    def test_filter_candidates_ultra_fast(self):
        """Test ULTRA_FAST mode prefers small models."""
        import asyncio

        async def run_test():
            candidates = self.router._filter_candidates(
                [ModelCapability.TEXT],
                ExecutionMode.ULTRA_FAST
            )
            # Should exclude large context models
            assert all(c.context_window <= 32000 for c in candidates)

        asyncio.run(run_test())

    def test_filter_candidates_capabilities(self):
        """Test capability filtering."""
        import asyncio

        async def run_test():
            candidates = self.router._filter_candidates(
                [ModelCapability.VISION],
                ExecutionMode.BALANCED
            )
            # Only gpt-4o models have vision
            assert all(ModelCapability.VISION in c.capabilities for c in candidates)

        asyncio.run(run_test())

    def test_score_model(self):
        """Test model scoring."""
        import asyncio

        async def run_test():
            model = self.providers[1].models[0]  # gpt-4o-mini
            provider = self.providers[1]

            score = self.router._score_model(
                model, provider, "planning", ExecutionMode.BALANCED, {}
            )
            assert 0 <= score <= 1

        asyncio.run(run_test())

    def test_get_available_models(self):
        """Test listing available models."""
        import asyncio
        asyncio.run(self.router.initialize())
        models = self.router.get_available_models()
        assert len(models) == 4  # 2 ollama + 2 openai
        assert all("name" in m for m in models)

    def test_get_metrics_empty(self):
        """Test metrics before any calls."""
        import asyncio
        asyncio.run(self.router.initialize())
        metrics = self.router.get_metrics()
        assert len(metrics) == 4
        assert all(m.get("total_calls", 0) == 0 for m in metrics.values())


class TestRoutingDecision:
    """Tests for routing decision."""

    def test_routing_decision_creation(self):
        model = ModelConfig(
            name="test-model",
            provider="test",
            capabilities=[ModelCapability.TEXT],
        )
        provider = ProviderConfig(name="test", type="openai", base_url="https://test.com")

        decision = RoutingDecision(
            model=model,
            provider=provider,
            reasoning="Test decision",
            estimated_cost=0.001,
            estimated_latency_ms=5000,
        )

        assert decision.model.name == "test-model"
        assert decision.provider.name == "test"
        assert decision.estimated_cost == 0.001
        assert decision.estimated_latency_ms == 5000


if __name__ == "__main__":
    pytest.main([__file__, "-v"])