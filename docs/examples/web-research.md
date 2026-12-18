# Web Research Examples

Advanced web research and automation examples.

## Basic Web Scraping

```python
tools = {
    "page": ToolSpec(
        name="page",
        description="Fetch exact public URL",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"url": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "snapshot": ToolSpec(
        name="snapshot",
        description="Capture page screenshot + accessibility tree",
        permission=ToolPermission.BROWSER,
        input_schema={"type": "object", "properties": {"html": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "extract": ToolSpec(
        name="extract",
        description="Extract data from HTML",
        permission=ToolPermission.BROWSER,
        input_schema={"type": "object", "properties": {"html": {"type": "string"}, "selector": {"type": "string"}}},
        output_schema={"type": "object"},
    },
]
```

## Scrape Company Data

```python
urls = [
    "https://crunchbase.com/organization/openai",
    "https://crunchbase.com/organization/anthropic",
    "https://crunchbase.com/organization/google-deepmind",
]

graph = Graph(steps=[
    Step(id="fetch_0", tool="page", description="Fetch OpenAI", 
         input={"url": urls[0]}, parallel_group="fetch"),
    Step(id="fetch_1", tool="page", description="Fetch Anthropic", 
         input={"url": urls[1]}, parallel_group="fetch"),
    Step(id="fetch_2", tool="page", description="Fetch DeepMind", 
         input={"url": urls[2]}, parallel_group="fetch"),
    
    Step(id="snap_0", tool="snapshot", description="Capture OpenAI", 
         needs=["fetch_0"], input={"html": "{{fetch_0}}"}),
    Step(id="snap_1", tool="snapshot", description="Capture Anthropic", 
         needs=["fetch_1"], input={"html": "{{fetch_1}}"}),
    Step(id="snap_2", tool="snapshot", description="Capture DeepMind", 
         needs=["fetch_2"], input={"html": "{{fetch_2}}"}),
    
    Step(id="extract_0", tool="extract", description="Extract OpenAI data", 
         needs=["snap_0"], input={"selector": "[data-testid='funding']"}),
    Step(id="extract_1", tool="extract", description="Extract Anthropic data", 
         needs=["snap_1"], input={"selector": "[data-testid='funding']"}),
    Step(id="extract_2", tool="extract", description="Extract DeepMind data", 
         needs=["snap_2"], input={"selector": "[data-testid='funding']"}),
    
    Step(id="compile", tool="transform", description="Compile results", 
         needs=["extract_0", "extract_1", "extract_2"],
         input={"script": "return {openai: step_extract_0, anthropic: step_extract_1, deepmind: step_extract_2}"}),
    
    Step(id="save", tool="file", needs=["compile"],
         input={"path": "ai_funding_{{date}}.json", "content": "{{compile}}"}),
])
```

## Competitive Analysis

```python
graph = Graph(steps=[
    Step(id="search", tool="research", description="Search for competitors",
         input={"query": "AI coding assistants 2024", "max_results": 20}),
    
    Step(id="scrape", tool="page", description="Visit each result",
         needs=["search"], 
         input={"urls": "{{search.results.urls}}"}, parallel_group="scrape"),
    
    Step(id="extract", tool="extract", description="Extract pricing/features",
         needs=["scrape"],
         input={"selector": ".pricing, .features, .pricing-table"},
         parallel_group="extract"),
    
    Step(id="normalize", tool="transform", needs=["extract"],
         input={"script": "return extract.map(e => ({name: e.name, price: e.price, features: e.features}))"}),
    
    Step(id="compare", tool="transform", needs=["normalize"],
         input={"script": "return {comparison: normalize, summary: '...'}"}),
    
    Step(id="report", tool="file", needs=["compare"],
         input={"path": "competitor_analysis_{{date}}.md", "content": "{{compare}}"}),
])
```

## E-commerce Price Monitoring

```python
graph = Graph(steps=[
    Step(id="products", tool="file", description="Load product list",
         input={"path": "products.csv"}),
    
    Step(id="check_price", tool="page", description="Check product page",
         needs=["products"],
         input={"url": "{{products.url}}"}, parallel_group="price_check"),
    
    Step(id="extract_price", tool="extract", needs=["check_price"],
         input={"selector": ".price, .product-price, [data-price]"}),
    
    Step(id="compare", tool="transform", needs=["extract_price"],
         input={"script": "return {product: input.name, current: extract_price, previous: products.price, change: extract_price - products.price}"}),
    
    Step(id="alert", tool="notification", needs=["compare"],
         input={"channel": "email", "template": "Price alert: {{product}} changed from ${{previous}} to ${{current}}",
                "recipients": "alerts@company.com"},
         condition="{{compare.change != 0}}"),
    
    Step(id="update", tool="file", needs=["compare"],
         input={"path": "prices_{{date}}.csv", "content": "{{compare}}"}),
])
```

## Job Board Aggregation

