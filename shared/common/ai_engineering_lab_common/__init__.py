"""Shared, provider-neutral utilities for the AI Engineering Lab apps."""

from .ai import AIProvider, AIProviderError, AIUnavailable

__all__ = ["AIProvider", "AIUnavailable", "AIProviderError"]

