"""Tracewise: local-first web application testing CLI."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("tracewise")
except PackageNotFoundError:
    __version__ = "0.1.0.dev0"

__all__ = ["__version__"]
