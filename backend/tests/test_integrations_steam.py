import respx
from httpx import Response

RESOLVE = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/"
OWNED = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"
STEAM_ID = "76561197960265729"


def _mock_ok(games=None):
    respx.get(RESOLVE).mock(return_value=Response(200, json={"response": {"steamid": STEAM_ID, "success": 1}}))
    respx.get(OWNED).mock(
        return_value=Response(200, json={"response": {"game_count": 0, "games": games or []}})
    )


@respx.mock
def test_connect_resolves_a_vanity_name_and_stores_the_id(auth_client):
    _mock_ok()

    resp = auth_client.post(
        "/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "key"}
    )

    assert resp.status_code == 200
    assert resp.json() == {"connected": True, "steam_id": STEAM_ID, "profile_input": "example_user"}


@respx.mock
def test_connection_is_reported_after_connecting(auth_client):
    _mock_ok()
    auth_client.post("/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "key"})

    resp = auth_client.get("/api/integrations/steam/connection")

    assert resp.json()["connected"] is True
    assert resp.json()["steam_id"] == STEAM_ID


def test_connection_is_absent_before_connecting(auth_client):
    resp = auth_client.get("/api/integrations/steam/connection")
    assert resp.json()["connected"] is False


@respx.mock
def test_disconnect_removes_the_connection(auth_client):
    _mock_ok()
    auth_client.post("/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "key"})

    assert auth_client.delete("/api/integrations/steam/connection").status_code == 200
    assert auth_client.get("/api/integrations/steam/connection").json()["connected"] is False


@respx.mock
def test_connect_rejects_an_unknown_profile(auth_client):
    respx.get(RESOLVE).mock(return_value=Response(200, json={"response": {"success": 42}}))

    resp = auth_client.post(
        "/api/integrations/steam/connection", json={"profile": "nobody-here", "api_key": "key"}
    )

    assert resp.status_code == 400
    assert "No Steam profile found" in resp.json()["detail"]


@respx.mock
def test_connect_explains_a_private_profile_rather_than_accepting_it(auth_client):
    respx.get(RESOLVE).mock(return_value=Response(200, json={"response": {"steamid": STEAM_ID, "success": 1}}))
    respx.get(OWNED).mock(return_value=Response(200, json={"response": {}}))

    resp = auth_client.post(
        "/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "key"}
    )

    # Connecting checks the library up front so this fails here, with a reason,
    # rather than silently importing nothing later.
    assert resp.status_code == 400
    assert "Public" in resp.json()["detail"]


@respx.mock
def test_connect_reports_a_rejected_api_key(auth_client):
    respx.get(RESOLVE).mock(return_value=Response(403))

    resp = auth_client.post(
        "/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "bad"}
    )

    assert resp.status_code == 400
    assert "rejected" in resp.json()["detail"].lower()


def test_steam_endpoints_require_auth(client):
    assert client.get("/api/integrations/steam/connection").status_code == 401
    assert client.post("/api/integrations/steam/connection", json={"profile": "x"}).status_code == 401


@respx.mock
def test_import_requires_a_connection(auth_client, make_collection):
    games = make_collection("Games", "game")

    resp = auth_client.post("/api/ingest/steam", json={"collection_id": games})

    assert resp.status_code == 400
    assert "No Steam profile connected" in resp.json()["detail"]


@respx.mock
def test_import_applies_the_minimum_playtime(auth_client, make_collection):
    games = make_collection("Games", "game")
    _mock_ok(
        games=[
            {"appid": 620, "name": "Portal 2", "playtime_forever": 300},
            {"appid": 10, "name": "Counter-Strike", "playtime_forever": 0},
        ]
    )
    auth_client.post("/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "key"})

    resp = auth_client.post(
        "/api/ingest/steam", json={"collection_id": games, "min_playtime_minutes": 60}
    )

    assert resp.status_code == 200
    assert [item["title"] for item in resp.json()] == ["Portal 2"]
