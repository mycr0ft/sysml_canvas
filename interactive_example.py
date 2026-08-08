#!/usr/bin/env python3
"""
Interactive SysML v2 Diagrammer using Gaphas

This demonstrates how to:
1. Parse SysML v2 textual notation
2. Create interactive gaphas canvas with SysML elements
3. Allow users to manipulate the diagram
4. Export to SVG/PNG
"""

import sys
import asyncio
import warnings
import gi
import cairo

# Suppress GTK 4 deprecation warnings (TreeView, ColorButton, etc.)
warnings.filterwarnings("ignore", category=DeprecationWarning, module="gi")

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk, Gio, GObject, GLib as GdkGLib
from gi.events import GLibEventLoopPolicy

from gaphas import Canvas, Element, Line
from gaphas.connector import Connector, ConnectionSink
from gaphas.matrix import Matrix
from gaphas.painter import ItemPainter, HandlePainter, PainterChain
from gaphas.tool import item_tool, zoom_tools, hover_tool
from gaphas.tool.scroll import pan_tool
from gaphas.tool.rubberband import RubberbandState, rubberband_tool
from gaphas.view import GtkView

import math

from sysml_diagrammer import ModelExtractor
from sysml_diagrammer.diagram_state import DiagramState


def _hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    """Convert a hex color string (#RRGGBB) to an (r, g, b) tuple of floats 0-1."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 6:
        r = int(hex_color[0:2], 16) / 255.0
        g = int(hex_color[2:4], 16) / 255.0
        b = int(hex_color[4:6], 16) / 255.0
        return (r, g, b)
    return (0.0, 0.0, 0.0)


class SysMLPartItem(Element):
    """Custom item for SysML parts with configurable styling and attribute compartment"""
    
    # Layout constants
    HEADER_HEIGHT = 56.0           # space reserved for stereotype + name
    ATTR_LINE_HEIGHT = 20.0        # height per attribute line
    COMPARTMENT_PADDING = 8.0      # bottom padding in attribute compartment
    MIN_WIDTH = 120.0
    MIN_HEIGHT = 60.0
    
    def __init__(self, connections, name, stereotype="part", attributes=None):
        # Compute height from attribute count
        attrs = attributes or []
        self._show_compartments = bool(attrs)
        height = self.HEADER_HEIGHT + (len(attrs) * self.ATTR_LINE_HEIGHT + self.COMPARTMENT_PADDING if attrs else 0)
        height = max(height, self.MIN_HEIGHT)
        super().__init__(connections, width=self.MIN_WIDTH, height=height)
        self.name = name
        self.stereotype = stereotype
        # List of (name, type_str) tuples for the attribute compartment
        self.attributes = list(attrs)
        # Configurable style properties
        self.fill_color = "#FFF4E6"
        self.stroke_color = "#000000"
        self.line_width = 2.0
        self.corner_radius = 10.0
        self.font_size = 14.0
        self.font_family = ""
        self.stereotype_color = "#808080"
        self.compartment_color = "#FFFFFF"
        self.separator_color = "#000000"
    
    @property
    def show_compartments(self):
        return self._show_compartments
    
    @show_compartments.setter
    def show_compartments(self, value):
        self._show_compartments = bool(value)
        # Resize the element to reflect the compartment visibility
        if self._show_compartments:
            self.height = max(
                self.HEADER_HEIGHT + len(self.attributes) * self.ATTR_LINE_HEIGHT + self.COMPARTMENT_PADDING,
                self.MIN_HEIGHT,
            )
        else:
            self.height = max(self.HEADER_HEIGHT, self.MIN_HEIGHT)
    
    def _compute_height(self):
        return max(
            self.HEADER_HEIGHT + len(self.attributes) * self.ATTR_LINE_HEIGHT + self.COMPARTMENT_PADDING,
            self.MIN_HEIGHT,
        )
    
    def add_attribute(self, name, type_str=""):
        """Add an attribute to the compartment and resize the element."""
        self.attributes.append((name, type_str))
        self.height = self._compute_height()
    
    def _draw_rounded_rect(self, cr, x, y, w, h, radius):
        if radius > 0:
            r = min(radius, w / 2, h / 2)
            cr.new_sub_path()
            cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
            cr.close_path()
        else:
            cr.rectangle(x, y, w, h)
    
    def draw(self, context):
        """Draw the part block with header, separator, and attribute compartment"""
        cr = context.cairo
        
        w, h = self.width, self.height
        sep_y = self.HEADER_HEIGHT
        
        # --- Background ---
        self._draw_rounded_rect(cr, 0, 0, w, h, self.corner_radius)
        cr.set_source_rgb(*_hex_to_rgb(self.fill_color))
        cr.fill_preserve()
        cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
        cr.set_line_width(self.line_width)
        cr.stroke()
        
        # --- Attribute compartment background (slightly different shade) ---
        if self.show_compartments and self.attributes:
            self._draw_rounded_rect(cr, 1.5, sep_y, w - 3, h - sep_y - 1.5, max(self.corner_radius - 4, 0))
            cr.set_source_rgb(*_hex_to_rgb(self.compartment_color))
            cr.fill()
        
        # --- Separator line (only when compartment visible) ---
        if self.show_compartments and self.attributes:
            cr.move_to(0, sep_y)
            cr.line_to(w, sep_y)
            cr.set_source_rgb(*_hex_to_rgb(self.separator_color))
            cr.set_line_width(max(self.line_width * 0.5, 1.0))
            cr.stroke()
        
        # --- Stereotype ---
        if self.stereotype:
            cr.move_to(10, 18)
            cr.set_font_size(max(self.font_size - 4, 8))
            cr.set_source_rgb(*_hex_to_rgb(self.stereotype_color))
            if self.font_family:
                cr.select_font_face(self.font_family, cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL)
            else:
                cr.select_font_face("", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL)
            cr.show_text(f"<<{self.stereotype}>>")
        
        # --- Name ---
        cr.move_to(10, 42)
        cr.set_font_size(self.font_size)
        cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
        if self.font_family:
            cr.select_font_face(self.font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        else:
            cr.select_font_face("", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.show_text(self.name)
        
        # --- Attributes in compartment ---
        if self.show_compartments and self.attributes:
            cr.set_font_size(max(self.font_size - 2, 9))
            cr.select_font_face("", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
            
            y = sep_y + self.ATTR_LINE_HEIGHT
            for attr_name, attr_type in self.attributes:
                text = attr_name
                if attr_type:
                    text = f"{attr_name} : {attr_type}"
                cr.move_to(10, y)
                cr.show_text(text)
                y += self.ATTR_LINE_HEIGHT


class SysMLAttributeItem(Element):
    """Custom item for SysML attributes with configurable styling"""
    
    def __init__(self, connections, name):
        super().__init__(connections, width=100, height=40)
        self.name = name
        # Configurable style properties
        self.fill_color = "#F0F0F0"
        self.stroke_color = "#000000"
        self.line_width = 1.0
        self.corner_radius = 0.0
        self.font_size = 12.0
        self.font_family = ""
        self.stereotype_color = "#808080"
    
    def draw(self, context):
        """Draw the attribute box with configurable styling"""
        cr = context.cairo
        
        radius = self.corner_radius
        x, y = 0, 0
        w, h = self.width, self.height
        
        if radius > 0:
            cr.new_sub_path()
            r = min(radius, w / 2, h / 2)
            cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
            cr.close_path()
        else:
            cr.rectangle(x, y, w, h)
        
        # Fill background
        cr.set_source_rgb(*_hex_to_rgb(self.fill_color))
        cr.fill_preserve()
        
        # Draw border
        cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
        cr.set_line_width(self.line_width)
        cr.stroke()
        
        # Draw name
        cr.move_to(10, 25)
        cr.set_font_size(self.font_size)
        cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
        if self.font_family:
            cr.select_font_face(self.font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.show_text(self.name)


class SysMLConnectionItem(Line):
    """Custom line for SysML relationships with configurable styling"""
    
    def __init__(self, connections, relationship_type="composition", label="", label_pos="target"):
        super().__init__(connections)
        self.relationship_type = relationship_type
        self.label = label
        self.label_pos = label_pos  # "source", "target", or "middle"
        # Configurable style properties
        self.stroke_color = "#000000"
        self.line_width = 2.0
        self.line_style = "straight"  # "straight", "orthogonal", "curved"
        self._line_width_set = False
    
    def draw_head(self, context):
        """Draw the head of the connection"""
        cr = context.cairo
        
        stroke_rgb = _hex_to_rgb(self.stroke_color)
        
        if self.relationship_type == "composition":
            # Draw filled diamond
            cr.move_to(0, 0)
            cr.line_to(10, -5)
            cr.line_to(20, 0)
            cr.line_to(10, 5)
            cr.close_path()
            cr.set_source_rgb(*stroke_rgb)
            cr.fill()
        elif self.relationship_type == "aggregation":
            # Draw empty diamond
            cr.move_to(0, 0)
            cr.line_to(10, -5)
            cr.line_to(20, 0)
            cr.line_to(10, 5)
            cr.close_path()
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*stroke_rgb)
            cr.stroke()
        
        # Start line from diamond
        cr.move_to(20, 0)
    
    def draw_tail(self, context):
        """Draw the tail of the connection"""
        cr = context.cairo
        cr.line_to(0, 0)
        cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
        cr.set_line_width(self.line_width)
        cr.stroke()
    
    def _draw_label_at(self, cr, x, y):
        """Draw a label with white background at (x, y)"""
        cr.save()
        cr.set_font_size(11)
        
        extents = cr.text_extents(self.label)
        
        # Draw white background
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(
            x - extents.width / 2 - 2,
            y - extents.height - 2,
            extents.width + 4,
            extents.height + 4
        )
        cr.fill()
        
        # Draw text
        cr.move_to(x - extents.width / 2, y)
        cr.set_source_rgb(0, 0, 0)
        cr.show_text(self.label)
        cr.restore()
    
    def draw(self, context):
        """Draw the line with the configured geometry and multiplicity label"""
        # Set line width before parent draws
        self._line_width = self.line_width
        
        if self.line_style == "curved":
            self._draw_curved(context)
        else:
            super().draw(context)
        
        if not self.label:
            return
        
        cr = context.cairo
        handles = self.handles()
        if len(handles) < 2:
            return
        
        h0 = handles[0].pos
        h1 = handles[-1].pos
        x0, y0 = float(h0[0]), float(h0[1])
        x1, y1 = float(h1[0]), float(h1[1])
        
        # Calculate direction vector
        dx = x1 - x0
        dy = y1 - y0
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1:
            return
        
        # Unit vector along the line
        ux = dx / length
        uy = dy / length
        
        # Offset from the handle end (15px from the endpoint)
        offset = 15
        
        if self.label_pos == "source":
            lx = x0 + ux * offset
            ly = y0 + uy * offset
        elif self.label_pos == "target":
            lx = x1 - ux * offset
            ly = y1 - uy * offset
        else:  # "middle"
            lx = (x0 + x1) / 2
            ly = (y0 + y1) / 2
        
        self._draw_label_at(cr, lx, ly)
    
    def _draw_curved(self, context):
        """Draw the line as a smooth bezier curve through the handles."""
        cr = context.cairo
        handles = self.handles()
        if len(handles) < 2:
            return
        
        # Draw the head (diamond) first
        self.draw_head(context)
        
        # Build a path through all handles using cubic bezier curves
        # For a 2-handle line, use a single cubic with control points offset perpendicular
        points = [(float(h.pos[0]), float(h.pos[1])) for h in handles]
        
        if len(points) == 2:
            # Simple curve between two points
            (x0, y0), (x1, y1) = points
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            # Perpendicular offset for control points
            dx, dy = x1 - x0, y1 - y0
            length = max((dx * dx + dy * dy) ** 0.5, 1.0)
            px, py = -dy / length * 20, dx / length * 20
            # Draw cubic bezier
            cr.move_to(x0, y0)
            cr.curve_to(mx + px, my + py, mx + px, my + py, x1, y1)
        else:
            # Multiple handles: draw smooth curves through all of them
            cr.move_to(*points[0])
            for i in range(1, len(points)):
                p_prev = points[max(i - 1, 0)]
                p_curr = points[i]
                p_next = points[min(i + 1, len(points) - 1)]
                # Control points based on neighbors
                cp1x = p_prev[0] + (p_curr[0] - p_prev[0]) * 0.5
                cp1y = p_prev[1] + (p_curr[1] - p_prev[1]) * 0.5
                cp2x = p_curr[0] - (p_next[0] - p_curr[0]) * 0.5
                cp2y = p_curr[1] - (p_next[1] - p_curr[1]) * 0.5
                cr.curve_to(cp1x, cp1y, cp2x, cp2y, p_curr[0], p_curr[1])
        
        cr.set_source_rgb(*_hex_to_rgb(self.stroke_color))
        cr.set_line_width(self.line_width)
        cr.stroke()
        
        # Draw the tail
        self.draw_tail(context)


def create_item_on_canvas(canvas, extractor, elem_id, x, y, item_map):
    """Create a visual item for a model element at the given canvas position.
    
    Args:
        canvas: The gaphas Canvas.
        extractor: The ModelExtractor with model elements.
        elem_id: The element ID to create a visual item for.
        x, y: Canvas coordinates for the item position.
        item_map: Mapping from element IDs to gaphas items (updated in place).
        
    Returns:
        The created gaphas item, or None if the element type is not visual.
    """
    if elem_id in item_map:
        # Element already on canvas - just move it
        item_map[elem_id].matrix.translate(x, y)
        item_map[elem_id].matrix_i2c.set(*canvas.get_matrix_i2c(item_map[elem_id]))
        return item_map[elem_id]
    
    elem = extractor.elements.get(elem_id)
    if not elem:
        return None
    
    if elem.element_type == 'part':
        attrs = extractor.get_child_attributes(elem_id)
        item = SysMLPartItem(canvas.connections, elem.name, elem.stereotype, attributes=attrs)
    elif elem.element_type == 'attribute':
        item = SysMLAttributeItem(canvas.connections, elem.name)
    else:
        return None
    
    item.matrix.translate(x, y)
    canvas.add(item)
    item.matrix_i2c.set(*canvas.get_matrix_i2c(item))
    item_map[elem_id] = item
    
    # Check if any existing relationships should now be drawn
    _update_connections_for_element(canvas, extractor, elem_id, item_map)
    
    return item


def _update_connections_for_element(canvas, extractor, elem_id, item_map):
    """Create connection lines for any relationships involving the given element
    where both source and target items now exist on the canvas."""
    for rel in extractor.relationships:
        if rel.source_id not in item_map or rel.target_id not in item_map:
            continue
        
        # Skip if this line already exists (check by scanning connections)
        source_item = item_map[rel.source_id]
        target_item = item_map[rel.target_id]
        
        # Check if a connection already exists for this pair
        already_connected = False
        for item in canvas.get_all_items():
            if isinstance(item, SysMLConnectionItem):
                id_map = {id(v): k for k, v in item_map.items()}
                handles = item.handles()
                if len(handles) >= 2:
                    conn0 = canvas.connections.get_connection(handles[0])
                    conn1 = canvas.connections.get_connection(handles[-1])
                    if conn0 and conn1:
                        s_id = id_map.get(id(conn0.connected))
                        t_id = id_map.get(id(conn1.connected))
                        if {s_id, t_id} == {rel.source_id, rel.target_id}:
                            already_connected = True
                            break
        if already_connected:
            continue
        
        # Create the connection line
        line = SysMLConnectionItem(canvas.connections, rel.relationship_type, rel.label)
        canvas.add(line)
        line.matrix_i2c.set(*canvas.get_matrix_i2c(line))
        
        line_handles = line.handles()
        if len(line_handles) < 2:
            continue
        
        # Position handles near element edges in canvas coordinates
        source_x = float(source_item.matrix_i2c[4])
        source_y = float(source_item.matrix_i2c[5])
        source_width = float(source_item.width)
        source_height = float(source_item.height)
        source_pos = (source_x + source_width, source_y + source_height / 2)
        
        target_x = float(target_item.matrix_i2c[4])
        target_y = float(target_item.matrix_i2c[5])
        target_height = float(target_item.height)
        target_pos = (target_x, target_y + target_height / 2)
        
        # Transform to line's local coordinates
        inv_matrix = Matrix(*line.matrix_i2c.tuple())
        inv_matrix.invert()
        local_source = inv_matrix.transform_point(*source_pos)
        local_target = inv_matrix.transform_point(*target_pos)
        
        line_handles[0].pos = local_source
        line_handles[-1].pos = local_target
        
        # Connect using gaphas's connection API
        source_sink = ConnectionSink(source_item, distance=50)
        source_connector = Connector(line, line_handles[0], canvas.connections)
        source_connector.connect(source_sink)
        
        target_sink = ConnectionSink(target_item, distance=50)
        target_connector = Connector(line, line_handles[-1], canvas.connections)
        target_connector.connect(target_sink)
    
    canvas.connections.solve()


def create_blank_canvas(extractor):
    """Create a blank gaphas canvas with no elements.
    
    Args:
        extractor: The ModelExtractor with model elements (for later drag-and-drop).
        
    Returns:
        (canvas, item_map) where item_map is an empty dict.
    """
    canvas = Canvas()
    item_map = {}
    return canvas, item_map


def create_sysml_canvas(sysml_text):
    """Create a gaphas canvas from SysML text"""
    
    # Parse the model
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    # Create canvas
    canvas = Canvas()
    item_map = {}  # Map element IDs to canvas items
    
    # Create items for each element
    y_offset = 50
    x_offset = 50
    
    for elem_id, elem in elements.items():
        if elem.element_type == 'part':
            attrs = extractor.get_child_attributes(elem_id)
            item = SysMLPartItem(canvas.connections, elem.name, elem.stereotype, attributes=attrs)
            item.matrix.translate(x_offset, y_offset)
            canvas.add(item)
            item_map[elem_id] = item
            
            # Adjust position for next item
            y_offset += 120
            if y_offset > 400:
                y_offset = 50
                x_offset += 200
        
        elif elem.element_type == 'attribute':
            item = SysMLAttributeItem(canvas.connections, elem.name)
            item.matrix.translate(x_offset, y_offset)
            canvas.add(item)
            item_map[elem_id] = item
            
            y_offset += 60
            if y_offset > 400:
                y_offset = 50
                x_offset += 150
    
    # Update matrix_i2c for all items before creating connections
    # This is required for MatrixProjection to work correctly
    for item in canvas.get_all_items():
        item.matrix_i2c.set(*canvas.get_matrix_i2c(item))
    
    # Create connections using gaphas's proper connection API
    # This uses MatrixProjection to handle coordinate transformations
    for rel in relationships:
        if rel.source_id in item_map and rel.target_id in item_map:
            source_item = item_map[rel.source_id]
            target_item = item_map[rel.target_id]
            
            # Create the connection line
            line = SysMLConnectionItem(canvas.connections, rel.relationship_type, rel.label)
            canvas.add(line)
            
            # Update the line's matrix_i2c
            line.matrix_i2c.set(*canvas.get_matrix_i2c(line))
            
            # Get the line's handles
            line_handles = line.handles()
            if len(line_handles) >= 2:
                # Position handles near element edges in canvas coordinates
                # Source: right edge middle
                source_x = float(source_item.matrix_i2c[4])
                source_y = float(source_item.matrix_i2c[5])
                source_width = float(source_item.width)
                source_height = float(source_item.height)
                source_pos = (source_x + source_width, source_y + source_height / 2)
                
                # Target: left edge middle
                target_x = float(target_item.matrix_i2c[4])
                target_y = float(target_item.matrix_i2c[5])
                target_height = float(target_item.height)
                target_pos = (target_x, target_y + target_height / 2)
                
                # Transform canvas positions to line's local coordinates
                inv_matrix = Matrix(*line.matrix_i2c.tuple())
                inv_matrix.invert()
                local_source = inv_matrix.transform_point(*source_pos)
                local_target = inv_matrix.transform_point(*target_pos)
                
                # Set handle positions in local coordinates
                line_handles[0].pos = local_source
                line_handles[-1].pos = local_target
                
                # Use ItemConnector to create proper connections
                # This uses MatrixProjection for coordinate transformation
                source_sink = ConnectionSink(source_item, distance=50)
                source_connector = Connector(line, line_handles[0], canvas.connections)
                source_connector.connect(source_sink)
                
                target_sink = ConnectionSink(target_item, distance=50)
                target_connector = Connector(line, line_handles[-1], canvas.connections)
                target_connector.connect(target_sink)
    
    # Solve all constraints to update positions
    canvas.connections.solve()
    
    return canvas, item_map, extractor


class ModelItem(GObject.Object):
    """GObject wrapper for a model element or relationship to use in Gio.ListStore."""
    
    def __init__(self, icon: str, display: str, item_id: str, is_relationship: bool = False):
        super().__init__()
        self.icon = icon
        self.display = display
        self.item_id = item_id
        self.is_relationship = is_relationship
        self._children_store = None  # Lazily-created Gio.ListStore for children
    
    @GObject.Property
    def icon_text(self) -> str:
        return self.icon
    
    @GObject.Property
    def display_text(self) -> str:
        return self.display


def _build_children_store(extractor, item: ModelItem) -> Gio.ListStore | None:
    """Build a Gio.ListStore of ModelItem children for a given item.
    
    Returns None if the item has no children (so TreeListModel shows no expander).
    """
    if item.is_relationship:
        return None
    
    children = []
    
    # If this is the synthetic "Relationships" root node
    if item.item_id == "__relationships__":
        for rel in extractor.relationships:
            source_name = extractor.elements[rel.source_id].name if rel.source_id in extractor.elements else "?"
            target_name = extractor.elements[rel.target_id].name if rel.target_id in extractor.elements else "?"
            display = f"{source_name} -> {target_name}  {rel.label}"
            icon = "[C]" if rel.relationship_type == "composition" else "[A]"
            children.append(ModelItem(icon, display, rel.id, is_relationship=True))
        if not children:
            return None
        store = Gio.ListStore.new(ModelItem.__gtype__)
        for child in children:
            store.append(child)
        return store
    
    # Real element: get its children from the extractor
    elem = extractor.elements.get(item.item_id)
    if not elem or not elem.children:
        return None
    
    store = Gio.ListStore.new(ModelItem.__gtype__)
    for child_id in elem.children:
        child_elem = extractor.elements.get(child_id)
        if not child_elem:
            continue
        display = child_elem.name
        if child_elem.stereotype:
            display = f"<<{child_elem.stereotype}>> {child_elem.name}"
        if child_elem.element_type == 'package':
            icon = "PACKAGE"
        elif child_elem.element_type == 'part':
            icon = "part"
        elif child_elem.element_type == 'attribute':
            icon = "attr"
        else:
            icon = child_elem.element_type
        store.append(ModelItem(icon, display, child_id))
    return store


def _build_root_store(extractor) -> Gio.ListStore:
    """Build the root-level Gio.ListStore for the TreeListModel."""
    store = Gio.ListStore.new(ModelItem.__gtype__)
    
    added = set()
    for elem_id, elem in extractor.elements.items():
        if not elem.parent_id or elem.parent_id not in extractor.elements:
            if elem_id in added:
                continue
            display = elem.name
            if elem.stereotype:
                display = f"<<{elem.stereotype}>> {elem.name}"
            if elem.element_type == 'package':
                icon = "PACKAGE"
            elif elem.element_type == 'part':
                icon = "part"
            elif elem.element_type == 'attribute':
                icon = "attr"
            else:
                icon = elem.element_type
            store.append(ModelItem(icon, display, elem_id))
            added.add(elem_id)
    
    # Add the synthetic Relationships root
    if extractor.relationships:
        store.append(ModelItem("", "Relationships", "__relationships__"))
    
    return store


def create_model_browser(extractor, item_map, view):
    """Create a GTK4 ListView-based tree browser for model elements and relationships.
    
    Uses Gtk.TreeListModel + Gtk.ListView + Gtk.SignalListItemFactory
    (the modern GTK 4 replacement for Gtk.TreeView).
    
    Returns a Gtk.ScrolledWindow containing the ListView.
    """
    # Build the root store
    root_store = _build_root_store(extractor)
    
    # Create TreeListModel — the create_func returns children for each item
    def create_children_func(item: ModelItem, _data=None) -> Gio.ListModel | None:
        return _build_children_store(extractor, item)
    
    tree_model = Gtk.TreeListModel.new(root_store, False, True, create_children_func, None)
    
    # Wrap in SingleSelection for selection handling
    selection_model = Gtk.SingleSelection.new(tree_model)
    selection_model.set_autoselect(False)
    
    # Create the ListItem factory — builds a row widget for each TreeListRow
    factory = Gtk.SignalListItemFactory.new()
    
    def on_factory_setup(factory, list_item):
        """Create a row widget (horizontal box with icon + label)."""
        row_box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 6)
        row_box.set_margin_start(4)
        row_box.set_margin_end(4)
        row_box.set_margin_top(2)
        row_box.set_margin_bottom(2)
        
        icon_label = Gtk.Label.new("")
        icon_label.set_xalign(0.0)
        icon_label.set_width_chars(8)
        icon_label.add_css_class("caption")
        row_box.append(icon_label)
        
        name_label = Gtk.Label.new("")
        name_label.set_xalign(0.0)
        name_label.set_hexpand(True)
        row_box.append(name_label)
        
        list_item.set_child(row_box)
    
    def on_factory_bind(factory, list_item):
        """Populate the row widget with data from the TreeListRow."""
        tree_row = list_item.get_item()
        if tree_row is None:
            return
        model_item = tree_row.get_item()
        if model_item is None:
            return
        
        row_box = list_item.get_child()
        icon_label = row_box.get_first_child()
        name_label = icon_label.get_next_sibling()
        
        # Indent based on depth
        depth = tree_row.get_depth()
        row_box.set_margin_start(4 + depth * 12)
        
        icon_label.set_text(model_item.icon)
        name_label.set_text(model_item.display)
    
    factory.connect("setup", on_factory_setup)
    factory.connect("bind", on_factory_bind)
    
    # Create the ListView
    list_view = Gtk.ListView.new(selection_model, factory)
    list_view.set_show_separators(True)
    
    # Selection handling — highlight the corresponding diagram item
    def on_selection_changed(sel_model, position, n_items):
        selected_item = sel_model.get_selected_item()
        if selected_item is None:
            return
        # TreeListRow wraps the actual ModelItem
        model_item = selected_item.get_item() if hasattr(selected_item, 'get_item') else selected_item
        if model_item is None:
            return
        elem_id = model_item.item_id
        if elem_id and elem_id in item_map:
            view.selection.focused_item = item_map[elem_id]
    
    selection_model.connect("selection-changed", on_selection_changed)
    
    # Drag source — allow dragging element rows to the diagram
    drag_source = Gtk.DragSource.new()
    drag_source.set_actions(Gdk.DragAction.COPY)
    
    def on_prepare_drag(source, x, y):
        selected = selection_model.get_selected_item()
        if selected is None:
            return None
        # Get the ModelItem from the TreeListRow
        model_item = selected.get_item() if hasattr(selected, 'get_item') else selected
        if model_item is None or not model_item.item_id or model_item.is_relationship:
            return None
        content = Gdk.ContentProvider.new_for_value(model_item.item_id)
        return content
    
    drag_source.connect("prepare", on_prepare_drag)
    list_view.add_controller(drag_source)
    
    # Put in a scrolled window
    scrolled = Gtk.ScrolledWindow.new()
    scrolled.set_vexpand(True)
    scrolled.set_child(list_view)
    # Store references for reloading
    scrolled._list_view = list_view
    scrolled._selection_model = selection_model
    
    return scrolled


def rebuild_model_browser(browser_scrolled, extractor):
    """Rebuild the model browser after a model reload.
    
    Replaces the root store and recreates the TreeListModel.
    """
    list_view = browser_scrolled._list_view
    
    # Build new root store
    root_store = _build_root_store(extractor)
    
    # Create new TreeListModel
    def create_children_func(item: ModelItem, _data=None) -> Gio.ListModel | None:
        return _build_children_store(extractor, item)
    
    tree_model = Gtk.TreeListModel.new(root_store, False, True, create_children_func, None)
    
    # Create new selection model
    selection_model = Gtk.SingleSelection.new(tree_model)
    selection_model.set_autoselect(False)
    
    # Reconnect selection handler (need to pass item_map and view from closure)
    # We'll store the handler data on the scrolled window
    item_map = getattr(browser_scrolled, '_item_map', {})
    view = getattr(browser_scrolled, '_view', None)
    
    def on_selection_changed(sel_model, position, n_items):
        selected_item = sel_model.get_selected_item()
        if selected_item is None:
            return
        model_item = selected_item.get_item() if hasattr(selected_item, 'get_item') else selected_item
        if model_item is None:
            return
        elem_id = model_item.item_id
        if elem_id and elem_id in item_map and view:
            view.selection.focused_item = item_map[elem_id]
    
    selection_model.connect("selection-changed", on_selection_changed)
    
    # Update the list view
    list_view.set_model(selection_model)
    
    # Store new references
    browser_scrolled._selection_model = selection_model


def reload_model(sysml_text, extractor, canvas, item_map, browser_scrolled, view):
    """Reload the SysML model and reset the diagram.
    
    Clears the canvas, re-parses the model text, rebuilds the model browser,
    and resets the item_map.
    """
    # Clear the canvas
    for item in list(canvas.get_all_items()):
        canvas.remove(item)
    item_map.clear()
    
    # Re-parse the model
    extractor.elements.clear()
    extractor.relationships.clear()
    extractor._id_counter = 0
    extractor.extract_from_text(sysml_text)
    
    # Store references for the selection handler
    browser_scrolled._item_map = item_map
    browser_scrolled._view = view
    
    # Rebuild the model browser tree
    rebuild_model_browser(browser_scrolled, extractor)
    
    # Reset the view
    view.model = canvas
    
    print(f"Model reloaded: {len(extractor.elements)} elements, {len(extractor.relationships)} relationships")


def create_window(canvas, app, extractor, item_map, title="SysML v2 Diagrammer"):
    """Create a GTK window with the gaphas view"""
    
    view = GtkView()
    view.model = canvas
    
    # Setup tools
    view.remove_all_controllers()
    view.add_controller(item_tool())
    for tool in zoom_tools():
        view.add_controller(tool)
    view.add_controller(pan_tool())
    view.add_controller(hover_tool())
    
    rubberband_state = RubberbandState()
    view.add_controller(rubberband_tool(rubberband_state))
    
    # Setup painters
    painter = ItemPainter(view.selection)
    view.painter = (
        PainterChain()
        .append(painter)
        .append(HandlePainter(view))
    )
    view.bounding_box_painter = painter
    
    # --- Drop target: accept dragged model elements onto the canvas ---
    drop_target = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.COPY)
    
    def on_drop_value(value, x, y):
        """Handle a dropped element ID from the model browser."""
        elem_id = value
        if not elem_id or elem_id not in extractor.elements:
            return False
        
        # Convert view/GTK coordinates to canvas coordinates using the
        # inverse of the view's view-to-canvas matrix.
        from gaphas.matrix import Matrix as GaphasMatrix
        inv = GaphasMatrix(*view.matrix.tuple())
        inv.invert()
        canvas_x, canvas_y = inv.transform_point(float(x), float(y))
        
        # Create the item at the drop position
        item = create_item_on_canvas(canvas, extractor, elem_id, canvas_x, canvas_y, item_map)
        if item:
            print(f"Added '{extractor.elements[elem_id].name}' to diagram at ({canvas_x:.0f}, {canvas_y:.0f})")
            return True
        return False
    
    def on_drop_drop(target, value, x, y):
        return on_drop_value(value, x, y)
    
    drop_target.connect("drop", on_drop_drop)
    view.add_controller(drop_target)
    
    # Create window
    window = Gtk.Window()
    window.set_title(title)
    window.set_default_size(1400, 800)
    
    # --- Menu bar ---
    menu_bar = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    
    # Build a GMenu for the menu bar
    menu_model = Gio.Menu.new()
    
    file_menu = Gio.Menu.new()
    file_menu.append("Load SysML…", "app.load_sysml")
    file_menu.append("Save Layout", "app.save_layout")
    file_menu.append("Load Layout", "app.load_layout")
    file_menu.append_section(None, Gio.Menu.new_section(None, None)) if False else None
    export_section = Gio.Menu.new()
    export_section.append("Export SVG", "app.export_svg")
    export_section.append("Export PNG", "app.export_png")
    file_menu.append_section("Export", export_section)
    file_menu.append("Quit", "app.quit")
    menu_model.append_submenu("File", file_menu)
    
    menu_bar_widget = Gtk.PopoverMenuBar.new_from_model(menu_model)
    menu_bar.append(menu_bar_widget)
    
    # --- Layout: [Menu Bar] / [Model Browser | Diagram | Styling Controls] ---
    main_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    main_box.append(menu_bar)
    
    hbox = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 6)
    main_box.append(hbox)
    window.set_child(main_box)
    
    # --- Left: Model browser ---
    model_label = Gtk.Label.new("Model Browser")
    model_label.set_halign(Gtk.Align.START)
    left_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 4)
    left_box.set_size_request(250, -1)
    left_box.append(model_label)
    model_browser = create_model_browser(extractor, item_map, view)
    model_browser.set_vexpand(True)
    left_box.append(model_browser)
    hbox.append(left_box)
    
    # --- Center: Diagram view (wrapped in overlay for popover support) ---
    overlay = Gtk.Overlay()
    overlay.set_hexpand(True)
    overlay.set_vexpand(True)
    overlay.set_child(view)
    
    scrolled = Gtk.ScrolledWindow()
    scrolled.set_child(overlay)
    hbox.append(scrolled)
    
    # --- Right: Styling controls ---
    vbox = Gtk.Box.new(Gtk.Orientation.VERTICAL, 6)
    vbox.set_size_request(220, -1)
    hbox.append(vbox)
    
    # --- Export section ---
    label = Gtk.Label.new("Export:")
    label.set_halign(Gtk.Align.START)
    vbox.append(label)
    
    svg_button = Gtk.Button.new_with_label("Export SVG")
    
    def on_svg_clicked(button):
        import cairo
        painter = ItemPainter()
        
        surface = cairo.SVGSurface("sysml_diagram.svg", 1200, 800)
        cr = cairo.Context(surface)
        painter.paint(items=list(canvas.get_all_items()), cairo=cr)
        cr.show_page()
        surface.flush()
        surface.finish()
        print("SVG exported to: sysml_diagram.svg")
    
    svg_button.connect("clicked", on_svg_clicked)
    vbox.append(svg_button)
    
    png_button = Gtk.Button.new_with_label("Export PNG")
    
    def on_png_clicked(button):
        import cairo
        painter = ItemPainter()
        
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1200, 800)
        cr = cairo.Context(surface)
        painter.paint(items=list(canvas.get_all_items()), cairo=cr)
        cr.show_page()
        surface.write_to_png("sysml_diagram.png")
        print("PNG exported to: sysml_diagram.png")
    
    png_button.connect("clicked", on_png_clicked)
    vbox.append(png_button)
    
    # --- Save / Load layout ---
    vbox.append(Gtk.Separator.new(Gtk.Orientation.HORIZONTAL))
    label2 = Gtk.Label.new("Diagram State:")
    label2.set_halign(Gtk.Align.START)
    vbox.append(label2)
    
    save_button = Gtk.Button.new_with_label("Save Layout")
    
    def on_save_clicked(button):
        state = DiagramState()
        state.extract_from_canvas(canvas, item_map, extractor)
        state.save_to_file("diagram_layout.json")
        print("Layout saved to: diagram_layout.json")
    
    save_button.connect("clicked", on_save_clicked)
    vbox.append(save_button)
    
    load_button = Gtk.Button.new_with_label("Load Layout")
    
    def on_load_clicked(button):
        import os
        if not os.path.exists("diagram_layout.json"):
            print("No saved layout found (diagram_layout.json)")
            return
        state = DiagramState()
        state.load_from_file("diagram_layout.json")
        state.apply_to_canvas(canvas, item_map, extractor)
        print("Layout loaded from: diagram_layout.json")
    
    load_button.connect("clicked", on_load_clicked)
    vbox.append(load_button)
    
    # --- Color customization ---
    vbox.append(Gtk.Separator.new(Gtk.Orientation.HORIZONTAL))
    label3 = Gtk.Label.new("Customize Selected:")
    label3.set_halign(Gtk.Align.START)
    vbox.append(label3)
    
    fill_label = Gtk.Label.new("Fill Color:")
    fill_label.set_halign(Gtk.Align.START)
    vbox.append(fill_label)
    
    fill_button = Gtk.ColorButton.new()
    fill_button.set_use_alpha(False)
    
    def on_fill_color_set(btn):
        item = view.selection.focused_item
        if item and hasattr(item, 'fill_color'):
            rgba = btn.get_rgba()
            hex_color = "#%02X%02X%02X" % (
                int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255)
            )
            item.fill_color = hex_color
    
    fill_button.connect("color-set", on_fill_color_set)
    vbox.append(fill_button)
    
    stroke_label = Gtk.Label.new("Stroke Color:")
    stroke_label.set_halign(Gtk.Align.START)
    vbox.append(stroke_label)
    
    stroke_button = Gtk.ColorButton.new()
    stroke_button.set_use_alpha(False)
    
    def on_stroke_color_set(btn):
        item = view.selection.focused_item
        if item and hasattr(item, 'stroke_color'):
            rgba = btn.get_rgba()
            hex_color = "#%02X%02X%02X" % (
                int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255)
            )
            item.stroke_color = hex_color
    
    stroke_button.connect("color-set", on_stroke_color_set)
    vbox.append(stroke_button)
    
    # Line width spin button
    lw_label = Gtk.Label.new("Line Width:")
    lw_label.set_halign(Gtk.Align.START)
    vbox.append(lw_label)
    
    lw_spin = Gtk.SpinButton.new_with_range(0.5, 10.0, 0.5)
    lw_spin.set_value(2.0)
    
    def on_line_width_changed(spin):
        item = view.selection.focused_item
        if item and hasattr(item, 'line_width'):
            item.line_width = spin.get_value()
    
    lw_spin.connect("value-changed", on_line_width_changed)
    vbox.append(lw_spin)
    
    # Corner radius spin button (for parts)
    cr_label = Gtk.Label.new("Corner Radius:")
    cr_label.set_halign(Gtk.Align.START)
    vbox.append(cr_label)
    
    cr_spin = Gtk.SpinButton.new_with_range(0.0, 50.0, 1.0)
    cr_spin.set_value(10.0)
    
    def on_corner_radius_changed(spin):
        item = view.selection.focused_item
        if item and hasattr(item, 'corner_radius'):
            item.corner_radius = spin.get_value()
    
    cr_spin.connect("value-changed", on_corner_radius_changed)
    vbox.append(cr_spin)
    
    # Font size spin button
    fs_label = Gtk.Label.new("Font Size:")
    fs_label.set_halign(Gtk.Align.START)
    vbox.append(fs_label)
    
    fs_spin = Gtk.SpinButton.new_with_range(6.0, 32.0, 1.0)
    fs_spin.set_value(14.0)
    
    def on_font_size_changed(spin):
        item = view.selection.focused_item
        if item and hasattr(item, 'font_size'):
            item.font_size = spin.get_value()
    
    fs_spin.connect("value-changed", on_font_size_changed)
    vbox.append(fs_spin)
    
    # --- Right-click context menu for diagram items ---
    # Set up after `view` is in the toplevel hierarchy so popovers can realize.
    right_click = Gtk.GestureClick.new()
    right_click.set_button(3)  # Right mouse button
    right_click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    
    def on_right_click(gesture, n_press, x, y):
        if n_press != 1:
            return
        
        print(f"Right click at ({x}, {y})")
        
        # Convert view coordinates to canvas coordinates
        from gaphas.matrix import Matrix as GaphasMatrix
        inv = GaphasMatrix(*view.matrix.tuple())
        inv.invert()
        cx, cy = inv.transform_point(float(x), float(y))
        
        # Find an item at this canvas position
        target_item = None
        for item in canvas.get_all_items():
            # For elements (parts, attributes): hit-test by bounding box
            if hasattr(item, 'matrix_i2c') and hasattr(item, 'width'):
                ix = float(item.matrix_i2c[4])
                iy = float(item.matrix_i2c[5])
                w = float(item.width)
                h = float(getattr(item, 'height', 0))
                if ix <= cx <= ix + w and iy <= cy <= iy + h:
                    target_item = item
                    break
            # For lines: use the item's point() distance method
            elif hasattr(item, 'point') and hasattr(item, 'handles'):
                try:
                    # Transform click point to item's local coords
                    from gaphas.matrix import Matrix as GaphasMatrix
                    inv_m = GaphasMatrix(*item.matrix_i2c.tuple())
                    inv_m.invert()
                    lx, ly = inv_m.transform_point(cx, cy)
                    dist = item.point(lx, ly)
                    if dist < 10.0:  # within 10px of the line
                        target_item = item
                        break
                except Exception:
                    continue
        
        if target_item is None:
            print("  No item found at click position")
            return
        
        print(f"  Found item: {getattr(target_item, 'name', getattr(target_item, 'relationship_type', '?'))}")
        
        # Build a popover with real buttons (more reliable than GMenu + action groups)
        box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 2)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(4)
        box.set_margin_bottom(4)
        
        # --- Options for Part items ---
        if isinstance(target_item, SysMLPartItem) and target_item.attributes:
            label_text = "Hide Attributes" if target_item.show_compartments else "Show Attributes"
            btn = Gtk.Button.new_with_label(label_text)
            btn.add_css_class("flat")
            btn.set_has_frame(False)
            btn.set_hexpand(True)
            
            def on_toggle_clicked(button, _item=target_item):
                _item.show_compartments = not _item.show_compartments
                canvas.connections.solve()
                popover.popdown()
            
            btn.connect("clicked", on_toggle_clicked)
            box.append(btn)
        
        # --- Options for Connection items ---
        if isinstance(target_item, SysMLConnectionItem):
            # Line geometry submenu
            geom_label = Gtk.Label.new("Line Geometry")
            geom_label.set_halign(Gtk.Align.START)
            geom_label.add_css_class("caption")
            box.append(geom_label)
            
            for style_name, style_val in [("Straight", "straight"), ("Orthogonal", "orthogonal"), ("Curved", "curved")]:
                btn = Gtk.Button.new_with_label(style_name)
                btn.add_css_class("flat")
                btn.set_has_frame(False)
                btn.set_hexpand(True)
                
                # Highlight current style
                if target_item.line_style == style_val:
                    btn.add_css_class("opaque")
                
                def on_geom_clicked(button, _item=target_item, _style=style_val, _canvas=canvas, _view=view):
                    _item.line_style = _style
                    if _style == "orthogonal":
                        # Orthogonal needs 3+ handles; split if only 2
                        if len(_item.handles()) < 3:
                            from gaphas.segment import Segment
                            seg = Segment(_item, _canvas)
                            seg.split_segment(0)
                        _item.orthogonal = True
                    else:
                        # Remove extra handles when leaving orthogonal
                        if _item.orthogonal:
                            _item.orthogonal = False
                            # Remove middle handles, keep only head and tail
                            handles = _item.handles()
                            while len(handles) > 2:
                                from gaphas.segment import Segment
                                seg = Segment(_item, _canvas)
                                seg.merge_segment(0)
                                handles = _item.handles()
                    # Request update to trigger redraw (guard against views not yet in scrolled windows)
                    try:
                        _canvas.request_update(_item)
                    except Exception:
                        pass
                    _canvas.connections.solve()
                    popover.popdown()
                
                btn.connect("clicked", on_geom_clicked)
                box.append(btn)
            
            # Separator
            box.append(Gtk.Separator.new(Gtk.Orientation.HORIZONTAL))
            
            # Label position submenu
            pos_label = Gtk.Label.new("Label Position")
            pos_label.set_halign(Gtk.Align.START)
            pos_label.add_css_class("caption")
            box.append(pos_label)
            
            for pos_name, pos_val in [("Source", "source"), ("Middle", "middle"), ("Target", "target")]:
                btn = Gtk.Button.new_with_label(pos_name)
                btn.add_css_class("flat")
                btn.set_has_frame(False)
                btn.set_hexpand(True)
                
                if target_item.label_pos == pos_val:
                    btn.add_css_class("opaque")
                
                def on_pos_clicked(button, _item=target_item, _pos=pos_val):
                    _item.label_pos = _pos
                    popover.popdown()
                
                btn.connect("clicked", on_pos_clicked)
                box.append(btn)
        
        if not box.get_first_child():
            print("  No menu items to show")
            return
        
        popover = Gtk.Popover.new()
        popover.set_child(box)
        
        rect = Gdk.Rectangle()
        rect.x = int(x)
        rect.y = int(y)
        rect.width = 1
        rect.height = 1
        popover.set_pointing_to(rect)
        popover.set_has_arrow(False)
        popover.set_position(Gtk.PositionType.BOTTOM)
        overlay.add_overlay(popover)
        
        def on_closed(pop):
            overlay.remove_overlay(pop)
        popover.connect("closed", on_closed)
        
        popover.popup()
        print("  Popover popped up")
    
    right_click.connect("pressed", on_right_click)
    view.add_controller(right_click)
    
    # --- App actions for the menu bar ---
    
    # File > Load SysML…
    def on_load_sysml(action, param):
        dialog = Gtk.FileDialog.new()
        dialog.set_title("Open SysML File")
        f = Gio.ListStore.new(Gio.File)
        ff = Gio.File.new_for_path(".")
        
        def on_response(dialog, result):
            try:
                file = dialog.open_finish(result)
                if file is None:
                    return
                filepath = file.get_path()
                with open(filepath, 'r', encoding='utf-8') as fh:
                    sysml_text = fh.read()
                reload_model(sysml_text, extractor, canvas, item_map, model_browser, view)
            except Exception as e:
                print(f"Error loading file: {e}")
        
        dialog.open(window, None, on_response)
    
    load_action = Gio.SimpleAction.new("load_sysml", None)
    load_action.connect("activate", on_load_sysml)
    app.add_action(load_action)
    
    # File > Save Layout
    def on_save_layout(action, param):
        state = DiagramState()
        state.extract_from_canvas(canvas, item_map, extractor)
        state.save_to_file("diagram_layout.json")
        print("Layout saved to: diagram_layout.json")
    
    save_layout_action = Gio.SimpleAction.new("save_layout", None)
    save_layout_action.connect("activate", on_save_layout)
    app.add_action(save_layout_action)
    
    # File > Load Layout
    def on_load_layout(action, param):
        import os
        if not os.path.exists("diagram_layout.json"):
            print("No saved layout found (diagram_layout.json)")
            return
        state = DiagramState()
        state.load_from_file("diagram_layout.json")
        state.apply_to_canvas(canvas, item_map, extractor)
        print("Layout loaded from: diagram_layout.json")
    
    load_layout_action = Gio.SimpleAction.new("load_layout", None)
    load_layout_action.connect("activate", on_load_layout)
    app.add_action(load_layout_action)
    
    # File > Export SVG
    def on_export_svg(action, param):
        import cairo
        painter = ItemPainter()
        surface = cairo.SVGSurface("sysml_diagram.svg", 1200, 800)
        cr = cairo.Context(surface)
        painter.paint(items=list(canvas.get_all_items()), cairo=cr)
        cr.show_page()
        surface.flush()
        surface.finish()
        print("SVG exported to: sysml_diagram.svg")
    
    export_svg_action = Gio.SimpleAction.new("export_svg", None)
    export_svg_action.connect("activate", on_export_svg)
    app.add_action(export_svg_action)
    
    # File > Export PNG
    def on_export_png(action, param):
        import cairo
        painter = ItemPainter()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1200, 800)
        cr = cairo.Context(surface)
        painter.paint(items=list(canvas.get_all_items()), cairo=cr)
        cr.show_page()
        surface.write_to_png("sysml_diagram.png")
        print("PNG exported to: sysml_diagram.png")
    
    export_png_action = Gio.SimpleAction.new("export_png", None)
    export_png_action.connect("activate", on_export_png)
    app.add_action(export_png_action)
    
    # File > Quit
    quit_action = Gio.SimpleAction.new("quit", None)
    quit_action.connect("activate", lambda a, p: app.quit())
    app.add_action(quit_action)
    
    window.connect("close-request", lambda w: app.quit())
    window.present()
    
    return window


# Example SysML model
SYSML_EXAMPLE = """
package Vehicle {
    part def Engine {
        attribute power : Real;
        attribute torque : Real;
    }
    
    part def Wheel {
        attribute diameter : Real;
    }
    
    part def Driver {
    }
    
    part def Car {
        part engine : Engine;
        part wheels : Wheel[4];
        part seats : Driver[1..2];
    }
}
"""


def main():
    """Main entry point"""
    print("Starting SysML v2 Interactive Diagrammer...")
    print("Parsing SysML model...")
    
    # Parse the model for the tree browser, but start with a blank canvas
    extractor = ModelExtractor()
    extractor.extract_from_text(SYSML_EXAMPLE)
    
    canvas, item_map = create_blank_canvas(extractor)
    
    print(f"Model has {len(extractor.elements)} elements")
    print("Canvas is blank - drag elements from the model browser")
    print("Opening interactive window...")
    
    # Set up GLib event loop for gaphas async operations
    asyncio.set_event_loop_policy(GLibEventLoopPolicy())
    
    app = Gtk.Application.new("org.sysml.diagrammer", 0)
    
    def activate(app):
        window = create_window(canvas, app, extractor, item_map)
        app.add_window(window)
    
    app.connect("activate", activate)
    app.run()


if __name__ == "__main__":
    main()
