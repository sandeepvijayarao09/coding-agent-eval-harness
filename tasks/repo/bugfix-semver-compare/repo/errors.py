"""Exceptions raised by semver-lite."""


class InvalidVersion(ValueError):
    """Raised when a string is not a valid semantic version."""

    def __init__(self, text):
        super().__init__(f"invalid semantic version: {text!r}")
        self.text = text
