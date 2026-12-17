"""Unified provider interfaces for VYOM model router."""

from __future__ import annotations

import json
import os
import time
import httpx
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncIterator
from dataclasses import dataclass

from packages.shared.types import ModelConfig, ProviderConfig, ModelCapability
from packages.shared.contracts import ProviderRequest, ProviderResponse


@dataclass
class RoutingDecision:
    """Decision from model router."""
    model: ModelConfig
    provider: ProviderConfig
    reasoning: str
    estimated_cost: float
    estimated_latency_ms: int


class BaseProvider(ABC):
    """Abstract base class for model providers."""

    def __init__(self, config: ProviderConfig):
        self.config = config
        self.client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self.client = httpx.AsyncClient(
            base_url=self.config.base_url,
            headers=self.config.headers,
            timeout=httpx.Timeout(60.0),
            follow_redirects=False,
            trust_env=False,
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    @abstractmethod
    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        """Execute completion request."""
        pass

    @abstractmethod
    async def stream(self, request: ProviderRequest) -> AsyncIterator[str]:
        """Stream completion response."""
        pass

    @abstractmethod
    async def structured_complete(
        self,
        request: ProviderRequest,
        schema: Dict[str, Any]
    ) -> ProviderResponse:
        """Execute completion with structured output enforcement."""
        pass

    def _build_headers(self, api_key: Optional[str] = None) -> Dict[str, str]:
        headers = dict(self.config.headers)
        if api_key or self.config.api_key:
            key = api_key or self.config.api_key
            headers["Authorization"] = f"Bearer {key}"
        return headers


class OpenAIProvider(BaseProvider):
    """OpenAI and compatible providers (OpenAI, Together, Groq, etc.)."""

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        start = time.perf_counter()
        headers = self._build_headers()
        body = request.model_dump(exclude_none=True)

        resp = await self.client.post("/chat/completions", headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()

        latency = int((time.perf_counter() - start) * 1000)
        choice = data["choices"][0]

        return ProviderResponse(
            content=choice["message"].get("content", ""),
            tool_calls=choice["message"].get("tool_calls"),
            usage=data.get("usage", {}),
            latency_ms=latency,
            model=data.get("model", request.model),
            provider="openai",
        )

    async def stream(self, request: ProviderRequest) -> AsyncIterator[str]:
        request.stream = True
        headers = self._build_headers()
        body = request.model_dump(exclude_none=True)

        async with self.client.stream("POST", "/chat/completions", headers=headers, json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data["choices"][0]["delta"]
                        if delta.get("content"):
                            yield delta["content"]
                    except json.JSONDecodeError:
                        continue

    async def structured_complete(
        self,
        request: ProviderRequest,
        schema: Dict[str, Any]
    ) -> ProviderResponse:
        request.response_format = {
            "type": "json_schema",
            "json_schema": {"name": "structured_output", "schema": schema, "strict": True}
        }
        return await self.complete(request)


class AnthropicProvider(BaseProvider):
    """Anthropic Claude provider."""

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        start = time.perf_counter()
        headers = self._build_headers()
        headers["anthropic-version"] = "2023-06-01"

        # Convert messages format
        system = ""
        messages = []
        for msg in request.messages:
            if msg["role"] == "system":
                system = msg["content"]
            else:
                messages.append(msg)

        body = {
            "model": request.model,
            "system": system,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }
        if request.tools:
            body["tools"] = request.tools
            if request.tool_choice:
                body["tool_choice"] = request.tool_choice

        resp = await self.client.post("/messages", headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()

        latency = int((time.perf_counter() - start) * 1000)
        content = ""
        tool_calls = []

        for block in data.get("content", []):
            if block["type"] == "text":
                content += block["text"]
            elif block["type"] == "tool_use":
                tool_calls.append({
                    "id": block["id"],
                    "type": "function",
                    "function": {"name": block["name"], "arguments": json.dumps(block["input"])}
                })

        usage = data.get("usage", {})
        return ProviderResponse(
            content=content,
            tool_calls=tool_calls or None,
            usage={
                "input_tokens": usage.get("input_tokens", 0),
                "output_tokens": usage.get("output_tokens", 0),
                "total_tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
            },
            latency_ms=latency,
            model=data.get("model", request.model),
            provider="anthropic",
        )

    async def stream(self, request: ProviderRequest) -> AsyncIterator[str]:
        # Anthropic streaming implementation
        request.stream = True
        # Simplified - full impl would use server-sent events
        resp = await self.complete(request)
        yield resp.content

    async def structured_complete(
        self,
        request: ProviderRequest,
        schema: Dict[str, Any]
    ) -> ProviderResponse:
        # Anthropic uses tool for structured output
        request.tools = [{
            "name": "structured_output",
            "description": "Return structured output",
            "input_schema": schema
        }]
        request.tool_choice = {"type": "tool", "name": "structured_output"}
        return await self.complete(request)


class OllamaProvider(BaseProvider):
    """Ollama local provider."""

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        start = time.perf_counter()
        body = {
            "model": request.model,
            "messages": request.messages,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            }
        }
        if request.response_format:
            body["format"] = "json"

        resp = await self.client.post("/api/chat", json=body)
        resp.raise_for_status()
        data = resp.json()

        latency = int((time.perf_counter() - start) * 1000)
        msg = data.get("message", {})

        return ProviderResponse(
            content=msg.get("content", ""),
            usage={
                "input_tokens": data.get("prompt_eval_count", 0),
                "output_tokens": data.get("eval_count", 0),
                "total_tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0)
            },
            latency_ms=latency,
            model=request.model,
            provider="ollama",
        )

    async def stream(self, request: ProviderRequest) -> AsyncIterator[str]:
        body = {
            "model": request.model,
            "messages": request.messages,
            "stream": True,
            "options": {"temperature": request.temperature, "num_predict": request.max_tokens}
        }

        async with self.client.stream("POST", "/api/chat", json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        msg = data.get("message", {})
                        if msg.get("content"):
                            yield msg["content"]
                    except json.JSONDecodeError:
                        continue

    async def structured_complete(
        self,
        request: ProviderRequest,
        schema: Dict[str, Any]
    ) -> ProviderResponse:
        request.response_format = {"type": "json_schema", "schema": schema}
        return await self.complete(request)


class GeminiProvider(BaseProvider):
    """Google Gemini provider."""

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        start = time.perf_counter()
        headers = self._build_headers()
        headers["Content-Type"] = "application/json"

        # Convert to Gemini format
        system_instruction = None
        contents = []

        for msg in request.messages:
            if msg["role"] == "system":
                system_instruction = {"parts": [{"text": msg["content"]}]}
            else:
                role = "user" if msg["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        body = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": request.max_tokens,
                "temperature": request.temperature,
            }
        }
        if system_instruction:
            body["systemInstruction"] = system_instruction
        if request.response_format:
            body["generationConfig"]["responseMimeType"] = "application/json"
            body["generationConfig"]["responseSchema"] = request.response_format.get("json_schema", {}).get("schema")

        url = f"/models/{request.model}:generateContent"
        resp = await self.client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()

        latency = int((time.perf_counter() - start) * 1000)
        candidate = data["candidates"][0]
        content = candidate["content"]["parts"][0].get("text", "")

        usage = data.get("usageMetadata", {})
        return ProviderResponse(
            content=content,
            usage={
                "input_tokens": usage.get("promptTokenCount", 0),
                "output_tokens": usage.get("candidatesTokenCount", 0),
                "total_tokens": usage.get("totalTokenCount", 0)
            },
            latency_ms=latency,
            model=request.model,
            provider="gemini",
        )

    async def stream(self, request: ProviderRequest) -> AsyncIterator[str]:
        # Gemini streaming
        resp = await self.complete(request)
        yield resp.content

    async def structured_complete(
        self,
        request: ProviderRequest,
        schema: Dict[str, Any]
    ) -> ProviderResponse:
        request.response_format = {"json_schema": {"schema": schema}}
        return await self.complete(request)


def create_provider(config: ProviderConfig) -> BaseProvider:
    """Factory function to create provider instance."""
    provider_map = {
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
        "ollama": OllamaProvider,
        "gemini": GeminiProvider,
        "together": OpenAIProvider,  # OpenAI-compatible
        "groq": OpenAIProvider,
        "openrouter": OpenAIProvider,
        "deepseek": OpenAIProvider,
    }

    provider_type = config.type.lower()
    if provider_type not in provider_map:
        raise ValueError(f"Unknown provider type: {provider_type}")

    return provider_map[provider_type](config)