```python
graph = Graph(steps=[
    Step(id="search_1", tool="page", description="Search LinkedIn",
         input={"url": "https://linkedin.com/jobs/search?keywords=python&location=remote"}),
    Step(id="search_2", tool="page", description="Search Indeed",
         input={"url": "https://indeed.com/jobs?q=python+remote"}),
    Step(id="search_3", tool="page", description="Search GitHub Jobs",
         input={"url": "https://github.com/jobs?q=python"}),
    
    Step(id="extract_1", tool="extract", needs=["search_1"],
         input={"selector": ".job-card, .job-listing, .job-item"}),
    Step(id="extract_2", tool="extract", needs=["search_2"],
         input={"selector": ".job-card, .job-listing, .job-item"}),
    Step(id="extract_3", tool="extract", needs=["search_3"],
         input={"selector": ".job-card, .job-listing, .job-item"}),
    
    Step(id="normalize", tool="transform", needs=["extract_1", "extract_2", "extract_3"],
         input={"script": "return {jobs: [...extract_1, ...extract_2, ...extract_3].map(j => ({title: j.title, company: j.company, location: j.location, url: j.url, salary: j.salary, posted: j.date}))}"}),
    
    Step(id="filter", tool="transform", needs=["normalize"],
         input={"script": "return normalize.filter(j => j.salary && j.salary.min > 100000 && j.location.includes('remote'))"}),
    
    Step(id="enrich", tool="page", description="Fetch job details",
         needs=["filter"], input={"url": "{{normalize.url}}"}, parallel_group="enrich"),
    
    Step(id="enrich_extract", tool="extract", needs=["enrich"],
         input={"selector": ".job-description, .description, .details"}),
    
    Step(id="score", tool="transform", needs=["enrich_extract"],
         input={"script": "return {jobs: enrich_extract.map(j => ({...j, score: calculateMatch(j.description)}))}"}),
    
    Step(id="export", tool="file", needs=["score"],
         input={"path": "jobs_{{date}}.csv", "content": "{{score.csv}}"}),
])
```

## Content Monitoring

```python
graph = Graph(steps=[
    Step(id="fetch", tool="page", input={"url": "https://news.ycombinator.com"}),
    Step(id="extract", tool="extract", needs=["fetch"],
         input={"selector": ".athing .titleline > a"}),
    Step(id="filter", tool="transform", needs=["extract"],
         input={"script": "return extract.filter(e => e.text.includes('AI') || e.text.includes('LLM') || e.text.includes('GPT'))"}),
    Step(id="enrich", tool="page", needs=["filter"],
         input={"url": "{{filter.url}}"}, parallel_group="enrich"),
    Step(id="extract_content", tool="extract", needs=["enrich"],
         input={"selector": ".comment-tree, .comment"}),
    Step(id="summarize", tool="transform", needs=["extract_content"],
         input={"script": "return {articles: extract_content.map(e => ({title: e.title, summary: summarize(e.content), url: e.url}))}"}),
    Step(id="notify", tool="notification", needs=["summarize"],
         input={"channel": "slack", "template": "New AI articles on HN:\n{{summarize.articles.map(a => `• ${a.title} - ${a.url}`).join('\\n')}}"}),
    Step(id="archive", tool="file", needs=["summarize"],
         input={"path": "hn_ai_{{date}}.json", "content": "{{summarize}}"}),
])
```

## Social Media Monitoring

```python
graph = Graph(steps=[
    Step(id="twitter_search", tool="page", 
         input={"url": "https://twitter.com/search?q=%23AI%20OR%20%23LLM&f=live"}),
    Step(id="tweets", tool="extract", needs=["twitter_search"],
         input={"selector": "[data-testid='tweetText']"}),
    Step(id="filter", tool="transform", needs=["tweets"],
         input={"script": "return tweets.filter(t => t.text.length > 50 && (t.text.includes('GPT') || t.text.includes('Claude') || t.text.includes('Gemini')))"}),
    Step(id="analyze", tool="transform", needs=["filter"],
         input={"script": "return {tweets: filter, sentiment: analyzeSentiment(filter), topics: extractTopics(filter)}"}),
    Step(id="report", tool="file", needs=["analyze"],
         input={"path": "social_ai_{{date}}.json", "content": "{{analyze}}"}),
])
```

## Document Processing Pipeline

```python
graph = Graph(steps=[
    Step(id="list_docs", tool="file", description="List documents",
         input={"path": "/documents/incoming"}),
    
    Step(id="process", tool="transform", needs=["list_docs"],
         input={"script": "return {files: list_docs.filter(f => f.endsWith('.pdf') || f.endsWith('.docx'))}"}),
    
    Step(id="extract_text", tool="file", description="Extract text",
         needs=["process"], parallel_group="extract",
         input={"path": "{{files.path}}", "operation": "extract_text"}),
    
    Step(id="chunk", tool="transform", needs=["extract_text"],
         input={"script": "return {chunks: extract_text.map(t => chunkText(t, 1000))}"}),
    
    Step(id="embed", tool="research", needs=["chunk"],
         input={"query": "{{chunk.text}}", "mode": "embedding"}, parallel_group="embed"),
    
    Step(id="index", tool="file", needs=["embed"],
         input={"path": "embeddings_{{date}}.json", "content": "{{embed}}"}),
    
    Step(id="cleanup", tool="file", needs=["index"],
         input={"path": "/documents/incoming", "operation": "move", "destination": "/documents/processed"}),
])
```