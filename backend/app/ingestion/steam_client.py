import re

import httpx

RESOLVE_VANITY_URL = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/"
OWNED_GAMES_URL = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"

# Steam's portrait library art, derivable from the appid alone. Using it keeps
# a 500-game import to a single API call instead of one artwork lookup per
# title; items whose art is missing fall back to the usual placeholder.
LIBRARY_ART_URL = "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg"

_STEAM_ID64 = re.compile(r"^\d{17}$")
_PROFILES_URL = re.compile(r"steamcommunity\.com/profiles/(\d{17})")
_VANITY_URL = re.compile(r"steamcommunity\.com/id/([^/?\s]+)")

REQUEST_TIMEOUT = 20.0


class SteamProfileNotFoundError(Exception):
    pass


class SteamProfilePrivateError(Exception):
    pass


def _extract_identifier(profile: str) -> tuple[str, bool]:
    """Reduce whatever the user pasted to (value, is_already_a_steamid)."""
    profile = profile.strip()

    if _STEAM_ID64.match(profile):
        return profile, True

    match = _PROFILES_URL.search(profile)
    if match:
        return match.group(1), True

    match = _VANITY_URL.search(profile)
    if match:
        return match.group(1), False

    return profile, False


def resolve_profile(client: httpx.Client, api_key: str, profile: str) -> str:
    """Turn a vanity name, profile URL or SteamID64 into a SteamID64.

    Every other Steam call is keyed by SteamID64, but nobody knows theirs by
    heart — the URL people actually have is usually the vanity form.
    """
    identifier, is_steam_id = _extract_identifier(profile)
    if is_steam_id:
        return identifier

    resp = client.get(
        RESOLVE_VANITY_URL,
        params={"key": api_key, "vanityurl": identifier},
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    body = resp.json().get("response", {})

    if body.get("success") != 1 or not body.get("steamid"):
        raise SteamProfileNotFoundError(
            f"No Steam profile found for '{identifier}'. Check the profile name or paste the full profile URL."
        )
    return body["steamid"]


def fetch_owned_games(client: httpx.Client, api_key: str, steam_id: str) -> list[dict]:
    resp = client.get(
        OWNED_GAMES_URL,
        params={
            "key": api_key,
            "steamid": steam_id,
            # Without these the response carries appids but no names, and
            # omits free games the account has actually played.
            "include_appinfo": "1",
            "include_played_free_games": "1",
            "format": "json",
        },
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    body = resp.json().get("response", {})

    # A private profile and an empty library both return 200. The private case
    # omits the key entirely, so absence — not emptiness — is the signal.
    if "games" not in body:
        raise SteamProfilePrivateError(
            "Steam returned no library for this profile. Set Game details to Public in "
            "Steam privacy settings, then try again."
        )
    return body["games"]


def library_art_url(appid: int) -> str:
    return LIBRARY_ART_URL.format(appid=appid)
