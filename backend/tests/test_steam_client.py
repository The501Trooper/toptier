import pytest
import respx
from httpx import Client, Response

from app.ingestion.steam_client import (
    SteamProfileNotFoundError,
    SteamProfilePrivateError,
    fetch_owned_games,
    resolve_profile,
)

RESOLVE_URL = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/"
OWNED_URL = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"

STEAM_ID = "76561197960265729"


@respx.mock
def test_resolve_profile_accepts_a_bare_steamid():
    # A 17-digit id needs no lookup, so no request should go out at all.
    with Client() as client:
        assert resolve_profile(client, "key", STEAM_ID) == STEAM_ID
    assert not respx.calls


@respx.mock
def test_resolve_profile_resolves_a_vanity_name():
    respx.get(RESOLVE_URL).mock(
        return_value=Response(200, json={"response": {"steamid": STEAM_ID, "success": 1}})
    )
    with Client() as client:
        assert resolve_profile(client, "key", "example_user") == STEAM_ID


@respx.mock
@pytest.mark.parametrize(
    "profile",
    [
        "https://steamcommunity.com/id/example_user/",
        "https://steamcommunity.com/id/example_user",
        "steamcommunity.com/id/example_user/",
    ],
)
def test_resolve_profile_accepts_a_full_vanity_url(profile):
    route = respx.get(RESOLVE_URL).mock(
        return_value=Response(200, json={"response": {"steamid": STEAM_ID, "success": 1}})
    )
    with Client() as client:
        assert resolve_profile(client, "key", profile) == STEAM_ID
    # The vanity name must be extracted from the URL, not sent whole.
    assert route.calls.last.request.url.params["vanityurl"] == "example_user"


@respx.mock
def test_resolve_profile_accepts_a_full_profiles_url():
    with Client() as client:
        assert resolve_profile(client, "key", f"https://steamcommunity.com/profiles/{STEAM_ID}/") == STEAM_ID
    assert not respx.calls


@respx.mock
def test_resolve_profile_raises_when_the_vanity_name_is_unknown():
    respx.get(RESOLVE_URL).mock(return_value=Response(200, json={"response": {"success": 42}}))
    with Client() as client:
        with pytest.raises(SteamProfileNotFoundError):
            resolve_profile(client, "key", "nobody-here")


@respx.mock
def test_fetch_owned_games_returns_the_games_list():
    respx.get(OWNED_URL).mock(
        return_value=Response(
            200,
            json={
                "response": {
                    "game_count": 2,
                    "games": [
                        {"appid": 620, "name": "Portal 2", "playtime_forever": 300},
                        {"appid": 413150, "name": "Stardew Valley", "playtime_forever": 0},
                    ],
                }
            },
        )
    )
    with Client() as client:
        games = fetch_owned_games(client, "key", STEAM_ID)

    assert [g["name"] for g in games] == ["Portal 2", "Stardew Valley"]


@respx.mock
def test_fetch_owned_games_asks_for_app_names_and_free_games():
    route = respx.get(OWNED_URL).mock(
        return_value=Response(200, json={"response": {"game_count": 0, "games": []}})
    )
    with Client() as client:
        fetch_owned_games(client, "key", STEAM_ID)

    params = route.calls.last.request.url.params
    # Without include_appinfo the response carries appids but no names.
    assert params["include_appinfo"] == "1"
    assert params["include_played_free_games"] == "1"
    assert params["steamid"] == STEAM_ID


@respx.mock
def test_fetch_owned_games_distinguishes_a_private_profile_from_an_empty_one():
    # Steam answers a private profile with an empty object rather than an
    # error, which otherwise reads as "this account owns nothing".
    respx.get(OWNED_URL).mock(return_value=Response(200, json={"response": {}}))
    with Client() as client:
        with pytest.raises(SteamProfilePrivateError):
            fetch_owned_games(client, "key", STEAM_ID)


@respx.mock
def test_fetch_owned_games_allows_a_genuinely_empty_library():
    respx.get(OWNED_URL).mock(return_value=Response(200, json={"response": {"game_count": 0, "games": []}}))
    with Client() as client:
        assert fetch_owned_games(client, "key", STEAM_ID) == []
