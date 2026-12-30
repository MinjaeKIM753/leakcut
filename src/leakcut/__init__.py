"""leakcut — find what a demo video leaks before you publish it."""
from .patterns import scan_text, Hit
from .metadata import read_metadata, flag, MetaFinding
from .report import Report
from .cover import cover, strip_metadata, fake_for, CoverResult
from .boxes import TextBox, Placement, parse_vision_response, secrets_in_boxes
from .vision import SavedVisionClient, GoogleVisionClient, TesseractClient
from .frames import sample_frames

__version__ = "0.3.0"
__all__ = ["scan_text", "Hit", "read_metadata", "flag", "MetaFinding", "Report",
           "cover", "strip_metadata", "fake_for", "CoverResult",
           "TextBox", "Placement", "parse_vision_response", "secrets_in_boxes",
           "SavedVisionClient", "GoogleVisionClient", "TesseractClient", "sample_frames"]
