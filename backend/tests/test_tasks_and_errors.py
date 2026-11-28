"""Background task queue and provider-failure handling."""
import base64

from app.core.security import hash_password
from app.models.user import User
from app.services import document_service
from app.tasks.handlers import extract_document, get_handler
from app.tasks.queue import get_task, submit


async def _make_user(session, email="tasks@example.com") -> User:
    user = User(email=email, hashed_password=hash_password("strongpassword123"), full_name="Task User")
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def test_background_extraction_task_completes(session, resume_text):
    user = await _make_user(session)
    document, _ = await document_service.save_document(
        session, user.id, filename="resume.txt", content_type="text/plain",
        content=resume_text.encode(), kind="resume")

    task = await submit(session, user_id=user.id, task_type="extract_document",
                        payload={"document_id": document.id}, handler=extract_document)

    assert task.status == "completed"
    assert task.progress == 100
    assert task.result["document_id"] == document.id

    stored = await get_task(session, user.id, task.id)
    assert stored is not None and stored.status == "completed"

    # Another user must not see the task.
    other = await _make_user(session, "other-tasks@example.com")
    assert await get_task(session, other.id, task.id) is None


async def test_unknown_task_handler_raises():
    try:
        get_handler("not-a-task")
    except ValueError as exc:
        assert "Unknown task type" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")


async def test_undecryptable_credential_reported(client, auth, session):
    from sqlalchemy import select

    from app.models.ai import AiProvider

    created = (await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "openai", "name": "Broken key", "api_key": "sk-valid-key-123"})).json()
    row = (await session.execute(select(AiProvider).where(AiProvider.id == created["id"]))).scalar_one()
    row.api_key_encrypted = base64.urlsafe_b64encode(b"x" * 80).decode()
    await session.commit()

    response = await client.post(f"/api/v1/providers/{created['id']}/test", headers=auth)
    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert "decrypt" in response.json()["message"].lower()


async def test_provider_error_is_normalized(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    monkeypatch.setattr(conftest.MockProvider, "fail_with", "auth")
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": "Python, FastAPI, PostgreSQL. " * 3})
    assert response.status_code == 502
    body = response.json()
    assert body["error"]["code"] == "provider_auth_error"
    assert "request_id" in body["error"]
