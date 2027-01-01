"""Remembers which university the current question is about."""
from contextvars import ContextVar

DEFAULT = "KDU"
SHARED = "All"      # general advice that every university can use

current = ContextVar("university", default=DEFAULT)
