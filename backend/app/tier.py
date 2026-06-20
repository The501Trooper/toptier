def get_tier(elo_rating: float) -> str:
    if elo_rating > 1800:
        return "S"
    if elo_rating >= 1600:
        return "A"
    if elo_rating >= 1400:
        return "B"
    if elo_rating >= 1200:
        return "C"
    return "D"
