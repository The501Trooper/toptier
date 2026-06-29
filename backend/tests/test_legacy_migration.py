from sqlalchemy import create_engine, inspect, text
from sqlmodel import Session, SQLModel, select

from app.legacy_migration import migrate_legacy_user_media_stats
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
