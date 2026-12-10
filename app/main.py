from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from app.answering import AnsweringError, ask_model, provider_status
from app.ingestion import IngestionError, sync_sitemap
from app.seed import load_seed_articles
from app.store import KnowledgeStore, meaningful_tokens


logger = logging.getLogger(__name__)
APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR.parent / ".env")
store = KnowledgeStore()
sync_lock = threading.Lock()
sync_state_lock = threading.Lock()
sync_state = {
    "status": "idle",
    "message": "Ready",
    "result": None,
}


def _set_sync_state(**updates) -> None:
    with sync_state_lock:
        sync_state.update(updates)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.initialize()
    load_seed_articles(store)
    yield


app = FastAPI(
    title="Knowledge Brain MVP",
    description="A small, cited support-answer API with human feedback.",
    version="0.1.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=1000)


class FeedbackRequest(BaseModel):
    question: str = Field(min_length=5, max_length=1000)
    answer: str = Field(min_length=8, max_length=5000)
    task_id: str | None = None


class SyncRequest(BaseModel):
    limit: int = Field(default=8, ge=1, le=25)


def _needs_human(question: str, sources: list[dict]) -> bool:
    terms = set(meaningful_tokens(question))
    if not terms or not sources:
        return True
    required_overlap = max(1, int(len(terms) * 0.2 + 0.999))
    return max(source["overlap"] for source in sources) < required_overlap


def _run_sync(limit: int) -> None:
    if not sync_lock.acquire(blocking=False):
        _set_sync_state(status="error", message="A sync is already running.")
        return
    try:
        _set_sync_state(
            status="running", message="Reading the support sitemap.", result=None
        )

        def update_progress(index: int, total: int, url: str) -> None:
            _set_sync_state(
                status="running",
                message=f"Fetching page {index} of {total}: {url.rsplit('/', 1)[-1]}",
            )

        result = sync_sitemap(store, limit=limit, on_progress=update_progress)
        _set_sync_state(status="complete", message="Sync finished.", result=result)
    except IngestionError as exc:
        logger.warning("Knowledge sync failed: %s", exc)
        _set_sync_state(status="error", message=str(exc), result=None)
    finally:
        sync_lock.release()


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(APP_DIR / "static" / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", **provider_status()}


@app.get("/api/stats")
def stats() -> dict:
    return store.stats()


@app.get("/api/tasks")
def tasks() -> dict:
    return {"tasks": store.open_expert_tasks()}


@app.post("/api/ask")
def ask(request: AskRequest) -> dict:
    started = time.perf_counter()
    sources = store.search(request.question, limit=5)
    if _needs_human(request.question, sources):
        task_id = store.create_expert_task(request.question)
        return {
            "answer": (
                "I could not find enough relevant evidence in the current knowledge "
                "base. This question has been sent to a human expert."
            ),
            "sources": [],
            "needs_human": True,
            "task_id": task_id,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "token_usage": {"input_tokens": 0, "output_tokens": 0},
        }

    try:
        result, token_usage = ask_model(request.question, sources)
    except AnsweringError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    latency_ms = round((time.perf_counter() - started) * 1000)
    if not result["can_answer"]:
        task_id = store.create_expert_task(request.question)
        return {
            "answer": result["answer"],
            "sources": [],
            "needs_human": True,
            "task_id": task_id,
            "latency_ms": latency_ms,
            "token_usage": token_usage,
        }

    cited = set(result["cited_source_ids"])
    return {
        "answer": result["answer"],
        "sources": [
            {
                "id": str(source["id"]),
                "title": source["title"],
                "url": source["source_url"],
            }
            for source in sources
            if str(source["id"]) in cited
        ],
        "needs_human": False,
        "task_id": None,
        "latency_ms": latency_ms,
        "token_usage": token_usage,
    }


@app.post("/api/feedback")
def feedback(request: FeedbackRequest) -> dict:
    try:
        store.save_expert_answer(request.question, request.answer, request.task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Open expert task was not found.") from exc
    return {"saved": True, "message": "Expert answer added to the knowledge base."}


@app.post("/api/sync", status_code=202)
def start_sync(request: SyncRequest, background_tasks: BackgroundTasks) -> dict:
    with sync_state_lock:
        if sync_state["status"] in {"queued", "running"}:
            raise HTTPException(status_code=409, detail="A sync is already running.")
        sync_state.update(status="queued", message="Sync queued.", result=None)
    background_tasks.add_task(_run_sync, request.limit)
    return {"status": "queued", "limit": request.limit}


@app.get("/api/sync/status")
def sync_status() -> dict:
    with sync_state_lock:
        return dict(sync_state)
