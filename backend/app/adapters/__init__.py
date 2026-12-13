"""Pluggable job data source adapters."""

from app.adapters.registry import get_adapter, list_available_sources

__all__ = ["get_adapter", "list_available_sources"]
