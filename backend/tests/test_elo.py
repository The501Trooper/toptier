import math

from app.elo import apply_match_result, expected_score, k_factor


def test_expected_score_equal_ratings_is_half():
    assert math.isclose(expected_score(1500, 1500), 0.5)


def test_expected_score_favors_higher_rating():
    assert expected_score(1600, 1400) > 0.5
    assert expected_score(1400, 1600) < 0.5


def test_k_factor_tiers():
    assert k_factor(0) == 40
    assert k_factor(4) == 40
    assert k_factor(5) == 20
    assert k_factor(19) == 20
    assert k_factor(20) == 10
    assert k_factor(100) == 10


def test_apply_match_result_equal_ratings_provisional():
    new_winner, new_loser = apply_match_result(1500, 0, 1500, 0)
    assert math.isclose(new_winner, 1520.0)
    assert math.isclose(new_loser, 1480.0)
