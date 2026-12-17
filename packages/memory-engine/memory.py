"""Multi-layer memory system for VYOM agent."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from packages.shared.types import MemoryEntry


class MemoryLayer(Enum):
    """Memory layer types."""
    WORKING = "working"       # Current task context (TTL: session)
    EPISODIC = "episodic"     # Task history with outcomes (TTL: 30d)
    SEMANTIC = "semantic"     # Knowledge base (persistent, vector)
    PROCEDURAL = "procedural" # Compiled workflows (persistent)
    PREFERENCE = "preference" # User corrections/patterns (persistent)
    APP_STATE = "app_state"   # Application UI state snapshots (TTL: 7d)


@dataclass
class MemoryConfig:
    """Configuration for memory layers."""
    working_ttl_seconds: int = 3600           # 1 hour
    episodic_ttl_days: int = 30               # 30 days
    app_state_ttl_days: int = 7               # 7 days
    max_working_entries: int = 100
    max_episodic_entries: int = 10000
    max_semantic_entries: int = 100000
    max_procedural_entries: int = 1000
    enable_vector_search: bool = True
    vector_dimension: int = 1536


class MemoryStore:
    """Abstract base for memory storage backends."""

    async def store(self, layer: MemoryLayer, entry: MemoryEntry) -> str:
        raise NotImplementedError

    async def retrieve(self, layer: MemoryLayer, entry_id: str) -> Optional[MemoryEntry]:
        raise NotImplementedError

    async def search(self, layer: MemoryLayer, query: str, top_k: int = 10,
                     filters: Optional[Dict] = None) -> List[MemoryEntry]:
        raise NotImplementedError

    async def delete(self, layer: MemoryLayer, entry_id: str) -> bool:
        raise NotImplementedError

    async def cleanup_expired(self, layer: MemoryLayer) -> int:
        raise NotImplementedError


class InMemoryStore(MemoryStore):
    """In-memory storage for development/testing."""

    def __init__(self):
        self._data: Dict[MemoryLayer, Dict[str, MemoryEntry]] = defaultdict(dict)

    async def store(self, layer: MemoryLayer, entry: MemoryEntry) -> str:
        self._data[layer][entry.id] = entry
        return entry.id

    async def retrieve(self, layer: MemoryLayer, entry_id: str) -> Optional[MemoryEntry]:
        return self._data[layer].get(entry_id)

    async def search(self, layer: MemoryLayer, query: str, top_k: int = 10,
                     filters: Optional[Dict] = None) -> List[MemoryEntry]:
        entries = list(self._data[layer].values())

        # Apply filters
        if filters:
            filtered = []
            for e in entries:
                match = True
                for k, v in filters.items():
                    if k == "tags" and isinstance(v, list):
                        if not any(tag in e.tags for tag in v):
                            match = False
                            break
                    elif k == "type" and e.metadata.get("type") != v:
                        match = False
                        break
                if match:
                    filtered.append(e)
            entries = filtered

        # Simple keyword scoring
        query_terms = set(query.lower().split())
        scored = []
        for e in entries:
            content_str = json.dumps(e.content).lower()
            score = sum(1 for term in query_terms if term in content_str)
            if score > 0:
                scored.append((score, e))

        scored.sort(key=lambda x: -x[0])
        return [e for _, e in scored[:top_k]]

    async def delete(self, layer: MemoryLayer, entry_id: str) -> bool:
        if entry_id in self._data[layer]:
            del self._data[layer][entry_id]
            return True
        return False

    async def cleanup_expired(self, layer: MemoryLayer) -> int:
        now = datetime.utcnow()
        expired = [
            eid for eid, e in self._data[layer].items()
            if e.expires_at and e.expires_at < now
        ]
        for eid in expired:
            del self._data[layer][eid]
        return len(expired)


class MultiLayerMemory:
    """Multi-layer memory system with hybrid retrieval."""

    def __init__(
        self,
        store: Optional[MemoryStore] = None,
        config: Optional[MemoryConfig] = None,
        vector_store: Optional[Any] = None,  # pgvector, etc.
    ):
        self.store = store or InMemoryStore()
        self.config = config or MemoryConfig()
        self.vector_store = vector_store

        # Layer-specific TTLs
        self._layer_ttls = {
            MemoryLayer.WORKING: timedelta(seconds=self.config.working_ttl_seconds),
            MemoryLayer.EPISODIC: timedelta(days=self.config.episodic_ttl_days),
            MemoryLayer.APP_STATE: timedelta(days=self.config.app_state_ttl_days),
            MemoryLayer.SEMANTIC: None,  # No expiry
            MemoryLayer.PROCEDURAL: None,
            MemoryLayer.PREFERENCE: None,
        }

        # Vector embeddings cache
        self._embeddings: Dict[str, List[float]] = {}

    async def store(
        self,
        layer: MemoryLayer,
        content: Any,
        embedding: Optional[List[float]] = None,
        metadata: Optional[Dict] = None,
        tags: Optional[List[str]] = None,
        entry_id: Optional[str] = None,
        ttl_override: Optional[timedelta] = None,
    ) -> str:
        """Store entry in specified layer."""
        entry = MemoryEntry(
            id=entry_id or uuid.uuid4().hex,
            type=layer.value,
            content=content,
            embedding=embedding,
            metadata=metadata or {},
            tags=tags or [],
        )

        # Set expiry based on layer
        ttl = ttl_override or self._layer_ttls.get(layer)
        if ttl:
            entry.expires_at = datetime.utcnow() + ttl

        # Store in vector store if enabled
        if self.vector_store and embedding:
            await self.vector_store.add(entry.id, embedding, metadata=entry.metadata)

        # Store in primary store
        await self.store.store(layer, entry)

        # Cache embedding
        if embedding:
            self._embeddings[entry.id] = embedding

        return entry.id

    async def retrieve(self, layer: MemoryLayer, entry_id: str) -> Optional[MemoryEntry]:
        """Retrieve entry by ID."""
        entry = await self.store.retrieve(layer, entry_id)
        if entry:
            entry.accessed_at = datetime.utcnow()
            entry.access_count += 1
            await self.store.store(layer, entry)  # Update access stats
        return entry

    async def search(
        self,
        query: str,
        layers: Optional[List[MemoryLayer]] = None,
        filters: Optional[Dict] = None,
        top_k: int = 10,
        use_vector: bool = True,
    ) -> List[MemoryEntry]:
        """Hybrid search across layers: keyword + vector + metadata."""
        if layers is None:
            layers = [MemoryLayer.WORKING, MemoryLayer.EPISODIC, MemoryLayer.SEMANTIC,
                      MemoryLayer.PROCEDURAL, MemoryLayer.PREFERENCE]

        all_results = []

        for layer in layers:
            # Keyword search
            keyword_results = await self.store.search(layer, query, top_k, filters)
            for entry in keyword_results:
                entry.metadata["_search_layer"] = layer.value
                entry.metadata["_search_method"] = "keyword"
            all_results.extend(keyword_results)

            # Vector search (if enabled and available)
            if use_vector and self.vector_store and self.config.enable_vector_search:
                vector_results = await self._vector_search(layer, query, top_k, filters)
                for entry in vector_results:
                    entry.metadata["_search_layer"] = layer.value
                    entry.metadata["_search_method"] = "vector"
                all_results.extend(vector_results)

        # Deduplicate by ID
        seen = set()
        unique = []
        for entry in all_results:
            if entry.id not in seen:
                seen.add(entry.id)
                unique.append(entry)

        # RRF (Reciprocal Rank Fusion) for combining scores
        ranked = self._rrf_rank(unique)

        return ranked[:top_k]

    async def _vector_search(
        self,
        layer: MemoryLayer,
        query: str,
        top_k: int,
        filters: Optional[Dict],
    ) -> List[MemoryEntry]:
        """Search using vector embeddings."""
        if not self.vector_store:
            return []

        # Generate query embedding
        query_embedding = await self._generate_embedding(query)
        if not query_embedding:
            return []

        # Search vector store
        results = await self.vector_store.search(
            query_embedding,
            top_k=top_k,
            filter=filters,
        )

        # Retrieve full entries
        entries = []
        for result in results:
            entry = await self.store.retrieve(layer, result["id"])
            if entry:
                entry.metadata["_vector_score"] = result.get("score", 0)
                entries.append(entry)

        return entries

    async def _generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate embedding for text."""
        # Check cache
        cache_key = hashlib.sha256(text.encode()).hexdigest()[:16]
        if cache_key in self._embeddings:
            return self._embeddings[cache_key]

        # Would integrate with model router for actual embedding
        # For now, return None (would use sentence-transformers or similar)
        return None

    def _rrf_rank(self, entries: List[MemoryEntry], k: int = 60) -> List[MemoryEntry]:
        """Reciprocal Rank Fusion for combining multiple result sets."""
        # Group by search method
        by_method: Dict[str, List[MemoryEntry]] = defaultdict(list)
        for entry in entries:
            method = entry.metadata.get("_search_method", "keyword")
            by_method[method].append(entry)

        # Score each entry
        scores: Dict[str, float] = defaultdict(float)
        for method, method_entries in by_method.items():
            for rank, entry in enumerate(method_entries):
                scores[entry.id] += 1.0 / (k + rank + 1)

        # Sort by combined score
        sorted_entries = sorted(entries, key=lambda e: -scores[e.id])
        return sorted_entries

    async def get_layer_stats(self, layer: MemoryLayer) -> Dict[str, Any]:
        """Get statistics for a layer."""
        # Would query store for counts
        return {
            "layer": layer.value,
            "ttl": str(self._layer_ttls.get(layer)) if self._layer_ttls.get(layer) else "persistent",
        }

    async def cleanup_expired(self) -> Dict[MemoryLayer, int]:
        """Clean up expired entries across all layers."""
        results = {}
        for layer in MemoryLayer:
            count = await self.store.cleanup_expired(layer)
            results[layer] = count
        return results

    async def compile_workflow(self, task_history: List[MemoryEntry]) -> Optional[MemoryEntry]:
        """Extract reusable procedural memory from successful task sequences."""
        # Filter successful task completions
        successful = [
            e for e in task_history
            if e.metadata.get("outcome") == "success"
            and e.metadata.get("plan")
        ]

        if len(successful) < 2:
            return None

        # Find common patterns
        # This is simplified - real implementation would use sequence mining
        patterns = self._find_common_patterns(successful)

        if patterns:
            return await self.store(
                MemoryLayer.PROCEDURAL,
                content={"patterns": patterns, "source_tasks": [e.id for e in successful]},
                metadata={"type": "compiled_workflow", "confidence": 0.8},
                tags=["workflow", "compiled"],
            )

        return None

    def _find_common_patterns(self, entries: List[MemoryEntry]) -> List[Dict]:
        """Find common tool sequences across tasks."""
        sequences = []
        for entry in entries:
            plan = entry.metadata.get("plan", {})
            steps = plan.get("steps", [])
            tool_seq = [s.get("tool") for s in steps if s.get("tool")]
            if tool_seq:
                sequences.append(tool_seq)

        # Find common subsequences (simplified)
        # Real implementation would use prefix tree or similar
        if not sequences:
            return []

        # Just return most common sequence for now
        from collections import Counter
        seq_tuples = [tuple(s) for s in sequences]
        common = Counter(seq_tuples).most_common(5)

        return [{"sequence": list(seq), "count": count} for seq, count in common]

    async def learn_preference(self, user_id: str, correction: Dict[str, Any]) -> str:
        """Learn user preference from correction."""
        return await self.store(
            MemoryLayer.PREFERENCE,
            content=correction,
            metadata={"user_id": user_id, "type": "user_correction"},
            tags=["preference", user_id],
        )

    async def get_user_preferences(self, user_id: str) -> List[MemoryEntry]:
        """Get learned preferences for user."""
        return await self.store.search(
            MemoryLayer.PREFERENCE,
            query=user_id,
            filters={"user_id": user_id},
        )

    async def save_app_state(self, state: Dict[str, Any], tags: Optional[List[str]] = None) -> str:
        """Save application UI state snapshot."""
        return await self.store(
            MemoryLayer.APP_STATE,
            content=state,
            metadata={"type": "app_state_snapshot"},
            tags=["app_state"] + (tags or []),
        )

    async def get_recent_app_states(self, limit: int = 10) -> List[MemoryEntry]:
        """Get recent application state snapshots."""
        return await self.store.search(
            MemoryLayer.APP_STATE,
            query="",
            top_k=limit,
            filters={"type": "app_state_snapshot"},
        )


async def create_memory_system(
    use_vector: bool = False,
    vector_config: Optional[Dict] = None,
) -> MultiLayerMemory:
    """Factory function to create memory system."""
    store = InMemoryStore()
    config = MemoryConfig()

    vector_store = None
    if use_vector:
        # Would initialize pgvector, pinecone, etc.
        pass

    return MultiLayerMemory(store=store, config=config, vector_store=vector_store)