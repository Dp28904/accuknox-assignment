# Assignment 2 – LLMs, Chatbots and Vector Databases

**Candidate:** Deep Jatinbhai Patel

Where I mention numbers or behaviour, they come from my own project for this application, **[RAG Guard](https://github.com/Dp28904/rag-guard)**: a RAG chatbot with layered defenses against prompt injection and data leakage, tested against a real open-source model (`llama3.2:3b`).

---

## 1. Self-rating

Scale: **A** = can code independently, **B** = can code under supervision, **C** = little or no understanding.

| Area | Rating | Why |
|---|---|---|
| **LLM** | **A** | Built and shipped LLM features in production: an LLM-based taxonomy enrichment service (OpenAI), a RAG financial assistant with citations, and RAG Guard (prompt design, LLM-as-a-judge, provider abstraction over OpenAI/Ollama, evaluation). |
| **AI** (applied AI systems: search, retrieval, agents) | **A** | Built Aavak, a production hybrid search and recommendation service: BM25 + vector search, BGE-M3/CLIP embeddings, weighted Reciprocal Rank Fusion and cross-encoder reranking. |
| **ML** (classical machine learning) | **B** | Built a fraud-detection model with scikit-learn (feature engineering, class imbalance, ROC-AUC/F1). Comfortable with the workflow; I'd want review on model choice and validation for production use. |
| **Deep Learning** | **B** | I use pretrained deep models daily (embedding models, cross-encoders, LLMs) and understand transformers, attention and fine-tuning conceptually, but I have not trained or fine-tuned a network end to end in production. |

---

## 2. Key architectural components of an LLM chatbot

### High-level approach

An LLM on its own knows nothing about your company and follows whatever text it is given. A production chatbot is mostly **the system around the model**: getting it the right information, controlling what goes in and out, and measuring whether it works.

```mermaid
flowchart LR
    U[User / UI] --> GW[API gateway<br/>auth, rate limits]
    GW --> IG[Input guard<br/>injection check, PII redaction]
    IG --> ORC[Orchestrator]
    ORC <--> MEM[(Conversation memory<br/>Redis)]
    ORC --> RET[Retriever<br/>hybrid search + rerank]
    RET <--> VDB[(Vector DB<br/>+ keyword index)]
    RET --> RG[Retrieval guard<br/>drop poisoned chunks, redact PII]
    RG --> PB[Prompt builder<br/>system rules + context + history]
    PB --> LLM[LLM<br/>OpenAI / local model]
    LLM <--> TOOLS[Tools / function calling<br/>allow-listed, least privilege]
    LLM --> OG[Output guard<br/>leak check, link filter, PII]
    OG --> U
    OG -.-> OBS[(Logs, traces, evals,<br/>user feedback)]

    subgraph Ingestion [Offline ingestion pipeline]
      D[Documents] --> L[Load + clean] --> C[Chunk] --> E[Embed] --> VDB
      L --> S[Scan for injection + PII<br/>before indexing]
    end
```

### The components

| # | Component | What it does | Key decisions |
|---|---|---|---|
| 1 | **Client + API layer** | Chat UI (streaming), REST/WebSocket API, authentication, rate limiting | Stream tokens for perceived speed; identify the user so retrieval can respect their permissions |
| 2 | **Ingestion pipeline** (offline) | Load documents → clean → **chunk** → **embed** → store in a vector DB | Chunk size (≈300–800 tokens, split on headings/paragraphs); metadata (source, date, owner, access level); re-index when documents change |
| 3 | **Retriever** | Finds the most relevant chunks for a question | **Hybrid search** (keyword BM25 + vector) because vectors miss exact terms like IDs and error codes; **reranking** with a cross-encoder; a **minimum relevance score** so unrelated chunks aren't stuffed in |
| 4 | **Conversation memory** | Keeps context across turns | Short-term window + summarisation of older turns; stored per session (e.g. Redis) |
| 5 | **Prompt builder** | Combines system rules + retrieved context + history + question | Clear delimiters around untrusted context; instructions to answer only from context and cite sources |
| 6 | **LLM** | Generates the answer | Behind a provider abstraction (switch OpenAI ↔ local model with config); temperature ~0 for factual answers; timeouts and retries |
| 7 | **Tools / function calling** (optional) | Lets the bot act: search tickets, create a request | Allow-list of tools, least-privilege credentials, human confirmation for risky actions |
| 8 | **Guardrails** | Input, retrieval and output checks | See below; this is where most real-world failures happen |
| 9 | **Observability and evaluation** | Logs, traces, cost/latency, quality and safety evals, user feedback | A fixed evaluation set run on every change; track answer accuracy, attack success rate and false-positive rate |

### Guardrails: the part most designs skip

In my project, the unprotected bot was compromised by **4 of 5** attacks with a real model, including a case where a **poisoned document hijacked an unrelated question** (asking about refunds leaked a secret token and a customer's phone number). The model's own safety was not enough. It refused the obvious attack but fell for slightly reworded ones.

What worked was **defense in depth**. Each layer covers what the others miss:

| Layer | Purpose |
|---|---|
| **Input check** | Weighted rules + an LLM judge to catch injection and jailbreak attempts |
| **Retrieval check** | Scan retrieved chunks and remove injected text, since an attack can sit inside a *document* (indirect prompt injection) |
| **DLP** | Redact emails, phone numbers, keys and IDs in the context, so the model can't leak data it never sees |
| **Output check** | Block system-prompt leaks; remove markdown images and links to unknown domains, which are used to exfiltrate data |
| **Least privilege** | Don't put secrets in prompts; retrieval respects the user's access level |

Tested one at a time, **no single layer was enough**. For example, the output check alone stopped attacks only by refusing a normal user's answer. Together they stopped every attack while still answering normal questions.

### Approach to building one
1. **Define scope and data**: which questions, which documents, who can see what.
2. **Build the simplest RAG baseline** and an **evaluation set** (normal questions + attacks) before optimising.
3. **Improve retrieval first** (chunking, hybrid search, reranking), since most wrong answers are retrieval failures, not model failures.
4. **Add guardrails and measure** both attack success rate and false positives, because a guard that blocks normal users is also a failure.
5. **Ship with observability**, then keep growing the evaluation set from real failures.

---

## 3. Vector databases

### What they are

An **embedding model** turns text (or images) into a list of numbers, a **vector**, such that texts with similar *meaning* get vectors that are close together. "How do I reset my password?" and "I forgot my login" end up near each other even though they share no words.

A **vector database** stores these vectors and quickly finds the ones closest to a query vector. Similarity is measured with **cosine similarity**, dot product or Euclidean distance.

```
"How do I reset my password?"  ──embed──▶  [0.12, -0.40, 0.88, ...]  ──nearest neighbours──▶  top-k chunks
```

### Why a normal database isn't enough
Comparing the query with every stored vector (exact search) is too slow at millions of vectors. Vector DBs use **Approximate Nearest Neighbour (ANN)** indexes that trade a tiny bit of accuracy for big speed gains:

| Index | Idea | Trade-off |
|---|---|---|
| **HNSW** | Multi-layer graph; search hops from coarse to fine neighbours | Fast and accurate; uses more memory. The default in most DBs |
| **IVF** | Cluster vectors; search only the nearest clusters | Less memory; accuracy depends on how many clusters are searched |
| **PQ / quantization** | Compress vectors (e.g. float32 → int8 or binary) | Much less memory; slight accuracy loss, often recovered by re-scoring |

What separates a vector *database* from a vector *index library* (like FAISS):
- **Metadata filtering**: e.g. "only documents for tenant X, severity ≥ high, last 30 days", applied *during* search
- **Hybrid search**: combine vector similarity with keyword (BM25/sparse) matching
- CRUD, persistence, replication, access control, snapshots

### Comparison

| | **Qdrant** | **pgvector** | **Pinecone** | **Milvus** | **Chroma** | **Elasticsearch** |
|---|---|---|---|---|---|---|
| Type | Open source, Rust | Postgres extension | Managed SaaS | Open source, distributed | Open source, embedded | Search engine + kNN |
| Self-host / on-prem | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| Filtering during search | ✅ strong | ✅ (SQL) | ✅ | ✅ | Basic | ✅ |
| Hybrid (keyword + vector) | ✅ sparse + dense | Manual (with full-text search) | ✅ | ✅ | Limited | ✅ BM25 native |
| Multi-tenancy | Payload-based tenants | Row-level security | Namespaces | Partitions | Collections | Index per tenant / filters |
| Best for | Production RAG needing filters, self-hosting | Already on Postgres, moderate scale | No ops team, data may leave your network | Billions of vectors | Prototypes | Existing ES stack, keyword-heavy search |

### My choice for a defined problem

**Problem:** an **AI security assistant for a SOC team** (similar to AccuKnox's "AI SOC triage"). Analysts ask questions like *"Have we seen this exploit pattern before, and what was the fix?"*. The assistant searches past alerts, incident reports, runbooks and CVE descriptions for **many enterprise customers**.

**Requirements**
1. **Strict tenant isolation**: customer A's incidents must never appear in customer B's answers.
2. **Self-hosted / on-prem**: security customers (including government) often can't send data to a third-party SaaS.
3. **Exact identifiers matter**: queries contain CVE IDs, process names and IPs (`CVE-2024-3094`, `/usr/sbin/sshd`) that pure vector search handles poorly.
4. **Rich filters**: severity, time range, cluster, workload.
5. **Scale**: tens of millions of chunks, growing continuously.

**Choice: Qdrant**

| Requirement | How Qdrant meets it |
|---|---|
| Tenant isolation | Every point carries a `tenant_id` payload; it is indexed as a tenant key and applied as a **mandatory filter at search time**, enforced server-side by the API layer, never left to the LLM |
| Self-hosted | Open source (Apache 2.0); runs as a container or cluster on-prem |
| Exact identifiers | **Hybrid search**: dense vectors for meaning plus sparse (keyword-style) vectors for exact terms like CVE IDs, fused into one ranking |
| Filters | Payload indexes on severity, timestamp and cluster, applied *during* the HNSW search, not after it, so results stay complete |
| Scale and cost | Sharding, replication, and quantization to cut memory use |

**Why not the others here?**
- **Pinecone:** excellent managed service, but data leaves the customer's network, which is a deal-breaker for many security customers.
- **pgvector:** I would choose it if the data were small (up to a few million vectors) and already in Postgres, where row-level security gives tenant isolation for free. At tens of millions of vectors with heavy filtering, a dedicated engine is easier to tune.
- **Chroma:** great for prototypes, not built for multi-tenant production clusters.
- **Milvus:** strong at billion-scale, but heavier to operate than this problem needs.

**Personal experience:** I used Qdrant in production for Aavak (hybrid search with BGE-M3 embeddings fused with Elasticsearch BM25 using weighted RRF), and in RAG Guard (in local mode, for zero-setup testing). One lesson from RAG Guard applies directly here: **retrieval is part of the attack surface**. A poisoned document that gets indexed is served to every user who asks a related question, so documents should be scanned for injected instructions and sensitive data **before indexing**, not only at answer time.
