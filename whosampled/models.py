"""Data models for the whosampled library."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urljoin

BASE_URL = "https://www.whosampled.com"


@dataclass
class Artist:
    """Represents an artist on WhoSampled."""

    name: str
    url: Optional[str] = None

    def __str__(self) -> str:
        return self.name


@dataclass
class Track:
    """Represents a track/song on WhoSampled.

    Attributes:
        title: Track title (e.g. "Bound 2")
        artist: Primary artist name
        featured_artists: List of featured artist names
        year: Release year (string, may be None)
        album: Album name
        label: Record label
        genre: Main genre
        tags: List of tags
        producers: List of producer names
        url: Full WhoSampled URL for the track
        track_url: Relative URL path (e.g. "/Kanye-West/Bound-2/")
        image_url: Album art URL
    """

    title: str
    artist: str = ""
    featured_artists: List[str] = field(default_factory=list)
    year: Optional[str] = None
    album: Optional[str] = None
    label: Optional[str] = None
    genre: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    producers: List[str] = field(default_factory=list)
    url: Optional[str] = None
    track_url: Optional[str] = None
    image_url: Optional[str] = None
    # Connection counts (populated from detail page)
    contains_samples_count: Optional[int] = None
    sampled_in_count: Optional[int] = None
    covered_in_count: Optional[int] = None
    remixed_in_count: Optional[int] = None

    @property
    def full_title(self) -> str:
        """Return 'Title by Artist feat. Featured'."""
        parts = [self.title]
        if self.artist:
            parts.append(f"by {self.artist}")
        if self.featured_artists:
            parts.append("feat. " + ", ".join(self.featured_artists))
        return " ".join(parts)

    def __str__(self) -> str:
        return self.full_title


@dataclass
class Sample:
    """Represents a single sample/cover/remix connection.

    Attributes:
        track_title: Title of the connected track
        artist: Artist of the connected track
        year: Year of the connected track
        sample_type: Type of sample (e.g. "Multiple Elements", "Vocals / Lyrics", "Dialogue")
        url: URL to the connection detail page
        image_url: Thumbnail image URL
    """

    track_title: str = ""
    artist: str = ""
    year: Optional[str] = None
    sample_type: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None

    def __str__(self) -> str:
        s = f"{self.track_title} by {self.artist}"
        if self.year:
            s += f" ({self.year})"
        if self.sample_type:
            s += f" [{self.sample_type}]"
        return s


@dataclass
class SearchResult:
    """Represents a search result from WhoSampled search.

    Attributes:
        tracks: List of Track objects matching the query
        connections: List of sample connection strings
        top_hit: The top hit Track (if any)
    """

    tracks: List[Track] = field(default_factory=list)
    connections: List[str] = field(default_factory=list)
    top_hit: Optional[Track] = None


@dataclass
class TrackDetail:
    """Full detail page for a track, including all connections.

    Attributes:
        track: The Track object with metadata
        samples: List of tracks this song samples (contains samples of)
        sampled_in: List of tracks that sample this song
        covers: List of cover versions of this song
        remixes: List of remixes of this song
    """

    track: Track
    samples: List[Sample] = field(default_factory=list)
    sampled_in: List[Sample] = field(default_factory=list)
    covers: List[Sample] = field(default_factory=list)
    remixes: List[Sample] = field(default_factory=list)

    def __str__(self) -> str:
        lines = [f"Track: {self.track.full_title}"]
        if self.samples:
            lines.append(f"\nContains samples of ({len(self.samples)}):")
            for s in self.samples:
                lines.append(f"  - {s}")
        if self.sampled_in:
            lines.append(f"\nSampled in ({len(self.sampled_in)}):")
            for s in self.sampled_in:
                lines.append(f"  - {s}")
        if self.covers:
            lines.append(f"\nCovered in ({len(self.covers)}):")
            for s in self.covers:
                lines.append(f"  - {s}")
        if self.remixes:
            lines.append(f"\nRemixed in ({len(self.remixes)}):")
            for s in self.remixes:
                lines.append(f"  - {s}")
        return "\n".join(lines)


@dataclass
class ArtistDetail:
    """Full detail page for an artist.

    Attributes:
        name: Artist name
        real_name: Real name (if known)
        aliases: List of aliases
        groups: List of groups the artist is in
        past_groups: List of past groups
        url: Artist page URL
        image_url: Artist image URL
        tracks: List of Track objects (top songs shown on artist page)
        total_samples: Total sample count
        total_covers: Total cover count
        total_remixes: Total remix count
    """

    name: str
    real_name: Optional[str] = None
    aliases: List[str] = field(default_factory=list)
    groups: List[str] = field(default_factory=list)
    past_groups: List[str] = field(default_factory=list)
    url: Optional[str] = None
    image_url: Optional[str] = None
    tracks: List[Track] = field(default_factory=list)
    total_samples: Optional[int] = None
    total_covers: Optional[int] = None
    total_remixes: Optional[int] = None


def make_absolute_url(path: str) -> str:
    """Convert a relative WhoSampled URL to an absolute one."""
    if not path:
        return path
    if path.startswith("http"):
        return path
    return urljoin(BASE_URL + "/", path.lstrip("/"))