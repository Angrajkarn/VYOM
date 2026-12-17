"""Hybrid retrieval for multi-layer memory."""

from __future__ import annotations

import asyncio
import json
import hashlib
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from packages.shared.types import MemoryEntry


@dataclass
class RetrievalConfig:
    """Configuration for hybrid retrieval."""
    keyword_weight: float = 0.4
    vector_weight: float = 0.4
    metadata_weight: float = 0.2
    rrf_k: int = 60
    max_results_per_layer: int = 50
    min_score_threshold: float = 0.01


@dataclass
class SearchResult:
    """Search result with scoring."""
    entry: MemoryEntry
    keyword_score: float = 0.0
    vector_score: float = 0.0
    metadata_score: float = 0.0
    combined_score: float = 0.0
    layer: str = ""
    method: str = ""


class HybridRetriever:
    """Hybrid retriever combining keyword, vector, and metadata search."""

    def __init__(
        self,
        memory_system: Any,  # MultiLayerMemory
        config: Optional[RetrievalConfig] = None,
    ):
        self.memory = memory_system
        self.config = config or RetrievalConfig()

    async def retrieve(
        self,
        query: str,
        layers: Optional[List[str]] = None,
        filters: Optional[Dict] = None,
        top_k: int = 10,
    ) -> List[MemoryEntry]:
        """Main retrieval entry point."""
        # Parse layer names
        from packages.memory_engine.memory import MemoryLayer
        layer_enums = []
        if layers:
            for l in layers:
                try:
                    layer_enums.append(MemoryLayer(l))
                except ValueError:
                    pass
        else:
            layer_enums = [
                MemoryLayer.WORKING,
                MemoryLayer.EPISODIC,
                MemoryLayer.SEMANTIC,
                MemoryLayer.PROCEDURAL,
                MemoryLayer.PREFERENCE,
            ]

        # Get results from each layer
        all_results: List[SearchResult] = []

        for layer in layer_enums:
            # Keyword search
            keyword_entries = await self.memory.store.search(
                layer, query, self.config.max_results_per_layer, filters
            )
            for entry in keyword_entries:
                all_results.append(SearchResult(
                    entry=entry,
                    keyword_score=self._compute_keyword_score(query, entry),
                    layer=layer.value,
                    method="keyword",
                ))

            # Vector search
            if self.memory.config.enable_vector_search and self.memory.vector_store:
                vector_entries = await self._vector_search(layer, query, filters)
                for entry in vector_entries:
                    all_results.append(SearchResult(
                        entry=entry,
                        vector_score=entry.metadata.get("_vector_score", 0.0),
                        layer=layer.value,
                        method="vector",
                    ))

        # Combine and rank
        ranked = self._rank_results(all_results, query)

        # Return top-k entries
        return [r.entry for r in ranked[:top_k]]

    async def _vector_search(
        self,
        layer,
        query: str,
        filters: Optional[Dict],
    ) -> List[MemoryEntry]:
        """Perform vector search."""
        query_embedding = await self.memory._generate_embedding(query)
        if not query_embedding:
            return []

        results = await self.memory.vector_store.search(
            query_embedding,
            top_k=self.config.max_results_per_layer,
            filter=filters,
        )

        entries = []
        for result in results:
            entry = await self.memory.store.retrieve(layer, result["id"])
            if entry:
                entry.metadata["_vector_score"] = result.get("score", 0)
                entries.append(entry)

        return entries

    def _compute_keyword_score(self, query: str, entry: MemoryEntry) -> float:
        """Compute keyword relevance score."""
        query_terms = set(query.lower().split())
        if not query_terms:
            return 0.0

        content_str = json.dumps(entry.content).lower()
        matches = sum(1 for term in query_terms if term in content_str)

        # Also check tags
        tag_matches = sum(1 for term in query_terms if any(term in tag.lower() for tag in entry.tags))

        total_terms = len(query_terms)
        score = (matches + tag_matches * 0.5) / total_terms
        return min(score, 1.0)

    def _compute_metadata_score(self, query: str, entry: MemoryEntry, filters: Optional[Dict]) -> float:
        """Compute metadata relevance score."""
        if not filters:
            return 0.5  # Neutral

        score = 0.0
        total_filters = 0

        for key, value in filters.items():
            total_filters += 1
            entry_value = entry.metadata.get(key)

            if isinstance(value, list):
                if entry_value in value:
                    score += 1.0
            elif isinstance(value, str):
                if value.lower() in str(entry_value).lower():
                    score += 1.0
            elif entry_value == value:
                score += 1.0

        return score / total_filters if total_filters > 0 else 0.5

    def _rank_results(self, results: List[SearchResult], query: str) -> List[SearchResult]:
        """Rank results using weighted combination + RRF."""
        # Group by entry ID
        by_entry: Dict[str, List[SearchResult]] = defaultdict(list)
        for r in results:
            by_entry[r.entry.id].append(r)

        # Combine scores for each entry
        combined = []
        for entry_id, entry_results in by_entry.items():
            entry = entry_results[0].entry

            # Max scores per method
            max_keyword = max((r.keyword_score for r in entry_results), default=0.0)
            max_vector = max((r.vector_score for r in entry_results), default=0.0)
            max_metadata = max((r.metadata_score for r in entry_results), default=0.0)

            # Weighted combination
            combined_score = (
                self.config.keyword_weight * max_keyword +
                self.config.vector_weight * max_vector +
                self.config.metadata_weight * max_metadata
            )

            # RRF bonus for multiple method hits
            if len(entry_results) > 1:
                combined_score += 0.1 * (len(entry_results) - 1)

            combined.append(SearchResult(
                entry=entry,
                keyword_score=max_keyword,
                vector_score=max_vector,
                metadata_score=max_metadata,
                combined_score=combined_score,
                layer=entry_results[0].layer,
            ))

        # Sort by combined score
        combined.sort(key=lambda r: -r.combined_score)

        # Apply minimum threshold
        filtered = [r for r in combined if r.combined_score >= self.config.min_score_threshold]

        return filtered


