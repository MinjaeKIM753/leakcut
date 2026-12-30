"""leakcut — find what a demo video leaks before you publish it."""
from .patterns import scan_text, Hit
from .metadata import read_metadata, flag, MetaFinding
from .report import Report

__version__ = "0.1.0"
__all__ = ["scan_text", "Hit", "read_metadata", "flag", "MetaFinding", "Report"]
