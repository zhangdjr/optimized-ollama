from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class JobCreate(BaseModel):
    model: str = Field(..., description="Ollama model name, e.g., 'llama3' or 'qwen2' ")
    prompt: str = Field(..., description="Prompt to generate with the model")
    options: Optional[dict[str, Any]] = Field(
        default=None,
        description="Optional Ollama generation options (temperature, top_p, etc.)",
    )


class Job(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    status: JobStatus = Field(default=JobStatus.queued)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # input
    model: str
    prompt: str
    options: Optional[dict[str, Any]] = None

    # output
    result: Optional[str] = None
    error: Optional[str] = None


class JobList(BaseModel):
    items: list[Job]
    total: int