class ContextAwareRetriever(HybridRetriever):
    """Retriever that considers conversation/task context."""

    def __init__(
        self,
        memory_system: Any,
        config: Optional[RetrievalConfig] = None,
    ):
        super().__init__(memory_system, config)

    async def retrieve_with_context(
        self,
        query: str,
        context: Dict[str, Any],
        layers: Optional[List[str]] = None,
        top_k: int = 10,
    ) -> List[MemoryEntry]:
        """Retrieve with conversation/task context."""
        # Augment query with context
        augmented_query = self._augment_query(query, context)

        # Get base results
        results = await self.retrieve(augmented_query, layers, top_k=top_k * 2)

        # Re-rank with context awareness
        return self._rerank_with_context(results, context, top_k)

    def _augment_query(self, query: str, context: Dict) -> str:
        """Augment query with relevant context."""
        parts = [query]

        # Add current task info
        if "current_task" in context:
            parts.append(f"task: {context['current_task']}")

        # Add recent tools used
        if "recent_tools" in context:
            tools = context["recent_tools"]
            if tools:
                parts.append(f"tools: {', '.join(tools[-5:])}")

        # Add current URL/page for browser tasks
        if "current_url" in context:
            parts.append(f"url: {context['current_url']}")

        return " | ".join(parts)

    def _rerank_with_context(
        self,
        results: List[MemoryEntry],
        context: Dict,
        top_k: int,
    ) -> List[MemoryEntry]:
        """Re-rank results based on context relevance."""
        scored = []

        for entry in results:
            score = 0.0

            # Boost if same tools used
            if "recent_tools" in context:
                entry_tools = entry.metadata.get("tools", [])
                if isinstance(entry_tools, list):
                    common = set(entry_tools) & set(context["recent_tools"])
                    score += len(common) * 0.1

            # Boost if similar task type
            if "current_task" in context:
                task_keywords = context["current_task"].lower().split()
                entry_text = json.dumps(entry.content).lower()
                matches = sum(1 for kw in task_keywords if kw in entry_text)
                score += matches * 0.05

            # Boost recent entries
            age_seconds = (datetime.utcnow() - entry.accessed_at).total_seconds()
            if age_seconds < 3600:  # Last hour
                score += 0.1

            scored.append((score, entry))

        scored.sort(key=lambda x: -x[0])
        return [e for _, e in scored[:top_k]]


class SemanticRetriever:
    """Pure semantic/vector retriever for knowledge base."""

    def __init__(
        self,
        vector_store: Any,
        embedder: Any,
        top_k: int = 10,
    ):
        self.vector_store = vector_store
        self.embedder = embedder
        self.top_k = top_k

    async def retrieve(
        self,
        query: str,
        namespace: Optional[str] = None,
        filters: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve semantically similar documents."""
        embedding = await self.embedder.embed(query)

        results = await self.vector_store.search(
            embedding,
            top_k=self.top_k,
            namespace=namespace,
            filter=filters,
        )

        return results

    async def add_document(
        self,
        content: str,
        metadata: Optional[Dict] = None,
        namespace: Optional[str] = None,
    ) -> str:
        """Add document to knowledge base."""
        embedding = await self.embedder.embed(content)
        doc_id = hashlib.sha256(content.encode()).hexdigest()[:16]

        await self.vector_store.add(
            doc_id,
            embedding,
            metadata={**(metadata or {}), "content": content},
            namespace=namespace,
        )

        return doc_id


async def create_retriever(
    memory_system: Any,
    config: Optional[RetrievalConfig] = None,
) -> HybridRetriever:
    """Factory function."""
    return HybridRetriever(memory_system, config)