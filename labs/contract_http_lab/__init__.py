"""Isolated self-owned HTTP teaching fixtures; not a product execution entry."""
from .lab import SCENARIOS, LabSession, open_lab, open_custom_lab

__all__ = ["SCENARIOS", "LabSession", "open_lab", "open_custom_lab"]
