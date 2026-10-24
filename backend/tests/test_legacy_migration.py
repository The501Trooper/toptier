from sqlalchemy import create_engine, inspect, text
from sqlmodel import Session, SQLModel, select

from app.legacy_migration import (
    migrate_active_session_schema,
    migrate_collection_parent,
    migrate_legacy_user_media_stats,
)
from app.models import Collection, CollectionItem, MediaItem, MediaSource, MediaType, User


def test_migrate_legacy_user_media_stats_creates_collections(tmp_path):
    db_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db_path}")
    SQLModel.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS usermediastats (id INTEGER PRIMARY KEY, user_id INTEGER, "
                "media_item_id INTEGER, elo_rating FLOAT, match_count INTEGER, not_experienced BOOLEAN)"
            )
        )

    with Session(engine) as session:
        user = User(username="legacy", password_hash="x")
        item = MediaItem(title="Old Movie", media_type=MediaType.movie, source=MediaSource.manual)
        session.add(user)
        session.add(item)
        session.commit()
        session.refresh(user)
        session.refresh(item)
        user_id, item_id = user.id, item.id

    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO usermediastats (user_id, media_item_id, elo_rating, match_count, not_experienced) "
                "VALUES (:user_id, :media_item_id, 1620.0, 4, 0)"
            ),
            {"user_id": user_id, "media_item_id": item_id},
        )

    migrate_legacy_user_media_stats(engine)

    inspector = inspect(engine)
    assert "usermediastats" not in inspector.get_table_names()

    with Session(engine) as session:
        collections = session.exec(select(Collection).where(Collection.user_id == user_id)).all()
        assert len(collections) == 1
        assert collections[0].name == "Movies"
        items = session.exec(
            select(CollectionItem).where(CollectionItem.collection_id == collections[0].id)
        ).all()
        assert len(items) == 1
        assert items[0].elo_rating == 1620.0
        assert items[0].match_count == 4


def test_migrate_is_a_noop_when_no_legacy_table(tmp_path):
    db_path = tmp_path / "fresh.db"
    engine = create_engine(f"sqlite:///{db_path}")
    SQLModel.metadata.create_all(engine)
    migrate_legacy_user_media_stats(engine)  # must not raise


def test_migrate_active_session_schema_drops_stale_table(tmp_path):
    db_path = tmp_path / "stale_session.db"
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE activesession (id INTEGER PRIMARY KEY, user_id INTEGER, "
                "media_type_filter TEXT, tag_filter TEXT, current_pair_item_ids TEXT, updated_at TEXT)"
            )
        )

    migrate_active_session_schema(engine)

    inspector = inspect(engine)
    assert "activesession" not in inspector.get_table_names()

    # create_db_and_tables() would now recreate it with the current schema
    SQLModel.metadata.create_all(engine)
    inspector = inspect(engine)
    columns = {col["name"] for col in inspector.get_columns("activesession")}
    assert "collection_id" in columns
    assert "media_type_filter" not in columns


def test_migrate_active_session_schema_is_a_noop_when_already_current(tmp_path):
    db_path = tmp_path / "current_session.db"
    engine = create_engine(f"sqlite:///{db_path}")
    SQLModel.metadata.create_all(engine)

    migrate_active_session_schema(engine)  # must not raise or drop the table

    inspector = inspect(engine)
    assert "activesession" in inspector.get_table_names()


def test_migrate_active_session_schema_is_a_noop_when_no_table(tmp_path):
    db_path = tmp_path / "empty.db"
    engine = create_engine(f"sqlite:///{db_path}")
    migrate_active_session_schema(engine)  # must not raise


def test_migrate_collection_parent_adds_the_column_and_keeps_rows(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'pre_sub.db'}")
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE collection (id INTEGER PRIMARY KEY, user_id INTEGER, name VARCHAR, "
                "media_type VARCHAR, created_at DATETIME)"
            )
        )
        conn.execute(text("INSERT INTO collection VALUES (1, 1, 'Movies', 'movie', '2026-01-01')"))

    migrate_collection_parent(engine)
    # Running again on the next startup must be a no-op.
    migrate_collection_parent(engine)

    columns = {col["name"] for col in inspect(engine).get_columns("collection")}
    assert "parent_id" in columns
    with engine.begin() as conn:
        assert conn.execute(text("SELECT name, parent_id FROM collection")).all() == [("Movies", None)]
