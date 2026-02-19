"""MusicBrainz lookup with rate limiting."""

from __future__ import annotations

import logging
import time
from typing import Optional

import musicbrainzngs

from .cache import FeatureCache

logger = logging.getLogger(__name__)

# MusicBrainz requires a user-agent
musicbrainzngs.set_useragent("playlist-sequencer", "0.1.0", "https://github.com/playlist-seq")

# Rate limiter: 1 request per second
_last_request_time: float = 0.0


def _rate_limit() -> None:
    global _last_request_time
    elapsed = time.time() - _last_request_time
    if elapsed < 1.0:
        time.sleep(1.0 - elapsed)
    _last_request_time = time.time()


def lookup_mbid(
    artist: str, title: str, cache: Optional[FeatureCache] = None
) -> Optional[str]:
    """Resolve an artist+title to a MusicBrainz recording ID.

    Uses cache if available. Returns None if no match found.
    """
    if cache:
        cached = cache.get_mbid(artist, title)
        if cached:
            return cached

    _rate_limit()
    try:
        result = musicbrainzngs.search_recordings(
            query=f'recording:"{title}" AND artist:"{artist}"',
            limit=5,
        )
    except Exception as e:
        logger.warning(f"MusicBrainz lookup failed for {artist} - {title}: {e}")
        return None

    recordings = result.get("recording-list", [])
    if not recordings:
        logger.info(f"No MusicBrainz results for {artist} - {title}")
        return None

    # Take the first result
    mbid = recordings[0]["id"]
    if cache:
        cache.set_mbid(artist, title, mbid, result)
    return mbid
