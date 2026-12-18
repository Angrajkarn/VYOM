# Memory Engine API Reference

Complete reference for VYOM's multi-layer memory system.

## MemoryEngine

```python
from packages.memory_engine import create_memory_system, MultiLayerMemory, MemoryLayer

memory = await create_memory_system(use_vector=True)
```

## MemoryLayer

```python
class MemoryLayer(Enum):
    WORKING = "working"       # Current task context (TTL: 1hr)
    EPISODIC = "episodic"     # Task history (TTL: 30d)
    SEMANTIC = "semantic"     # Knowledge base (persistent)
    PROCEDURAL = "procedural" # Compiled workflows (persistent)
    PREFERENCE = "preference" # User patterns (persistent)
    APP_STATE = "app_state"   # UI state snapshots (TTL: 7d)
```

## MemoryEntry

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

## MultiLayerMemory

```python
class MultiLayerMemory:
    def __init__(self, store: MemoryStore, config: MemoryConfig, vector_store=None):
        ...
    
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
        """Store entry in specified layer. Returns entry ID."""
    
    async def retrieve(self, layer: MemoryLayer, entry_id: str) -> Optional[MemoryEntry]:
        """Retrieve entry by ID. Updates access stats."""
    
    async def search(
        self,
        query: str,
        layers: Optional[List[MemoryLayer]] = None,
        filters: Optional[Dict] = None,
        top_k: int = 10,
        use_vector: bool = True,
    ) -> List[MemoryEntry]:
        """Hybrid search: keyword + vector + metadata + RRF fusion."""
    
    async def get_layer_stats(self, layer: MemoryLayer) -> Dict[str, Any]:
        """Get statistics for a layer."""
    
    async def cleanup_expired(self) -> Dict[MemoryLayer, int]:
        """Remove expired entries. Returns count per layer."""
    
    async def compile_workflow(self, task_history: List[MemoryEntry]) -> Optional[MemoryEntry]:
        """Extract procedural workflow from successful task history."""
    
    async def learn_preference(self, user_id: str, correction: Dict[str, Any]) -> str:
        """Learn user preference from correction."""
    
    async def get_user_preferences(self, user_id: str) -> List[MemoryEntry]:
        """Get learned preferences for user."""
    
    async def save_app_state(self, state: Dict[str, Any], tags: Optional[List[str]] = None) -> str:
        """Save application UI state snapshot."""
    
    async def get_recent_app_states(self, limit: int = 10) -> List[MemoryEntry]:
        """Get recent application state snapshots."""
```

## MemoryConfig

```python
@dataclass
class MemoryConfig:
    working_ttl_seconds: int = 3600           # 1 hour
    episodic_ttl_days: int = 30               # 30 days
    app_state_ttl_days: int = 7               # 7 days
    max_working_entries: int = 100
    max_episodic_entries: int = 10000
    max_semantic_entries: int = 100000
    max_procedural_entries: int = 1000
    enable_vector_search: bool = True
    vector_dimension: int = 1536
```

## HybridRetriever

```python
@dataclass
class RetrievalConfig:
    keyword_weight: float = 0.4
    vector_weight: float = 0.4
    metadata_weight: float = 0.2
    rrf_k: int = 60
    max_results_per_layer: int = 50
    min_score_threshold: float = 0.01

class HybridRetriever:
    def __init__(self, memory_system: MultiLayerMemory, config: RetrievalConfig):
        ...
    
    async def retrieve(
        self,
        query: str,
        layers: Optional[List[str]] = None,
        filters: Optional[Dict] = None,
        top_k: int = 10,
    ) -> List[MemoryEntry]:
        """Main retrieval entry point with hybrid scoring."""
    
    async def _vector_search(self, layer, query, filters) -> List[MemoryEntry]:
        """Vector similarity search."""
    
    def _compute_keyword_score(self, query: str, entry: MemoryEntry) -> float:
        """TF-IDF style keyword scoring."""
    
    def _compute_metadata_score(self, query: str, entry: MemoryEntry, filters) -> float:
        """Metadata filter scoring."""
    
    def _rank_results(self, results: List[SearchResult], query: str) -> List[SearchResult]:
        """RRF + weighted combination ranking."""
```

