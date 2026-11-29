# rag-platform

**A metrics design for RAG serving, with a runnable skeleton. The retrieval path
is not built.**

That sentence is at the top because the rest of this is worth reading only if you
know what you are looking at. `docker compose up` gets you a service that
exposes the full metric surface and returns 501 from `/ingest` and `/query`.

Built by [Prashanth Nakka](https://www.linkedin.com/in/prashanthnakka) — five
years operating production data platforms, now pointed at LLM infrastructure.

## Why it exists

Five years on call for data pipelines. The thing that broke was almost never the
transformation logic. It was a dependency firing early, a schema drifting, a job
slowing until it missed its window.

LLM systems fail the same way, and the usual RAG write-up ignores it. **A
retrieval service returns 200 whether it found the right chunk or garbage.** HTTP
status cannot tell working from broken here, and neither can latency. That gap is
what this repository is about.

So the metrics came first, before the serving path. That ordering is the opinion
being expressed, not an accident of scheduling.

## The metrics

`app/metrics.py` is the substance. Every one of these is registered and exported
from the first scrape:

| Metric | What it catches |
|---|---|
| `rag_query_duration_seconds{stage}` | Which stage is slow. Knowing a request took 900ms is useless; knowing 700ms of it was generation is actionable. |
| `rag_retrieval_score` | Histogram of top-1 similarity. A shift in this distribution is the earliest signal retrieval quality moved, and it moves before anyone complains. |
| `rag_retrieved_chunks_used` | Chunks that cleared the threshold and entered the prompt. Consistently below `top_k` means paying to retrieve context the model discards. |
| `rag_tokens_total{kind}` | Cost per query, before the invoice. |
| `rag_empty_retrieval_total` | Queries where nothing crossed the threshold. The silent failure: the endpoint still returns 200 and the model still answers, from nothing. |
| `rag_ingested_chunks_total` | Chunks written to the store. |

**They export at zero rather than appearing on first use.** A metric that
materialises only once it has a value is a metric your alert rules cannot
reference until the first incident, which is the worst possible moment to find
out it is missing.

## A bug worth keeping in the record

An earlier version of `/query` wrapped three empty blocks:

```python
with QUERY_DURATION.labels(stage="embed").time():
    pass
```

That timed nothing and wrote a near-zero observation into the latency histogram
on every call. `rag_query_duration_seconds_count` climbed past zero while no
query had ever been served. The dashboard would have shown a fast, healthy
service that did not exist.

In a repository whose entire argument is that the signal everyone watches cannot
tell working from broken, shipping a latency metric that reported healthy for
work that never happened was the exact failure being argued against. An unbuilt
stage now records nothing.

## What is built, and what is not

| | |
|---|---|
| `GET /health` | works — liveness only, and it says `"serving": false` |
| `GET /metrics` | works — full Prometheus exposition |
| `POST /ingest` | **501.** Chunking, embedding and the pgvector insert are not written |
| `POST /query` | **501.** Retrieval, prompt assembly and generation are not written |
| pgvector schema | real — `deploy/initdb.sql`, `vector(384)` with an ivfflat index |
| Docker Compose | real — pgvector/pg16 with a healthcheck, plus the API container |
| Grafana dashboard | **not here.** The metric names above are what it would be built from |
| Kubernetes, Terraform | **not here** |

No roadmap table in this README. The previous one carried dates that expired on
1 November and sat there afterwards claiming work was in progress. A date in a
README is a promise that rots on a schedule; the table above is checkable
against the repository at any time.

## Running it

```bash
cp .env.example .env
docker compose up -d

curl localhost:8000/health
# {"status":"ok","serving":false}

curl localhost:8000/metrics | grep '^rag_'
# all six metric families, at zero

curl -s -XPOST localhost:8000/query \
  -H 'content-type: application/json' -d '{"question":"anything"}'
# 501 {"error":"not_implemented", ...}
```

The 501 is the honest response. It was a 500 traceback until recently, which is
what an unhandled `NotImplementedError` gets you.

## Decisions that are real

**pgvector on Postgres, not a dedicated vector store.** Postgres is already in
every stack I would deploy into. A separate vector database is a second thing to
operate, back up and upgrade, for no gain at this corpus size. The honest open
question is where that stops being true, and I do not know the number yet.

**Local embeddings** (`all-MiniLM-L6-v2`, 384 dims). No per-call cost, no rate
limit, reproducible across runs. Swappable behind one interface.

**Thresholds in config, not code.** `CHUNK_SIZE`, `TOP_K`,
`SIMILARITY_THRESHOLD` live in `.env.example` because they are the knobs that
actually get turned, and burying them in source means they get turned by editing
source.

## Open questions

Genuinely open, not rhetorical:

- What chunk size wins here, and does the answer change by document type?
- At what corpus size does pgvector stop being the obvious choice?
- **Does top-1 similarity correlate with answer quality at all**, or is
  `rag_retrieval_score` measuring something that feels meaningful and is not?
  That one matters most, because the drift-detection argument rests on it.
- Real cost per query once embeddings, storage and generation are all counted?

Answering the third needs a labeled eval set and the serving path built, which is
the next real work on this repository.

## Related

- [what-changed](https://github.com/prashanthnakka23/what-changed) — root-cause
  analysis that ranks what changed, not what looks similar
- [fde-preflight](https://github.com/prashanthnakka23/fde-preflight) — find out
  what breaks in a customer environment before you promise a date
- [gpu-truth](https://github.com/prashanthnakka23/gpu-truth) — alerting on GPU
  metrics that report healthy while the hardware sits idle

Same argument in all four: the signal everyone watches cannot tell working from
broken. Build the one that can.

## License

MIT
