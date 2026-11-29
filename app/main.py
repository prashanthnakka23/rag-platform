"""rag-platform — API surface.

What works today: /health, /metrics, and the full metric surface the project is
about. /ingest and /query are declared and return 501. See the README for an
honest account of what is and is not built.

The metric definitions in app/metrics.py are the substance of this repository.
The serving path is not built yet, and this module does not pretend otherwise.
"""

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from app.metrics import EMPTY_RETRIEVAL, QUERY_DURATION  # noqa: F401  (registers all metrics)

app = FastAPI(title="rag-platform", version="0.1.0")

NOT_BUILT = {
    "/ingest": "chunking, embedding and the pgvector insert are not implemented",
    "/query": "retrieval, prompt assembly and generation are not implemented",
}


class Query(BaseModel):
    question: str
    top_k: int | None = None


@app.get("/health")
def health() -> dict[str, object]:
    """Liveness only. This says the process is up, not that retrieval works."""
    return {"status": "ok", "serving": False}


@app.get("/metrics")
def metrics() -> Response:
    """Prometheus exposition.

    Every metric in app/metrics.py is registered and exported from the first
    scrape, at zero. That is deliberate: a metric that only appears once it has
    a value is a metric your alert rules cannot reference until the first
    incident, which is the worst possible moment to discover it is missing.
    """
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def _not_built(path: str) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={
            "error": "not_implemented",
            "endpoint": path,
            "detail": NOT_BUILT[path],
            "what_does_work": "GET /health and GET /metrics",
        },
    )


@app.post("/ingest")
async def ingest(file: UploadFile = File(...)) -> Response:
    return _not_built("/ingest")


@app.post("/query")
async def query(q: Query) -> Response:
    """Not built. Deliberately records no metrics.

    An earlier version of this function wrapped three empty blocks in
    QUERY_DURATION.labels(stage=...).time(). That timed nothing and wrote a
    near-zero observation into the latency histogram on every call, so
    rag_query_duration_seconds_count climbed while no query was ever served.

    In a repository whose whole argument is that the signal everyone watches
    cannot tell working from broken, shipping a latency metric that reports
    healthy for work that never happened was the exact failure being argued
    against. An unbuilt stage records nothing.
    """
    return _not_built("/query")
