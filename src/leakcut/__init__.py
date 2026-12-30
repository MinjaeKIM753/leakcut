"""leakcut — find what a demo video leaks before you publish it."""
from .patterns import scan_text, Hit
from .metadata import read_metadata, flag, MetaFinding
from .report import Report
from .cover import cover, strip_metadata, fake_for, CoverResult

__version__ = "0.2.0"
__all__ = ["scan_text", "Hit", "read_metadata", "flag", "MetaFinding", "Report",
           "cover", "strip_metadata", "fake_for", "CoverResult"]
