import json as jsonlib

from app.export import to_json, to_markdown
from app.schemas import LeaderboardEntry, LeaderboardRead


def _entry(title, elo, tier, tags):
    return LeaderboardEntry(
        id=1, title=title, media_type="movie", poster_url=None,
        elo_rating=elo, match_count=1, tier=tier, tags=tags,
    )


def test_to_markdown_formats_table():
    board = LeaderboardRead(ranked=[_entry("Dune", 1850, "S", ["scifi"])], not_experienced=[])
    md = to_markdown(board)
    assert "| 1 | Dune |  | movie | 1850 | S | scifi |" in md


def test_to_json_only_includes_ranked():
    board = LeaderboardRead(
        ranked=[_entry("Dune", 1850, "S", ["scifi"])],
        not_experienced=[_entry("Unseen", 1500, "B", [])],
    )
    data = jsonlib.loads(to_json(board))
    assert len(data) == 1
    assert data[0]["title"] == "Dune"


def test_export_endpoint_markdown(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    auth_client.post("/api/media", json={"title": "Dune", "media_type": "movie", "tags": ["scifi"], "collection_id": collection_id})
    resp = auth_client.get("/api/export", params={"format": "markdown", "collection_id": collection_id})
    assert resp.status_code == 200
    assert "Dune" in resp.text


def test_export_endpoint_json(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    auth_client.post("/api/media", json={"title": "Dune", "media_type": "movie", "tags": ["scifi"], "collection_id": collection_id})
    resp = auth_client.get("/api/export", params={"format": "json", "collection_id": collection_id})
    assert resp.status_code == 200
    assert resp.json()[0]["title"] == "Dune"
