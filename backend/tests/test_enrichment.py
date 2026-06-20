import respx
from httpx import Response

from app.config import get_settings
from app.ingestion.enrichment import enrich_missing_metadata
from app.models import MediaItem, MediaSource, MediaType


@respx.mock
def test_enrich_fills_missing_poster_but_not_existing_summary(session, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "fake-key")
    get_settings.cache_clear()
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/abc.jpg", "overview": "From TMDb."}]})
    )

    item = MediaItem(title="Inception", media_type=MediaType.movie, source=MediaSource.manual, summary="Existing summary")
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url == "https://image.tmdb.org/t/p/w500/abc.jpg"
    assert item.summary == "Existing summary"
    get_settings.cache_clear()


@respx.mock
def test_enrich_skips_provider_without_api_key(session, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    monkeypatch.delenv("OMDB_API_KEY", raising=False)
    get_settings.cache_clear()

    item = MediaItem(title="Unknown Movie", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url is None
    assert item.summary is None
    get_settings.cache_clear()


@respx.mock
def test_enrich_book_uses_open_library_without_key(session):
    respx.get("https://openlibrary.org/search.json").mock(return_value=Response(200, json={"docs": [{"cover_i": 999}]}))

    item = MediaItem(title="Dune", media_type=MediaType.book, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url == "https://covers.openlibrary.org/b/id/999-L.jpg"


def test_enrich_skips_entirely_when_both_fields_already_present(session):
    item = MediaItem(
        title="Dune", media_type=MediaType.movie, source=MediaSource.manual,
        poster_url="http://existing/poster.jpg", summary="Existing.",
    )
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url == "http://existing/poster.jpg"
    assert item.summary == "Existing."


def test_enrich_batch_only_looks_up_items_missing_metadata(session):
    complete = MediaItem(
        title="Already Done", media_type=MediaType.book, source=MediaSource.manual,
        poster_url="http://existing/poster.jpg", summary="Existing.",
    )
    incomplete = MediaItem(title="Dune", media_type=MediaType.book, source=MediaSource.manual)
    session.add(complete)
    session.add(incomplete)
    session.commit()
    session.refresh(complete)
    session.refresh(incomplete)

    from app.ingestion.enrichment import enrich_missing_metadata_batch

    with respx.mock:
        route = respx.get("https://openlibrary.org/search.json").mock(
            return_value=Response(200, json={"docs": [{"cover_i": 555}]})
        )
        enrich_missing_metadata_batch(session, [complete, incomplete])
        assert route.call_count == 1

    assert incomplete.poster_url == "https://covers.openlibrary.org/b/id/555-L.jpg"
    assert complete.poster_url == "http://existing/poster.jpg"
