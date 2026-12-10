"""Carry watched/played status from Plex and Steam onto skipped titles.

Status only ever flows one way: a platform saying a title was watched or
played puts it back into the rankings. A platform saying it wasn't never
skips anything already in a collection, because it may have been watched
somewhere else, at the cinema, or on another account. The one exception is
an import's opt-in "skip what I haven't seen", and that only touches titles
the import has just added.
"""

from sqlmodel import Session, select

from app.models import Collection, CollectionItem, MediaItem, MediaType


def title_key(title: str, media_type: MediaType | str, year: int | None = None) -> tuple[str, str, int | None]:
    """Titles are matched by name, medium and year, not by source, so a movie
    added by search or restored from a backup is still recognised as the one
    Plex reports."""
    medium = media_type.value if isinstance(media_type, MediaType) else media_type
    return title.strip().casefold(), medium, year


def _is_watched(key: tuple[str, str, int | None], watched: set[tuple[str, str, int | None]]) -> bool:
    # When either side lacks a year, a name match is all there is to go on.
    title, medium, year = key
    if year is None:
        return any(w[:2] == (title, medium) for w in watched)
    return key in watched or (title, medium, None) in watched


def apply_import_statuses(
    session: Session,
    collection_id: int,
    imported: list[tuple[MediaItem, bool]],
    newly_added: set[int],
    skip_unwatched: bool,
) -> None:
    links = {
        link.media_item_id: link
        for link in session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection_id)).all()
    }
    for item, watched in imported:
        link = links.get(item.id)
        if link is None:
            continue
        if watched and link.not_experienced:
            link.not_experienced = False
        elif not watched and skip_unwatched and item.id in newly_added:
            link.not_experienced = True
        else:
            continue
        session.add(link)
    session.commit()


def unskip_watched(
    session: Session, user_id: int, media_types: set[MediaType], watched: set[tuple[str, str, int | None]]
) -> list[str]:
    """Un-skip every watched title across the user's collections of these
    media types, sub-collections included; return the titles brought back."""
    rows = session.exec(
        select(CollectionItem, MediaItem)
        .join(Collection, Collection.id == CollectionItem.collection_id)
        .where(Collection.user_id == user_id)
        .where(Collection.media_type.in_(media_types))
        .where(CollectionItem.media_item_id == MediaItem.id)
        .where(CollectionItem.not_experienced == True)  # noqa: E712
    ).all()

    restored: set[str] = set()
    for link, item in rows:
        if _is_watched(title_key(item.title, item.media_type, item.year), watched):
            link.not_experienced = False
            session.add(link)
            restored.add(item.title)
    session.commit()
    return sorted(restored)
