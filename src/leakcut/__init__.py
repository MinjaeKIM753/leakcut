"""leakcut — find what a demo video leaks before you publish it."""
from .patterns import scan_text, Hit
from .metadata import read_metadata, flag, MetaFinding
from .report import Report
from .cover import cover, strip_metadata, fake_for, CoverResult
from .boxes import TextBox, Placement, parse_vision_response, secrets_in_boxes
from .vision import SavedVisionClient, GoogleVisionClient, TesseractClient
from .frames import sample_frames
from .config import Leak, CoverConfig, COVERABLE
from .mouth import lower_face_region, cover_lower_face, OpenCVFaceDetector

__version__ = "0.4.1"
__all__ = ["scan_text", "Hit", "read_metadata", "flag", "MetaFinding", "Report",
           "cover", "strip_metadata", "fake_for", "CoverResult",
           "TextBox", "Placement", "parse_vision_response", "secrets_in_boxes",
           "SavedVisionClient", "GoogleVisionClient", "TesseractClient", "sample_frames",
           "Leak", "CoverConfig", "COVERABLE",
           "lower_face_region", "cover_lower_face", "OpenCVFaceDetector"]
