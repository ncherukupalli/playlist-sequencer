"""Spotify playlist import via spotipy."""

from __future__ import annotations

import logging
import os
import re
from typing import Optional

logger = logging.getLogger(__name__)


def parse_spotify_url(url: str) -> Optional[str]:
    """Extract playlist ID from a Spotify URL or URI."""
    # Handle URLs like https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M
    match = re.search(r"playlist[/:]([a-zA-Z0-9]+)", url)
    return match.group(1) if match else None


def fetch_playlist_tracks(playlist_url: str) -> list[dict]:
    """Fetch track metadata from a Spotify playlist.

    Requires SPOTIPY_CLIENT_ID and SPOTIPY_CLIENT_SECRET env vars.
    Returns a list of dicts with artist, title, and optionally
    Spotify's audio features (bpm, energy, key).
    """
    try:
        import spotipy
        from spotipy.oauth2 import SpotifyClientCredentials
    except ImportError:
        raise ImportError("spotipy is not installed. Install with: pip install spotipy")

    client_id = os.environ.get("SPOTIPY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIPY_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise ValueError(
            "Spotify credentials not found. Set SPOTIPY_CLIENT_ID and "
            "SPOTIPY_CLIENT_SECRET environment variables."
        )

    playlist_id = parse_spotify_url(playlist_url)
    if not playlist_id:
        raise ValueError(f"Could not parse Spotify playlist URL: {playlist_url}")

    sp = spotipy.Spotify(auth_manager=SpotifyClientCredentials(
        client_id=client_id, client_secret=client_secret
    ))

    # Fetch all tracks (handles pagination)
    tracks: list[dict] = []
    results = sp.playlist_tracks(playlist_id)
    while results:
        for item in results["items"]:
            track = item.get("track")
            if not track:
                continue
            artists = ", ".join(a["name"] for a in track.get("artists", []))
            tracks.append({
                "artist": artists,
                "title": track["name"],
                "spotify_id": track["id"],
                "mbid": None,
                "bpm": None,
                "energy": None,
                "key": None,
            })
        results = sp.next(results) if results.get("next") else None

    # Fetch Spotify audio features as supplementary data
    track_ids = [t["spotify_id"] for t in tracks if t["spotify_id"]]
    if track_ids:
        _enrich_with_spotify_features(sp, tracks, track_ids)

    return tracks


# Spotify key index -> musical key name
_SPOTIFY_KEY_MAP = {
    0: "C", 1: "Db", 2: "D", 3: "Eb", 4: "E", 5: "F",
    6: "Gb", 7: "G", 8: "Ab", 9: "A", 10: "Bb", 11: "B",
}


def _enrich_with_spotify_features(
    sp, tracks: list[dict], track_ids: list[str]
) -> None:
    """Add Spotify audio features (BPM, energy, key) to tracks."""
    from .camelot import key_string_to_camelot

    # Spotify API accepts max 100 IDs per request
    for i in range(0, len(track_ids), 100):
        batch = track_ids[i : i + 100]
        try:
            features_list = sp.audio_features(batch)
        except Exception as e:
            logger.warning(f"Spotify audio features fetch failed: {e}")
            continue

        for j, af in enumerate(features_list):
            if af is None:
                continue
            idx = i + j
            if idx >= len(tracks):
                break

            tracks[idx]["bpm"] = af.get("tempo")
            tracks[idx]["energy"] = af.get("energy")  # Spotify energy is already 0-1

            key_idx = af.get("key", -1)
            mode = af.get("mode", -1)  # 1=major, 0=minor
            if key_idx >= 0 and mode >= 0:
                key_name = _SPOTIFY_KEY_MAP.get(key_idx, "C")
                scale = "major" if mode == 1 else "minor"
                try:
                    tracks[idx]["key"] = key_string_to_camelot(key_name, scale)
                except ValueError:
                    pass
