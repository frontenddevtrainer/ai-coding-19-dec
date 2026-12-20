"""Exception base classes for the platform package (PY-09)."""

__all__ = ["ConfigurationError", "TalentMatchError"]


class TalentMatchError(Exception):
    """Base class for all errors that TalentMatch code raises on purpose."""


class ConfigurationError(TalentMatchError):
    """The configuration is missing, invalid or unreadable.

    The message names the problem and never contains a secret value.
    """
