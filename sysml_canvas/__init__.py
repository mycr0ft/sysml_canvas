"""
SysML Canvas - Interactive SysML v2 diagrams with human judgement.

Bridges sysmlpy textual notation (semantic truth) with a gaphas canvas
(layout, styling, and emphasis left to the human).
"""

from .model_extractor import ModelExtractor, DiagramElement, DiagramRelationship
from .renderer import DiagramRenderer
from .gaphas_integration import GaphasIntegration
from .diagram_state import DiagramState, ElementStyle, RelationshipStyle

__version__ = "0.2.0"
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
