"""Domain exceptions for worldcup_mcp."""


class WorldCupError(Exception):
    """Base exception for actionable domain and source errors."""


class ConfigurationError(WorldCupError):
    """Raised when required application configuration is missing or invalid."""


class SourceUnavailableError(WorldCupError):
    """Raised when the upstream stats source cannot be queried."""


class InvalidQueryError(WorldCupError):
    """Raised when user-supplied query parameters violate domain constraints."""


class PlayerNotFoundError(WorldCupError):
    """Raised when no player matches the requested search query."""


class TeamNotFoundError(WorldCupError):
    """Raised when no matches exist for the requested national team."""
