# Multi-user Web Agent (FastAPI + DeepAgents + PostgreSQL + S3)

A minimal multi-user Web Agent API. Each conversation receives a tenant-scoped PostgreSQL + S3 virtual filesystem. No shell or code-execution sandbox is configured.

## Architecture

- FastAPI verifies an upstream JWT and derives the user ID from `sub`.
- A server-owned conversation table binds each `thread_id` to its owner.
- The VFS tenant key is `{user_id}:{thread_id}`, so users and conversations cannot see one another's files.
- PostgreSQL stores metadata; S3-compatible storage stores UTF-8 file bodies.
- DeepAgents provides filesystem tools and summarization. The app does not expose command or script execution.
- LangGraph's PostgreSQL checkpointer persists conversation state.

## Prerequisites

- Python 3.11+
- PostgreSQL 13+
- An S3-compatible object store and an existing bucket
- An OpenAI-compatible API key (the example uses ChatOpenAI)
- An identity provider that issues JWTs with a `sub` claim

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `DATABASE_URL`, S3 credentials, `OPENAI_API_KEY`, and `JWT_SECRET` in `.env`.
`S3_ENDPOINT_URL` must be the S3 API endpoint, not the provider's dashboard URL.

Initialize the application tables:

```bash
python -m app.init_db
```

Start the API:

```bash
uvicorn app.main:app --reload
```

Health check: `GET http://localhost:8000/health`.

## Chat API

Send a bearer JWT from your identity provider:

```http
POST /api/chat
Authorization: Bearer <JWT>
Content-Type: application/json
```

```json
{
  "message": "Create /workspace/hello.txt with the text Hello, then read it back.",
  "thread_id": null
}
```

The first request can omit `thread_id`; the API creates one and returns it. Send that ID on later requests to continue the conversation. The server checks ownership on every request. Never trust a user ID or tenant ID supplied in the request body.

## File isolation

The backend tenant scope is derived only from the verified JWT subject and the server-validated thread ID:

```python
tenant_id = f"{user_id}:{thread_id}"
backend = PostgresS3Backend(tenant_id=tenant_id)
```

The existing VFS schema uses `(tenant_id, path)` uniqueness. This gives every conversation its own virtual namespace. If you later want user-level files shared across conversations, add a separate user-scoped backend and expose it through an explicit routing/permission policy.

## Security notes

- Configure JWT verification against your real identity provider; rotate `JWT_SECRET` and never use the development fallback in production.
- Enforce HTTPS, request limits, upload limits, rate limits, and audit logging at the deployment boundary.
- Do not expose S3 credentials to the browser.
- Do not add `LocalShellBackend` or a sandbox backend unless you intentionally introduce code execution.
- The VFS backend currently stores UTF-8 text files. Treat uploaded documents as untrusted input.
- This starter uses a simple conversation ownership table; production systems should add retention, deletion, and account lifecycle handling.

## Project layout

- `app/main.py`: FastAPI application and chat endpoint
- `app/security.py`: JWT authentication
- `app/conversations.py`: thread ownership and tenant-scoped backend factory
- `app/init_db.py`: schema initialization
- `postgres_s3_backend.py`: copied VFS implementation from the companion repository
- `schema.sql`: application conversation table (VFS table is initialized by the companion backend)

## Related repository

[VFS backend](https://github.com/wuxianqiang/postgres_s3_vfs)
