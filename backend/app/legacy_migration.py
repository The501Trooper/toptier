from sqlalchemy import inspect, text
from sqlmodel import Session

from app.models import Collection, CollectionItem, MediaItem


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
