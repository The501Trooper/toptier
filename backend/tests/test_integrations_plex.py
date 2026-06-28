import respx
from httpx import Response


@respx.mock
def test_connect_plex_succeeds_with_valid_server(auth_client):
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(200, json={}))
    resp = auth_client.post(
        "/api/integrations/plex/connection",
        json={"server_url": "https://plex.example:32400", "token": "tok"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"connected": True, "server_url": "https://plex.example:32400"}


@respx.mock
def test_connect_plex_rejects_invalid_credentials(auth_client):
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(401))
    resp = auth_client.post(
        "/api/integrations/plex/connection",
        json={"server_url": "https://plex.example:32400", "token": "bad"},
    )
    assert resp.status_code == 400


def test_get_plex_connection_when_not_connected(auth_client):
    resp = auth_client.get("/api/integrations/plex/connection")
    assert resp.json() == {"connected": False, "server_url": None}


@respx.mock
def test_get_plex_connection_never_returns_token(auth_client):
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(200, json={}))
    auth_client.post(
        "/api/integrations/plex/connection",
        json={"server_url": "https://plex.example:32400", "token": "supersecret"},
    )
    resp = auth_client.get("/api/integrations/plex/connection")
    body = resp.json()
    assert body["connected"] is True
    assert "token" not in body
    assert "supersecret" not in resp.text


@respx.mock
def test_disconnect_plex_removes_connection(auth_client):
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(200, json={}))
    auth_client.post(
        "/api/integrations/plex/connection",
        json={"server_url": "https://plex.example:32400", "token": "tok"},
    )
    resp = auth_client.delete("/api/integrations/plex/connection")
    assert resp.status_code == 200

    after = auth_client.get("/api/integrations/plex/connection")
    assert after.json()["connected"] is False


def test_list_sections_requires_connection(auth_client):
    resp = auth_client.get("/api/integrations/plex/sections")
    assert resp.status_code == 400


@respx.mock
def test_list_sections_returns_movie_and_show_sections(auth_client):
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(200, json={}))
    auth_client.post(
        "/api/integrations/plex/connection",
        json={"server_url": "https://plex.example:32400", "token": "tok"},
    )
    respx.get("https://plex.example:32400/library/sections").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Directory": [
                        {"key": "1", "title": "Movies", "type": "movie"},
                        {"key": "2", "title": "Music", "type": "artist"},
                    ]
                }
            },
        )
    )
    resp = auth_client.get("/api/integrations/plex/sections")
    assert resp.status_code == 200
    assert resp.json() == [{"key": "1", "title": "Movies", "type": "movie"}]