## SearchResult

```python
@dataclass
class SearchResult:
    entry: MemoryEntry
    keyword_score: float = 0.0
    vector_score: float = 0.0
    metadata_score: float = 0.0
    combined_score: float = 0.0
    layer: str = ""
    method: str = ""
```

## ContextAwareRetriever

```python
class ContextAwareRetriever(HybridRetriever):
    async def retrieve_with_context(
        self,
        query: str,
        context: Dict[str, Any],
        layers: Optional[List[str]] = None,
        top_k: int = 10,
    ) -> List[MemoryEntry]:
        """Retrieve with conversation/task context awareness."""
    
    def _augment_query(self, query: str, context: Dict) -> str:
        """Augment query with context."""
    
    def _rerank_with_context(self, results, context, top_k) -> List[MemoryEntry]:
        """Re-rank with context awareness."""
```

## SemanticRetriever

```python
class SemanticRetriever:
    def __init__(self, vector_store, embedder, top_k=10):
        ...
    
    async def retrieve(
        self,
        query: str,
        namespace: Optional[str] = None,
        filters: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        """Pure semantic/vector retrieval."""
    
    async def add_document(
        self,
        content: str,
        metadata: Optional[Dict] = None,
        namespace: Optional[str] = None,
    ) -> str:
        """Add document to knowledge base."""
```

## Factory Functions

```python
async def create_memory_system(
    use_vector: bool = False,
    vector_config: Optional[Dict] = None,
) -> MultiLayerMemory:
    """Factory for memory system."""

async def create_retriever(
    memory_system: MultiLayerMemory,
    config: Optional[RetrievalConfig] = None,
) -> HybridRetriever:
    """Factory for hybrid retriever."""
```

## Usage Examples

### Basic Usage
```python
memory = await create_memory_system(use_vector=True)

# Store
await memory.store(
    layer=MemoryLayer.EPISODIC,
    content={"task": "research AI", "result": "found 50 companies"},
    metadata={"outcome": "success", "duration": 30},
    tags=["research", "ai"],
)

# Retrieve
entry = await memory.retrieve(MemoryLayer.EPISODIC, entry_id)

# Search
results = await memory.search(
    query="AI companies funding",
    layers=[MemoryLayer.EPISODIC, MemoryLayer.SEMANTIC],
    top_k=10,
)

# Learn preference
await memory.learn_preference("user123", {"correction": "prefer CSV over JSON"})

# Compile workflow
workflow = await memory.compile_workflow(task_history)
```

### Context-Aware Retrieval
```python
retriever = ContextAwareRetriever(memory_system)

results = await retriever.retrieve_with_context(
    query="how to scrape",
    context={"current_task": "web scraping", "recent_tools": ["page", "extract"]},
    top_k=10,
)
```

## Vector Store Interface

```python
class VectorStore:
    async def add(self, doc_id: str, embedding: List[float], metadata: Dict, namespace: str = None):
        ...
    
    async def search(self, embedding: List[float], top_k: int, namespace: str = None, filter: Dict = None):
        ...
    
    async def delete(self, doc_id: str, namespace: str = None):
        ...
```

## SemanticRetriever

```python
retriever = SemanticRetriever(vector_store, embedder, top_k=10)

results = await retriever.retrieve(
    query="how to scrape websites",
    namespace="web-scraping",
    filters={"source": "documentation"}
)

await retriever.add_document(
    content="Use Playwright for dynamic sites...",
    metadata={"source": "docs", "topic": "web-scraping"},
    namespace="web-scraping",
)
```

## Best Practices

1. **Choose right layer** - Working for transient, Episodic for history, Semantic for knowledge
2. **Tag generously** - Enables filtering and discovery
3. **Use vector search** - For semantic similarity
4. **Compile workflows** - Reuse successful patterns
5. **Learn preferences** - Personalize over time
6. **Set appropriate TTLs** - Prevent unbounded growth
6. **Use context-aware retrieval** - Better relevance