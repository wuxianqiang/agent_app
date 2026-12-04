from __future__ import annotations

import uuid

import psycopg
from fastapi import HTTPException

from postgres_s3_backend import PostgresS3Backend


def create_thread(database_url: str, user_id: str) -> str:
    thread_id = str(uuid.uuid4())
    with psycopg.connect(database_url) as conn:
        conn.execute(
            "INSERT INTO agent_conversations (thread_id, user_id) VALUES (%s, %s)",
            (thread_id, user_id),
        )
    return thread_id


def ensure_thread_owned(database_url: str, user_id: str, thread_id: str) -> None:
    with psycopg.connect(database_url) as conn:
        row = conn.execute(
            "SELECT 1 FROM agent_conversations WHERE thread_id=%s AND user_id=%s",
            (thread_id, user_id),
        ).fetchone()
        if row is None:
            # Do not disclose whether another user's thread exists.
            raise HTTPException(status_code=404, detail="Conversation not found")


def touch_thread(database_url: str, thread_id: str) -> None:
    with psycopg.connect(database_url) as conn:
        conn.execute(
            "UPDATE agent_conversations SET updated_at=NOW() WHERE thread_id=%s",
            (thread_id,),
        )


def backend_for(database_url: str, user_id: str, thread_id: str) -> PostgresS3Backend:
    # The caller has already verified ownership. This namespace is server-derived.
    return PostgresS3Backend(
        database_url=database_url,
        tenant_id=f"{user_id}:{thread_id}",
    )
