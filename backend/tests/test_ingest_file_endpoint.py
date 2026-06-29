def test_ingest_json_file(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    payload = b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]'
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", payload, "application/json")},
        data={"collection_id": str(collection_id)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 1
    assert body["errors"] == []


def test_ingest_txt_file_with_default_media_type(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    payload = b"Dune\nFoundation"
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.txt", payload, "text/plain")},
        data={"default_media_type": "book", "collection_id": str(collection_id)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 2


def test_ingest_file_partial_success_reports_errors(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    payload = b'[{"title": "Dune", "media_type": "book"}, {"title": "Missing Type"}]'
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", payload, "application/json")},
        data={"collection_id": str(collection_id)},
    )
    body = resp.json()
    assert len(body["imported"]) == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["line"] == 2


def test_ingest_file_rejects_unsupported_extension(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.csv", b"a,b,c", "text/csv")},
        data={"collection_id": str(collection_id)},
    )
    assert resp.status_code == 400
