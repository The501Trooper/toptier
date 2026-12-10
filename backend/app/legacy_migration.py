from sqlalchemy import inspect, text
from sqlmodel import Session

from app.models import Collection, CollectionItem, MediaItem


def migrate_active_session_schema(engine) -> None:
    inspector = inspect(engine)
    if "activesession" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("activesession")}
    if "collection_id" in columns:
        return

    with Session(engine) as session:
        session.execute(text("DROP TABLE activesession"))
        session.commit()


def migrate_active_session_last_result(engine) -> None:
    # create_all never adds a column to a table that already exists.
    inspector = inspect(engine)
    if "activesession" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("activesession")}
    if "last_result" in columns:
        return

    with Session(engine) as session:
        session.execute(text("ALTER TABLE activesession ADD COLUMN last_result JSON"))
        session.commit()


def migrate_collection_parent(engine) -> None:
    # create_all never adds a column to a table that already exists.
    inspector = inspect(engine)
    if "collection" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("collection")}
    if "parent_id" in columns:
        return

    with Session(engine) as session:
        session.execute(text("ALTER TABLE collection ADD COLUMN parent_id INTEGER REFERENCES collection(id)"))
        session.execute(text("CREATE INDEX ix_collection_parent_id ON collection (parent_id)"))
        session.commit()


def migrate_media_item_year(engine) -> None:
    # create_all never adds a column to a table that already exists.
    inspector = inspect(engine)
    if "mediaitem" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("mediaitem")}
    if "year" in columns:
        return

    with Session(engine) as session:
        session.execute(text("ALTER TABLE mediaitem ADD COLUMN year INTEGER"))
        session.execute(text("CREATE INDEX ix_mediaitem_year ON mediaitem (year)"))
        session.commit()


def migrate_collection_item_manual_rating(engine) -> None:
    # create_all never adds a column to a table that already exists.
    inspector = inspect(engine)
    if "collectionitem" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("collectionitem")}
    if "manual_rating" in columns:
        return

    with Session(engine) as session:
        session.execute(text("ALTER TABLE collectionitem ADD COLUMN manual_rating FLOAT"))
        session.commit()


def migrate_strip_plex_tokens(engine) -> None:
    """Plex poster URLs used to embed the account's token; remove it."""
    from app.posters import strip_plex_token

    inspector = inspect(engine)
    if "mediaitem" not in inspector.get_table_names():
        return

    with Session(engine) as session:
        rows = session.execute(
            text("SELECT id, poster_url FROM mediaitem WHERE lower(poster_url) LIKE '%x-plex-token=%'")
        ).all()
        for item_id, poster_url in rows:
            session.execute(
                text("UPDATE mediaitem SET poster_url = :url WHERE id = :id"),
                {"url": strip_plex_token(poster_url), "id": item_id},
            )
        session.commit()


def migrate_legacy_user_media_stats(engine) -> None:
    inspector = inspect(engine)
    if "usermediastats" not in inspector.get_table_names():
        return

    with Session(engine) as session:
        rows = session.exec(
            text("SELECT user_id, media_item_id, elo_rating, match_count, not_experienced FROM usermediastats")
        ).all()

        collection_ids: dict[tuple[int, str], int] = {}
        for user_id, media_item_id, elo_rating, match_count, not_experienced in rows:
            item = session.get(MediaItem, media_item_id)
            if item is None:
                continue
            key = (user_id, item.media_type.value)
            if key not in collection_ids:
                name = item.media_type.value.capitalize() + "s"
                collection = Collection(user_id=user_id, name=name, media_type=item.media_type)
                session.add(collection)
                session.commit()
                session.refresh(collection)
                collection_ids[key] = collection.id

            session.add(
                CollectionItem(
                    collection_id=collection_ids[key],
                    media_item_id=media_item_id,
                    elo_rating=elo_rating,
                    match_count=match_count,
                    not_experienced=bool(not_experienced),
                )
            )
        session.commit()
        session.execute(text("DROP TABLE usermediastats"))
        session.commit()
