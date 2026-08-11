"""Custom exceptions for the whosampled library."""


class WhoSampledError(Exception):
    """Base exception for all WhoSampled errors."""

    pass


class TrackNotFoundError(WhoSampledError):
    """Raised when a track cannot be found on WhoSampled."""

    pass


class ArtistNotFoundError(WhoSampledError):
    """Raised when an artist cannot be found on WhoSampled."""

    pass


class PageNotFoundError(WhoSampledError):
    """Raised when a requested page returns 404."""

    pass


class RateLimitError(WhoSampledError):
    """Raised when rate limited by WhoSampled."""

    pass


class ParseError(WhoSampledError):
    """Raised when the HTML structure cannot be parsed."""

    pass