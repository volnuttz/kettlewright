"""Experiment: generator_labels() once per locale (and system), not once per page."""
import functools

from app import get_locale
from app.lib import generator_labels as gl

_original = gl.generator_labels


@functools.lru_cache(maxsize=32)
def _cached(locale: str) -> dict[str, str]:
    return _original()


def generator_labels() -> dict[str, str]:
    return _cached(get_locale())


gl.generator_labels = generator_labels
