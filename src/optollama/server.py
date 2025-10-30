from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime, timezone
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException

from .config import config
from .schemas import Job, JobCreate, JobList, JobStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_app() -> FastAPI:
    app = FastAPI(title="Optimized Ollama Job Server", version="0.1.0")

    # in-memory state
    app.state.jobs = {}  # type: dict[UUID, Job]
    app.state.queue = asyncio.Queue()  # type: asyncio.Queue[UUID]
    app.state.worker_task = None

    @app.on_event("startup")
    async def _startup() -> None:
        app.state.worker_task = asyncio.create_task(_worker(app))

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        worker = app.state.worker_task
        if worker is not None:
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker

    @app.post("/jobs", response_model=Job, status_code=202)
    async def schedule_job(payload: JobCreate) -> Job:
        job = Job(model=payload.model, prompt=payload.prompt, options=payload.options)
        app.state.jobs[job.id] = job
        await app.state.queue.put(job.id)
        return job

    @app.get("/jobs/{job_id}", response_model=Job)
    async def get_job(job_id: UUID) -> Job:
        job = app.state.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job

    @app.get("/jobs", response_model=JobList)
    async def list_jobs() -> JobList:
        items = list(app.state.jobs.values())
        return JobList(items=items, total=len(items))

    return app


async def _worker(app: FastAPI) -> None:
    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, read=120.0)) as client:
        while True:
            job_id: UUID = await app.state.queue.get()
            job: Job | None = app.state.jobs.get(job_id)
            if job is None:
                app.state.queue.task_done()
                continue

            # update to running
            job.status = JobStatus.running
            job.updated_at = _utcnow()
            app.state.jobs[job.id] = job

            try:
                payload = {
                    "model": job.model,
                    "prompt": job.prompt,
                    # disable streaming to get one-shot response
                    "stream": False,
                }
                if job.options:
                    payload["options"] = job.options

                resp = await client.post(config.ollama_base_url + "/api/generate", json=payload)
                resp.raise_for_status()
                data = resp.json()

                # Ollama returns { response: str, ... }
                job.result = data.get("response")
                job.status = JobStatus.completed
                job.updated_at = _utcnow()
            except Exception as exc:  # noqa: BLE001 - bubble any client/server errors into job
                job.error = str(exc)
                job.status = JobStatus.failed
                job.updated_at = _utcnow()
            finally:
                # persist back (in-memory)
                app.state.jobs[job.id] = job
                app.state.queue.task_done()


# FastAPI discovers this when run via `uvicorn optollama.server:app`
app = create_app()
