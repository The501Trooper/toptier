def expected_score(rating_a: float, rating_b: float) -> float:
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def k_factor(match_count: int) -> int:
    if match_count < 5:
        return 40
    if match_count < 20:
        return 20
    return 10


def apply_match_result(
    winner_rating: float,
    winner_match_count: int,
    loser_rating: float,
    loser_match_count: int,
) -> tuple[float, float]:
    expected_winner = expected_score(winner_rating, loser_rating)
    expected_loser = expected_score(loser_rating, winner_rating)
    new_winner = winner_rating + k_factor(winner_match_count) * (1 - expected_winner)
    new_loser = loser_rating + k_factor(loser_match_count) * (0 - expected_loser)
    return new_winner, new_loser
