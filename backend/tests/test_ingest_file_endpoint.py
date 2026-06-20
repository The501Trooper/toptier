def test_ingest_json_file(auth_client):
    payload = b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]'
    resp = auth_client.post(
        "/api/ingest/file", files={"file": ("list.json", payload, "application/json")}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 1
    assert body["errors"] == []


def test_ingest_txt_file_with_default_media_type(auth_client):
    payload = b"Dune\nFoundation"
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.txt", payload, "text/plain")},
        data={"default_media_type": "book"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 2


def test_ingest_file_partial_success_reports_errors(auth_client):
    payload = b'[{"title": "Dune", "media_type": "book"}, {"title": "Missing Type"}]'
    resp = auth_client.post(
        "/api/ingest/file", files={"file": ("list.json", payload, "application/json")}
    )
    body = resp.json()
    assert len(body["imported"]) == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["line"] == 2


def test_ingest_file_rejects_unsupported_extension(auth_client):
    resp = auth_client.post(
        "/api/ingest/file", files={"file": ("list.csv", b"a,b,c", "text/csv")}
    )
    assert resp.status_code == 400
