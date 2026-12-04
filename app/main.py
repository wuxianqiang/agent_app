from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from pydantic import BaseModel, Field

from deepagents import create_deep_agent
from deepagents.middleware.summarization import SummarizationMiddleware

from app.conversations import (
    backend_for,
    create_thread,
    ensure_thread_owned,
    touch_thread,
)
from app.security import current_user_id

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "20000"))


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: UUID | None = None


class ChatResponse(BaseModel):
    thread_id: str
    output: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Keep one checkpointer connection pool for the lifetime of the API process.
    with PostgresSaver.from_conn_string(DATABASE_URL) as checkpointer:
        checkpointer.setup()
        app.state.checkpointer = checkpointer
        yield


app = FastAPI(
    title="Multi-user DeepAgents API",
    version="1.0.0",
    lifespan=lifespan,
)


def _model() -> ChatOpenAI:
    kwargs = {
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "api_key": os.getenv("OPENAI_API_KEY"),
        "temperature": 0,
    }
    base_url = os.getenv("OPENAI_BASE_URL")
    if base_url:
        kwargs["base_url"] = base_url
    return ChatOpenAI(**kwargs)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    user_id: Annotated[str, Depends(current_user_id)],
) -> ChatResponse:
    if len(payload.message) > MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=413, detail="Message is too long")

    if payload.thread_id is None:
        thread_id = create_thread(DATABASE_URL, user_id)
    else:
        thread_id = str(payload.thread_id)
        ensure_thread_owned(DATABASE_URL, user_id, thread_id)

    backend = backend_for(DATABASE_URL, user_id, thread_id)
    model = _model()

    # Passing backend enables DeepAgents filesystem tools. Summarization writes
    # conversation-history artifacts through the same isolated backend.
    agent = create_deep_agent(
        model=model,
        backend=backend,
        middleware=[
            SummarizationMiddleware(model=model, backend=backend),
        ],
        checkpointer=app.state.checkpointer,
    )

    config = {"configurable": {"thread_id": thread_id}}
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": payload.message}]},
        config=config,
    )

    touch_thread(DATABASE_URL, thread_id)
    messages = result.get("messages", [])
    output = ""
    for message in reversed(messages):
        if getattr(message, "type", None) == "ai" and getattr(message, "content", None):
            content = message.content
            if isinstance(content, str):
                output = content
            else:
                output = str(content)
            break

    return ChatResponse(thread_id=thread_id, output=output)
