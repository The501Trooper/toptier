import json

from app.schemas import LeaderboardRead


def to_markdown(leaderboard: LeaderboardRead) -> str:
    lines = ["| Rank | Title | Year | Media Type | Elo | Tier | Tags |", "|---|---|---|---|---|---|---|"]
    for rank, entry in enumerate(leaderboard.ranked, start=1):
        media_type = entry.media_type.value if hasattr(entry.media_type, "value") else entry.media_type
        lines.append(
            f"| {rank} | {entry.title} | {entry.year or ''} | {media_type} | "
            f"{entry.elo_rating:.0f} | {entry.tier} | {', '.join(entry.tags)} |"
        )
    return "\n".join(lines)


def to_json(leaderboard: LeaderboardRead) -> str:
    return json.dumps(
        [
            {
                "rank": rank,
                "title": e.title,
                "year": e.year,
                "media_type": e.media_type.value if hasattr(e.media_type, "value") else e.media_type,
                "elo_rating": e.elo_rating,
                "tier": e.tier,
                "tags": e.tags,
            }
            for rank, e in enumerate(leaderboard.ranked, start=1)
        ],
        indent=2,
    )
