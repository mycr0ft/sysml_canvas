"""
Diagram State - JSON serialization for gaphas diagram layout and styling.

This module saves and loads the visual state of a diagram (positions, sizes,
colors, fonts, connection points) keyed by qualified element names so that
diagram state survives model rebuilds.

The JSON format is separate from the textual SysML model, which remains the
source of semantic truth.  This file only stores *how things look*, not
*what they mean*.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

from gaphas.item import Element, Line

from .model_extractor import ModelExtractor, DiagramRelationship


@dataclass
class ElementStyle:
    """Visual style for a node element (part, attribute, package)."""
    matrix: list[float] = field(default_factory=lambda: [1.0, 0.0, 0.0, 1.0, 0.0, 0.0])
    width: float = 120.0
    height: float = 80.0
    fill_color: str = "#FFF4E6"
    stroke_color: str = "#000000"
    line_width: float = 2.0
    corner_radius: float = 10.0
    font_size: float = 14.0
    font_family: str = ""
    stereotype_color: str = "#808080"


@dataclass
class RelationshipStyle:
    """Visual style for a connection/edge."""
    relationship_type: str = "composition"
    label: str = ""
    label_pos: str = "target"
    stroke_color: str = "#000000"
    line_width: float = 2.0
    line_style: str = "straight"  # "straight", "orthogonal", "curved"
    handle_positions: list[list[float]] = field(default_factory=list)


class DiagramState:
    """Save and load diagram layout/styling as JSON.
    
    Usage::
        
        state = DiagramState()
        state.extract_from_canvas(canvas, item_map, extractor)
        state.save_to_file("layout.json")
        
        # ...rebuild model from text...
        state.load_from_file("layout.json")
        state.apply_to_canvas(canvas, item_map, extractor)
    """
    
    VERSION = "1.0"
    
    def __init__(self):
        self.elements: dict[str, ElementStyle] = {}
        self.relationships: dict[str, RelationshipStyle] = {}
    
    # ------------------------------------------------------------------
    # Extraction (canvas -> state)
    # ------------------------------------------------------------------
    
    def extract_from_canvas(
        self,
        canvas,
        item_map: dict[str, Any],
        extractor: ModelExtractor,
    ) -> None:
        """Extract diagram state from a gaphas canvas.
        
        Args:
            canvas: The gaphas Canvas.
            item_map: Mapping from extractor element IDs to gaphas items.
            extractor: The ModelExtractor that produced the elements.
        """
        self.elements.clear()
        self.relationships.clear()
        
        # Extract element styles
        for elem_id, item in item_map.items():
            qname = extractor.get_qualified_name(elem_id)
            if not qname:
                continue
            
            style = ElementStyle()
            
            # Position (matrix)
            if hasattr(item, 'matrix'):
                style.matrix = list(item.matrix.tuple())
            
            # Size
            if hasattr(item, 'width'):
                style.width = float(item.width)
            if hasattr(item, 'height'):
                style.height = float(item.height)
            
            # Colors and styling from item attributes (if set)
            if hasattr(item, 'fill_color'):
                style.fill_color = item.fill_color
            if hasattr(item, 'stroke_color'):
                style.stroke_color = item.stroke_color
            if hasattr(item, 'line_width'):
                style.line_width = item.line_width
            if hasattr(item, 'corner_radius'):
                style.corner_radius = item.corner_radius
            if hasattr(item, 'font_size'):
                style.font_size = item.font_size
            if hasattr(item, 'font_family'):
                style.font_family = item.font_family
            if hasattr(item, 'stereotype_color'):
                style.stereotype_color = item.stereotype_color
            
            self.elements[qname] = style
        
        # Extract relationship styles
        for item in canvas.get_all_items():
            if not isinstance(item, Line) or not hasattr(item, 'relationship_type'):
                continue
            
            # Find the relationship in the extractor by matching handle connections
            rel_key = self._find_relationship_key(item, item_map, extractor)
            if not rel_key:
                continue
            
            style = RelationshipStyle()
            style.relationship_type = item.relationship_type
            if hasattr(item, 'label'):
                style.label = item.label
            if hasattr(item, 'label_pos'):
                style.label_pos = item.label_pos
            if hasattr(item, 'stroke_color'):
                style.stroke_color = item.stroke_color
            if hasattr(item, 'line_width'):
                style.line_width = item.line_width
            if hasattr(item, 'line_style'):
                style.line_style = item.line_style
            
            # Save handle positions in canvas coordinates
            handles = item.handles()
            positions = []
            for h in handles:
                matrix = item.matrix_i2c
                x = float(matrix[0]) * float(h.pos[0]) + float(matrix[2]) * float(h.pos[1]) + float(matrix[4])
                y = float(matrix[1]) * float(h.pos[0]) + float(matrix[3]) * float(h.pos[1]) + float(matrix[5])
                positions.append([x, y])
            style.handle_positions = positions
            
            self.relationships[rel_key] = style
    
    def _find_relationship_key(
        self,
        line_item: Line,
        item_map: dict[str, Any],
        extractor: ModelExtractor,
    ) -> Optional[str]:
        """Find the relationship key for a line item by inspecting its connections."""
        connections = line_item._connections if hasattr(line_item, '_connections') else None
        if connections is None:
            return None
        
        source_elem_id = None
        target_elem_id = None
        
        # Reverse lookup: find which extractor elem_id maps to this connected item
        id_to_elem_id = {id(v): k for k, v in item_map.items()}
        
        for handle in line_item.handles():
            conn = connections.get_connection(handle)
            if conn:
                connected_item = conn.connected
                elem_id = id_to_elem_id.get(id(connected_item))
                if elem_id:
                    if handle is line_item.handles()[0]:
                        source_elem_id = elem_id
                    elif handle is line_item.handles()[-1]:
                        target_elem_id = elem_id
        
        if source_elem_id and target_elem_id:
            return extractor.get_relationship_key(
                DiagramRelationship(
                    id="tmp",
                    source_id=source_elem_id,
                    target_id=target_elem_id,
                    relationship_type="",
                )
            )
        return None
    
    # ------------------------------------------------------------------
    # Application (state -> canvas)
    # ------------------------------------------------------------------
    
    def apply_to_canvas(
        self,
        canvas,
        item_map: dict[str, Any],
        extractor: ModelExtractor,
    ) -> None:
        """Apply saved diagram state to a gaphas canvas.
        
        Args:
            canvas: The gaphas Canvas.
            item_map: Mapping from extractor element IDs to gaphas items.
            extractor: The ModelExtractor that produced the elements.
        """
        # Update matrix_i2c for all items
        for item in canvas.get_all_items():
            item.matrix_i2c.set(*canvas.get_matrix_i2c(item))
        
        # Apply element styles
        for elem_id, item in item_map.items():
            qname = extractor.get_qualified_name(elem_id)
            if not qname:
                continue
            
            style = self.elements.get(qname)
            if not style:
                continue
            
            # Position
            if hasattr(item, 'matrix'):
                item.matrix.set(*style.matrix)
                item.matrix_i2c.set(*style.matrix)
            
            # Size
            if hasattr(item, 'width') and hasattr(item, 'height'):
                item.width = style.width
                item.height = style.height
            
            # Colors and styling
            if hasattr(item, 'fill_color'):
                item.fill_color = style.fill_color
            if hasattr(item, 'stroke_color'):
                item.stroke_color = style.stroke_color
            if hasattr(item, 'line_width'):
                item.line_width = style.line_width
            if hasattr(item, 'corner_radius'):
                item.corner_radius = style.corner_radius
            if hasattr(item, 'font_size'):
                item.font_size = style.font_size
            if hasattr(item, 'font_family'):
                item.font_family = style.font_family
            if hasattr(item, 'stereotype_color'):
                item.stereotype_color = style.stereotype_color
        
        # Apply relationship styles
        for item in canvas.get_all_items():
            if not isinstance(item, Line) or not hasattr(item, 'relationship_type'):
                continue
            
            rel_key = self._find_relationship_key(item, item_map, extractor)
            if not rel_key:
                continue
            
            style = self.relationships.get(rel_key)
            if not style:
                continue
            
            # Apply styling
            if hasattr(item, 'stroke_color'):
                item.stroke_color = style.stroke_color
            if hasattr(item, 'line_width'):
                item.line_width = style.line_width
            if hasattr(item, 'line_style'):
                item.line_style = style.line_style
                # Apply orthogonal if needed
                if style.line_style == "orthogonal":
                    item.orthogonal = True
                else:
                    item.orthogonal = False
            if hasattr(item, 'label'):
                item.label = style.label
            if hasattr(item, 'label_pos'):
                item.label_pos = style.label_pos
        
        # Solve constraints to update positions
        canvas.connections.solve()
    
    # ------------------------------------------------------------------
    # File I/O
    # ------------------------------------------------------------------
    
    def save_to_file(self, filename: str) -> None:
        """Save diagram state to a JSON file."""
        data = {
            "version": self.VERSION,
            "elements": {k: asdict(v) for k, v in self.elements.items()},
            "relationships": {k: asdict(v) for k, v in self.relationships.items()},
        }
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def load_from_file(self, filename: str) -> None:
        """Load diagram state from a JSON file."""
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.elements.clear()
        self.relationships.clear()
        
        for qname, elem_data in data.get("elements", {}).items():
            self.elements[qname] = ElementStyle(**elem_data)
        
        for rel_key, rel_data in data.get("relationships", {}).items():
            self.relationships[rel_key] = RelationshipStyle(**rel_data)
    
    def to_json(self) -> str:
        """Serialize state to a JSON string."""
        data = {
            "version": self.VERSION,
            "elements": {k: asdict(v) for k, v in self.elements.items()},
            "relationships": {k: asdict(v) for k, v in self.relationships.items()},
        }
        return json.dumps(data, indent=2, ensure_ascii=False)
    
    def from_json(self, json_str: str) -> None:
        """Deserialize state from a JSON string."""
        data = json.loads(json_str)
        self.elements.clear()
        self.relationships.clear()
        for qname, elem_data in data.get("elements", {}).items():
            self.elements[qname] = ElementStyle(**elem_data)
        for rel_key, rel_data in data.get("relationships", {}).items():
            self.relationships[rel_key] = RelationshipStyle(**rel_data)
