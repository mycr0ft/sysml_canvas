"""
SysML v2 Diagrammer - A prototype diagramming tool for SysML v2
Bridges sysmlpy textual notation with graphical diagrams
"""

from .model_extractor import ModelExtractor, DiagramElement, DiagramRelationship
from .renderer import DiagramRenderer
from .gaphas_integration import GaphasIntegration
from .diagram_state import DiagramState, ElementStyle, RelationshipStyle

__version__ = "0.1.0"
__all__ = [
    "ModelExtractor",
    "DiagramElement",
    "DiagramRelationship",
    "DiagramRenderer",
    "GaphasIntegration",
    "DiagramState",
    "ElementStyle",
    "RelationshipStyle",
]
