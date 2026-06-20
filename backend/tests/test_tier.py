from app.tier import get_tier


def test_tier_boundaries():
    assert get_tier(1801) == "S"
    assert get_tier(1800) == "A"
    assert get_tier(1600) == "A"
    assert get_tier(1599) == "B"
    assert get_tier(1400) == "B"
    assert get_tier(1399) == "C"
    assert get_tier(1200) == "C"
    assert get_tier(1199) == "D"
