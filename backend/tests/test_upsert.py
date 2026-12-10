from app.ingestion.upsert import upsert_media_item


def test_upsert_creates_new_item(session):
    item = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "manual",
        "summary": "A desert planet.", "poster_url": "http://x/dune.jpg", "tags": ["scifi"],
    })
    assert item.id is not None
    assert item.summary == "A desert planet."


def test_upsert_updates_existing_item_on_matching_key(session):
    first = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex", "summary": None, "poster_url": None,
    })
    second = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex",
        "summary": "Now with a summary.", "poster_url": "http://x/dune.jpg",
    })
    assert second.id == first.id
    assert second.summary == "Now with a summary."


def test_upsert_does_not_blank_out_existing_fields(session):
    first = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex",
        "summary": "Original summary.", "poster_url": "http://x/dune.jpg",
    })
    second = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex", "summary": None, "poster_url": None,
    })
    assert second.id == first.id
    assert second.summary == "Original summary."
    assert second.poster_url == "http://x/dune.jpg"


def test_upsert_distinguishes_by_source(session):
    plex_item = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex"})
    manual_item = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "manual"})
    assert plex_item.id != manual_item.id


def test_upsert_keeps_same_named_titles_from_different_years_apart(session):
    old = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex", "year": 1984})
    new = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex", "year": 2021})
    again = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex", "year": 1984})

    assert old.id != new.id
    assert again.id == old.id


def test_reimport_with_years_splits_a_merged_double(session):
    """Saved before years existed, both Dunes collapsed into one entry. The
    first to come back with a year claims it (keeping its rankings) and the
    other gets its own."""
    merged = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex"})
    assert merged.year is None

    first = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex", "year": 1984})
    second = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex", "year": 2021})

    assert first.id == merged.id
    assert first.year == 1984
    assert second.id != merged.id
    assert second.year == 2021
