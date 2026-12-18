# Memory System Architecture

VYOM's memory system implements a 6-layer architecture with hybrid retrieval (keyword + vector + metadata) and Reciprocal Rank Fusion (RRF).

## Memory Layers

```
┌─────────────────────────────────────────────────────────────────┐
│                    MultiLayerMemory                              │
├─────────────────────────────────────────────────────────────────┤
│  WORKING      │ Current task context (TTL: 1hr)                │
│  EPISODIC     │ Task history with outcomes (TTL: 30d)          │
│  SEMANTIC     │ Knowledge base (persistent, pgvector)          │
│  PROCEDURAL   │ Compiled workflows (persistent)                │
│  PREFERENCE   │ User corrections/patterns (persistent)         │
│  APP_STATE    │ Application UI state snapshots (TTL: 7d)       │
└─────────────────────────────────────────────────────────────────┘
```

## Layer Details

### Working Memory
- **Purpose**: Current task context, intermediate results
- **Storage**: In-memory (Redis)
- **TTL**: 1 hour (configurable)
- **Max entries**: 100
- **Use case**: Current task variables, intermediate step outputs

### Episodic Memory
- **Purpose**: Task history with outcomes for learning
- **Storage**: SQLite + pgvector
- **TTL**: 30 days
- **Max entries**: 10,000
- **Use case**: "How did I solve this before?"

### Semantic Memory
- **Purpose**: Knowledge base, facts, concepts
- **Storage**: pgvector (PostgreSQL) or in-memory
- **Persistence**: Permanent
- **Max entries**: 100,000
- **Vector dim**: 1536 (configurable)
- **Use case**: Facts, definitions, domain knowledge

### Procedural Memory
- **Purpose**: Compiled, verified workflows
- **Storage**: Persistent (SQLite + pgvector)
- **Persistence**: Permanent
- **Max entries**: 1,000
- **Use case**: "I know how to do this" - reusable workflows

### Preference Memory
- **Purpose**: User corrections, preferences, patterns
- **Storage**: Persistent (SQLite)
- **Persistence**: Permanent
- **Use case**: "User prefers X over Y", learned corrections

### App State Memory
- **Purpose**: UI state snapshots for restoration
- **Storage**: In-memory + periodic persistence
- **TTL**: 7 days
- **Use case**: Restore UI state after restart

## Memory Entry

```python
@dataclass
class MemoryEntry:
    id: str
    type: str  # working, episodic, semantic, procedural, preference, app_state
    content: Any
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime
    accessed_at: datetime
    access_count: int = 0
    expires_at: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)
```

## Hybrid Retrieval

```python
class HybridRetriever:
    def __init__(self, memory_system, config):
        self.memory = memory_system
        self.config = config  # keyword_weight, vector_weight, metadata_weight
    
    async def retrieve(self, query, layers, filters, top_k=10):
        all_results = []
        
        for layer in layers:
            # Keyword search (TF-IDF / BM25)
            keyword_results = await self._keyword_search(layer, query, filters)
            for entry in keyword_results:
                all_results.append(SearchResult(
                    entry=entry,
                    keyword_score=self._keyword_score(query, entry),
                    layer=layer.value,
                    method="keyword"
                ))
            
            # Vector search
            if self.config.enable_vector_search:
                vector_results = await self._vector_search(layer, query, filters)
                for entry in vector_results:
                    all_results.append(SearchResult(
                        entry=entry,
                        vector_score=entry.metadata.get("_vector_score", 0),
                        layer=layer.value,
                        method="vector"
                    ))
        
        # Combine with RRF
        ranked = self._rrf_rank(all_results)
        return [r.entry for r in ranked[:top_k]]
```

## RRF (Reciprocal Rank Fusion)

```python
def _rrf_rank(self, results, k=60):
    by_entry = defaultdict(list)
    for r in results:
        by_entry[r.entry.id].append(r)
    
    combined = []
    for entry_id, entry_results in by_entry.items():
        entry = entry_results[0].entry
        
        # Max scores per method
        max_keyword = max(r.keyword_score for r in entry_results)
        max_vector = max(r.vector_score for r in entry_results)
        max_metadata = max(r.metadata_score for r in entry_results)
        
        # Weighted combination
        combined = (
            self.config.keyword_weight * max_keyword +
            self.config.vector_weight * max_vector +
            self.config.metadata_weight * max_metadata
        )
        
        # RRF bonus for multi-method hits
        if len(entry_results) > 1:
            combined += 0.1 * (len(entry_results) - 1)
        
        combined.append(SearchResult(
            entry=entry,
            keyword_score=max_keyword,
            vector_score=max_vector,
            metadata_score=max_metadata,
            combined_score=combined,
        ))
    
    combined.sort(key=lambda r: -r.combined_score)
    return combined
```

## Context-Aware Retrieval

