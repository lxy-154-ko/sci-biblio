"""Project-specific exceptions."""


class SciBiblioError(Exception):
    """Base exception for expected project failures."""


class ConfigError(SciBiblioError):
    """Raised when a configuration file is missing or invalid."""


class DataValidationError(SciBiblioError):
    """Raised when input data do not satisfy the expected schema."""


class AnalysisError(SciBiblioError):
    """Raised when an analysis cannot be completed."""

