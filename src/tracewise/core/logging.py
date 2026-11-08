"""Secret-safe logging configuration for Tracewise."""

import logging
import sys

LOGGER_NAME = "tracewise"


def configure_logging(*, verbose: bool = False, quiet: bool = False) -> logging.Logger:
    """Configure and return the root Tracewise logger.

    Never attaches environment secrets or raw external credentials to log records.
    """
    logger = logging.getLogger(LOGGER_NAME)
    if quiet:
        level = logging.ERROR
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)

    for handler in logger.handlers:
        handler.setLevel(level)

    return logger
