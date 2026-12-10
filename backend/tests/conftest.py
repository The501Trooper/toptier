import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.db import get_session
from app.main import app


@pytest.fixture(autouse=True)
def poster_cache_dir(tmp_path, monkeypatch):
    """Keep cached posters out of the working directory."""
    from app import posters

    directory = tmp_path / "posters"
    directory.mkdir()
    monkeypatch.setattr(posters, "cache_dir", lambda: directory)
    return directory


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="auth_client")
def auth_client_fixture(client):
    client.post("/api/auth/register", json={"username": "tester", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "tester", "password": "secret123"})
    return client


@pytest.fixture(name="make_collection")
def make_collection_fixture(auth_client):
    def _make(name: str, media_type: str):
        resp = auth_client.post("/api/collections", json={"name": name, "media_type": media_type})
        return resp.json()["id"]

    return _make
