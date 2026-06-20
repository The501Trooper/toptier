def test_register_then_login_sets_cookie(client):
    resp = client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    assert resp.status_code == 201
    assert resp.json()["username"] == "alice"

    resp = client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    assert resp.status_code == 200
    assert "access_token" in resp.cookies


def test_duplicate_register_fails(client):
    client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    resp = client.post("/api/auth/register", json={"username": "bob", "password": "other"})
    assert resp.status_code == 400


def test_me_requires_auth(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401

    client.post("/api/auth/register", json={"username": "carol", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "carol", "password": "secret123"})
    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json()["username"] == "carol"


def test_logout_clears_cookie(client):
    client.post("/api/auth/register", json={"username": "dave", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "dave", "password": "secret123"})
    resp = client.post("/api/auth/logout")
    assert resp.status_code == 200
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
