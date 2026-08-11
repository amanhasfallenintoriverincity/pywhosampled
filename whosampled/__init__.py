"""whosampled — A Python library for fetching song sample/cover/remix
information from WhoSampled.com.

Quick start:
    from whosampled import WhoSampledClient

    client = WhoSampledClient()

    # Search for a track
    results = client.search("Kanye West Bound 2")
    print(results.top_hit)

    # Get track details (samples, covers, remixes)
    detail = client.get_track_detail("Kanye West", "Bound 2")
    print(detail)

    # Get all samples used in a track
    samples = client.get_all_samples("Kanye West", "Bound 2")
    for s in samples:
        print(f"  {s.track_title} by {s.artist} ({s.year})")

    # Get artist info
    artist = client.get_artist("Kanye West")
    print(f"{artist.name}: {artist.total_samples} samples")
"""

from .client import WhoSampledClient
from .models import (
    Artist,
    ArtistDetail,
    Sample,
    SearchResult,
    Track,
    TrackDetail,
)
from .exceptions import (
    ArtistNotFoundError,
    PageNotFoundError,
    ParseError,
    RateLimitError,
    TrackNotFoundError,
    WhoSampledError,
)

__version__ = "1.0.0"
__author__ = "whosampled-pip"
__all__ = [
    "WhoSampledClient",
    "Track",
    "Sample",
    "TrackDetail",
    "SearchResult",
    "Artist",
    "ArtistDetail",
    "WhoSampledError",
    "TrackNotFoundError",
    "ArtistNotFoundError",
    "PageNotFoundError",
    "RateLimitError",
    "ParseError",
]