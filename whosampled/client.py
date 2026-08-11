"""WhoSampled client — main entry point for the library.

Usage:
    from whosampled import WhoSampledClient

    client = WhoSampledClient()
    results = client.search("Kanye West Bound 2")
    detail = client.get_track_detail("Kanye West", "Bound 2")
    samples = client.get_all_samples("Kanye West", "Bound 2")
"""

from __future__ import annotations

import time
import re
import logging
from typing import List, Optional
from urllib.parse import urlencode

import cloudscraper
import requests
from bs4 import BeautifulSoup

from .models import (
    ArtistDetail,
    Sample,
    SearchResult,
    Track,
    TrackDetail,
    make_absolute_url,
)
from .parser import (
    parse_artist_page,
    parse_sample_list_page,
    parse_search_results,
    parse_track_detail,
)
from .exceptions import (
    ArtistNotFoundError,
    PageNotFoundError,
    ParseError,
    RateLimitError,
    TrackNotFoundError,
    WhoSampledError,
)

BASE_URL = "https://www.whosampled.com"

logger = logging.getLogger(__name__)


class WhoSampledClient:
    """Client for fetching song/artist information from WhoSampled.

    WhoSampled is protected by Cloudflare. This client uses ``cloudscraper``
    to handle Cloudflare's anti-bot challenges automatically.

    Args:
        delay: Minimum delay between requests in seconds (rate limiting).
        timeout: Request timeout in seconds.
        user_agent: Custom User-Agent string.
        max_retries: Number of retries for failed requests.
    """

    def __init__(
        self,
        delay: float = 1.0,
        timeout: int = 30,
        user_agent: Optional[str] = None,
        max_retries: int = 3,
    ) -> None:
        self.delay = delay
        self.timeout = timeout
        self.max_retries = max_retries
        self._user_agent = user_agent
        self._last_request_time: float = 0
        self._session = self._create_scraper()

    def _create_scraper(self):
        """Create a fresh cloudscraper session.

        Factored out so _get() can recreate the session on 403.
        """
        scraper_kwargs = {
            "browser": {
                "browser": "chrome",
                "platform": "windows",
                "desktop": True,
            },
        }
        if self._user_agent:
            scraper_kwargs["browser"]["user_agent"] = self._user_agent
        session = cloudscraper.create_scraper(**scraper_kwargs)
        session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })
        return session

    # -- Internal helpers --------------------------------------------------

    def _wait_rate_limit(self) -> None:
        """Ensure minimum delay between requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)

    def _get(self, url: str) -> str:
        """Fetch a URL and return HTML text, with retry and rate limiting.

        Handles:
        - 403: Cloudflare block — refresh scraper session and retry
        - 429: Rate limited — wait Retry-After seconds and retry
        - 5xx: Server error — exponential backoff and retry
        - Network errors: exponential backoff and retry
        """
        self._wait_rate_limit()

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.debug("GET %s (attempt %d)", url, attempt)
                response = self._session.get(url, timeout=self.timeout)
                self._last_request_time = time.time()

                if response.status_code == 200:
                    return response.text
                if response.status_code == 404:
                    raise PageNotFoundError(f"Page not found: {url}")
                if response.status_code == 403:
                    # Cloudflare block — refresh session and retry
                    last_error = WhoSampledError(
                        f"Cloudflare blocked request (403) for {url}"
                    )
                    if attempt < self.max_retries:
                        logger.warning("403 Cloudflare block; refreshing scraper session (attempt %d/%d)", attempt, self.max_retries)
                        self._session = self._create_scraper()
                        time.sleep(2 ** attempt)
                        continue
                    raise last_error
                if response.status_code == 429:
                    # Rate limited — wait and retry
                    retry_after = int(response.headers.get("Retry-After", 60))
                    last_error = RateLimitError(f"Rate limited by WhoSampled: {url}")
                    if attempt < self.max_retries:
                        logger.warning("Rate limited (429); waiting %ds (attempt %d/%d)", retry_after, attempt, self.max_retries)
                        time.sleep(retry_after)
                        continue
                    raise last_error
                if response.status_code >= 500:
                    last_error = WhoSampledError(
                        f"Server error {response.status_code} for {url}"
                    )
                    logger.warning("Server error %d, retrying...", response.status_code)
                    time.sleep(2 ** attempt)
                    continue

                raise WhoSampledError(
                    f"Unexpected status {response.status_code} for {url}"
                )

            except (PageNotFoundError, RateLimitError, WhoSampledError):
                raise
            except requests.RequestException as e:
                # Handles ConnectionError, Timeout, TooManyRedirects, etc.
                last_error = e
                logger.warning("Request error (attempt %d): %s", attempt, e)
                time.sleep(2 ** attempt)

        raise WhoSampledError(
            f"Failed after {self.max_retries} retries: {url}"
        ) from last_error

    @staticmethod
    def _slugify(text: str) -> str:
        """Convert an artist/track name to a WhoSampled URL slug.

        WhoSampled URL convention:
        - Replace spaces with hyphens
        - Remove special characters like apostrophes, quotes
        - Preserve alphanumerics and hyphens
        - Multiple words separated by single hyphens
        """
        import re
        # Remove apostrophes and quotes first
        text = re.sub(r"['\"`]", "", text)
        # Replace any non-alphanumeric (except spaces) with nothing
        text = re.sub(r"[^\w\s-]", "", text)
        # Replace spaces and existing hyphens with single hyphens
        text = re.sub(r"[\s-]+", "-", text.strip())
        return text

    # -- Public API --------------------------------------------------------

    def search(self, query: str) -> SearchResult:
        """Search WhoSampled for tracks, artists, or connections.

        Args:
            query: Search query (e.g. "Kanye West Bound 2")

        Returns:
            SearchResult with top hit, tracks list, and connections.
        """
        url = f"{BASE_URL}/search/?{urlencode({'q': query})}"
        html = self._get(url)
        return parse_search_results(html)

    def search_tracks(self, query: str) -> List[Track]:
        """Search and return only tracks (convenience method).

        Args:
            query: Search query

        Returns:
            List of Track objects, with the top hit first.
        """
        result = self.search(query)
        tracks = []
        if result.top_hit:
            tracks.append(result.top_hit)
        tracks.extend(result.tracks)
        # Deduplicate by track_url
        seen = set()
        unique = []
        for t in tracks:
            key = t.track_url or t.title.lower()
            if key not in seen:
                seen.add(key)
                unique.append(t)
        return unique

    def get_track_detail(self, artist: str, track: str) -> TrackDetail:
        """Get full details for a track, including samples/covers/remixes.

        Fetches the main track page which includes up to 3-5 items per category.
        For complete lists, use get_all_samples / get_all_covers / get_all_remixes.

        Args:
            artist: Artist name (e.g. "Kanye West")
            track: Track name (e.g. "Bound 2")

        Returns:
            TrackDetail with track metadata and connection lists.

        Raises:
            TrackNotFoundError: If the track page returns 404.
        """
        artist_slug = self._slugify(artist)
        track_slug = self._slugify(track)
        url = f"{BASE_URL}/{artist_slug}/{track_slug}/"

        try:
            html = self._get(url)
        except PageNotFoundError:
            raise TrackNotFoundError(
                f"Track '{track}' by '{artist}' not found at {url}"
            )

        return parse_track_detail(html, track_url=f"/{artist_slug}/{track_slug}/")

    def get_track_detail_by_url(self, url: str) -> TrackDetail:
        """Get track details from a full or relative WhoSampled track URL.

        Args:
            url: Full URL (https://www.whosampled.com/Kanye-West/Bound-2/)
                 or relative path (/Kanye-West/Bound-2/)

        Returns:
            TrackDetail with track metadata and connection lists.
        """
        full_url = make_absolute_url(url) if not url.startswith("http") else url
        try:
            html = self._get(full_url)
        except PageNotFoundError:
            raise TrackNotFoundError(f"Track page not found: {full_url}")

        # Extract relative path for track_url
        from urllib.parse import urlparse
        path = urlparse(full_url).path
        return parse_track_detail(html, track_url=path)

    def get_all_samples(self, artist: str, track: str) -> List[Sample]:
        """Get ALL tracks that this song samples (contains samples of).

        Fetches the 'See All' page which lists every sampled track.

        Args:
            artist: Artist name
            track: Track name

        Returns:
            List of Sample objects.
        """
        return self._get_all_connections(artist, track, "samples")

    def get_all_sampled_in(self, artist: str, track: str) -> List[Sample]:
        """Get ALL tracks that sample this song (was sampled in).

        Args:
            artist: Artist name
            track: Track name

        Returns:
            List of Sample objects.
        """
        return self._get_all_connections(artist, track, "sampled")

    def get_all_covers(self, artist: str, track: str) -> List[Sample]:
        """Get cover versions of this song.

        WhoSampled does not expose a dedicated 'See All' page for covers,
        so this returns the covers listed on the main track detail page.

        Args:
            artist: Artist name
            track: Track name

        Returns:
            List of Sample objects.
        """
        detail = self.get_track_detail(artist, track)
        return detail.covers

    def get_all_remixes(self, artist: str, track: str) -> List[Sample]:
        """Get remixes of this song.

        WhoSampled does not expose a dedicated 'See All' page for remixes,
        so this returns the remixes listed on the main track detail page.

        Args:
            artist: Artist name
            track: Track name

        Returns:
            List of Sample objects.
        """
        detail = self.get_track_detail(artist, track)
        return detail.remixes

    def _get_all_connections(self, artist: str, track: str, category: str) -> List[Sample]:
        """Fetch a 'See All' connections page."""
        artist_slug = self._slugify(artist)
        track_slug = self._slugify(track)
        url = f"{BASE_URL}/{artist_slug}/{track_slug}/{category}/"

        try:
            html = self._get(url)
        except PageNotFoundError:
            # Some tracks may not have a particular category page
            logger.info("No '%s' page for %s/%s", category, artist, track)
            return []

        return parse_sample_list_page(html)

    def get_artist(self, artist: str) -> ArtistDetail:
        """Get artist page details including top tracks and stats.

        Args:
            artist: Artist name (e.g. "Kanye West")

        Returns:
            ArtistDetail with artist info and top tracks.

        Raises:
            ArtistNotFoundError: If the artist page returns 404.
        """
        artist_slug = self._slugify(artist)
        url = f"{BASE_URL}/{artist_slug}/"

        try:
            html = self._get(url)
        except PageNotFoundError:
            raise ArtistNotFoundError(
                f"Artist '{artist}' not found at {url}"
            )

        return parse_artist_page(html, artist_url=f"/{artist_slug}/")

    def get_artist_by_url(self, url: str) -> ArtistDetail:
        """Get artist details from a full or relative WhoSampled URL.

        Args:
            url: Full URL or relative path to the artist page.

        Returns:
            ArtistDetail with artist info and top tracks.
        """
        full_url = make_absolute_url(url) if not url.startswith("http") else url
        try:
            html = self._get(full_url)
        except PageNotFoundError:
            raise ArtistNotFoundError(f"Artist page not found: {full_url}")

        from urllib.parse import urlparse
        path = urlparse(full_url).path
        return parse_artist_page(html, artist_url=path)

    def close(self) -> None:
        """Close the HTTP session."""
        self._session.close()

    def __enter__(self) -> "WhoSampledClient":
        return self

    def __exit__(self, *args) -> None:
        self.close()