```python
class ContextAwareRetriever(HybridRetriever):
    async def retrieve_with_context(self, query, context, layers, top_k):
        augmented_query = self._augment_query(query, context)
        results = await self.retrieve(augmented_query, layers, top_k * 2)
        return self._rerank_with_context(results, context, top_k)
    
    def _augment_query(self, query, context):
        parts = [query]
        if "current_task" in context:
            parts.append(f"task: {context['current_task']}")
        if "recent_tools" in context:
            parts.append(f"tools: {', '.join(context['recent_tools'][-5:])}")
        if "current_url" in context:
            parts.append(f"url: {context['current_url']}")
        return " | ".join(parts)
    
    def _rerank_with_context(self, results, context, top_k):
        scored = []
        for entry in results:
            score = 0
            if "recent_tools" in context:
                entry_tools = entry.metadata.get("tools", [])
                common = set(entry_tools) & set(context["recent_tools"])
                score += len(common) * 0.1
            if "current_task" in context:
                task_kw = context["current_task"].lower().split()
                text = json.dumps(entry.content).lower()
                score += sum(1 for kw in task_kw if kw in entry_text) * 0.05
            # Recency boost
            age = (datetime.utcnow() - entry.accessed_at).total_seconds()
            if age < 3600:
                score += 0.1
            scored.append((score, entry))
        
        scored.sort(key=lambda x: -x[0])
        return [e for _, e in scored[:top_k]]
```

## Semantic Retriever (Pure Vector)

```python
class SemanticRetriever:
    def __init__(self, vector_store, embedder, top_k=10):
        self.vector_store = vector_store
        self.embedder = embedder
        self.top_k = top_k
    
    async def retrieve(self, query, namespace=None, filters=None):
        embedding = await self.embedder.embed(query)
        results = await self.vector_store.search(
            embedding, top_k=self.top_k,
            namespace=namespace, filter=filters
        )
        return results
    
    async def add_document(self, content, metadata=None, namespace=None):
        embedding = await self.embedder.embed(content)
        doc_id = hashlib.sha256(content.encode()).hexdigest()[:16]
        await self.vector_store.add(
            doc_id, embedding,
            metadata={**(metadata or {}), "content": content},
            namespace=namespace
        )
        return doc_id
```

## Workflow Compilation

```python
async def compile_workflow(self, task_history) -> Optional[MemoryEntry]:
    successful = [e for e in task_history 
                 if e.metadata.get("outcome") == "success" and e.metadata.get("plan")]
    
    if len(successful) < 2:
        return None
    
    patterns = self._find_common_patterns(successful)
    
    if patterns:
        return await self.store(
            MemoryLayer.PROCEDURAL,
            content={"patterns": patterns, "source_tasks": [e.id for e in successful]},
            metadata={"type": "compiled_workflow", "confidence": 0.8},
            tags=["workflow", "compiled"],
        )
```

## Memory Lifecycle

```python
async def cleanup_expired(self) -> Dict[MemoryLayer, int]:
    results = {}
    for layer in MemoryLayer:
        count = await self.store.cleanup_expired(layer)
        results[layer] = count
    return results
```

## Configuration

```python
@dataclass
class MemoryConfig:
    working_ttl_seconds: int = 3600
    episodic_ttl_days: int = 30
    app_state_ttl_days: int = 7
    max_working_entries: int = 100
    max_episodic_entries: int = 10000
    max_semantic_entries: int = 100000
    max_procedural_entries: int = 1000
    enable_vector_search: bool = True
    vector_dimension: int = 1536

@dataclass
class RetrievalConfig:
    keyword_weight: float = 0.4
    vector_weight: float = 0.4
    metadata_weight: float = 0.2
    rrf_k: int = 60
    max_results_per_layer: int = 50
    min_score_threshold: float = 0.01
```

## Storage Backends

### InMemoryStore (Development)
```python
class InMemoryStore(MemoryStore):
    def __init__(self):
        self._data = defaultdict(dict)
```

### PostgreSQL + pgvector (Production)
```python
class PostgresStore(MemoryStore):
    def __init__(self, pool, vector_dim=1536):
        self.pool = pool
        self.vector_dim = vector_dim
    
    async def store(self, layer, entry):
        # Upsert with vector embedding
        pass
    
    async def search(self, layer, query, top_k, filters):
        # Hybrid: keyword (tsvector) + vector (pgvector) + metadata
        # RRF fusion
        pass
```

## Usage

```python
memory = await create_memory_system(use_vector=True)

# Store
await memory.store(
    layer=MemoryLayer.EPISODIC,
    content={"task": "research AI companies", "result": "found 50"},
    metadata={"outcome": "success", "plan": {...}},
    tags=["research", "ai"],
)

# Retrieve
results = await memory.search(
    query="AI companies funding",
    layers=[MemoryLayer.EPISODIC, MemoryLayer.SEMANTIC],
    top_k=10,
)

# Learn preference
await memory.learn_preference("user123", {
    "correction": "prefer CSV over JSON",
    "context": "data export",
})

# Get preferences
prefs = await memory.get_user_preferences("user123")

# Compile workflow from history
workflow = await memory.compile_workflow(task_history)
```

## Performance

| Operation | In-Memory | PostgreSQL + pgvector |
|-----------|-----------|----------------------|
| Store | ~1ms | ~5ms |
| Keyword Search | ~5ms | ~15ms |
| Vector Search | N/A | ~50ms |
| Hybrid Search | ~10ms | ~30ms |
| Compile Workflow | ~50ms | ~100ms |

## Best Practices

1. **Layer appropriately** - Working for transient, Episodic for history, Semantic for knowledge
2. **Tag generously** - Enables filtering and discovery
3. **Set TTLs** - Prevent unbounded growth
4. **Use vector search** - For semantic similarity
5. **Compile workflows** - Reuse successful patterns
6. **Learn preferences** - Personalize over time