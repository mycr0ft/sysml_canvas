"""
Gaphas Integration - Bridge between sysmlpy models and gaphas diagrams
This module provides the integration layer for using gaphas as the diagramming backend.

NOTE: This requires GTK libraries to be installed. Install with:
  - Ubuntu/Debian: sudo apt-get install libcairo2-dev pkg-config python3-dev libgirepository1.0-dev gir1.2-gtk-3.0
  - Fedora: sudo dnf install cairo-devel gobject-introspection-devel gtk3-devel
  - macOS: brew install cairo gobject-introspection gtk+3
  - Then: pip install gaphas
"""

from typing import Optional, Any
from .model_extractor import DiagramElement, DiagramRelationship


class GaphasIntegration:
    """
    Integration layer for gaphas diagramming library.
    
    This class provides methods to:
    1. Convert sysmlpy models to gaphas items
    2. Create custom SysML v2 diagram items
    3. Handle bidirectional synchronization between textual and graphical representations
    """
    
    def __init__(self):
        self.canvas = None
        self.model = None
        self._item_map = {}  # Maps diagram element IDs to gaphas items
        
    def setup_canvas(self):
        """
        Initialize gaphas canvas and model.
        
        This requires gaphas to be installed with GTK support.
        
        Example:
            from gaphas import Canvas, GtkView
            from gaphas.model import Model
            
            self.canvas = Canvas()
            self.model = Model()
        """
        try:
            from gaphas import Canvas
            from gaphas.model import Model
            
            self.canvas = Canvas()
            self.model = Model()
            print("Gaphas canvas initialized successfully")
        except ImportError as e:
            print(f"Gaphas not available: {e}")
            print("Install with: pip install gaphas")
            print("Also requires GTK libraries (see module docstring)")
            raise
    
    def create_sysml_items(self, elements: dict[str, DiagramElement]):
        """
        Create gaphas items for each diagram element.
        
        This would create custom SysML v2 items that extend gaphas Item class.
        """
        if not self.canvas:
            raise RuntimeError("Canvas not initialized. Call setup_canvas() first.")
        
        for elem_id, elem in elements.items():
            item = self._create_item_for_element(elem)
            if item:
                self.canvas.add(item)
                self._item_map[elem_id] = item
    
    def _create_item_for_element(self, elem: DiagramElement) -> Optional[Any]:
        """
        Create a gaphas item for a diagram element.
        
        This would create custom items like:
        - PartItem for part definitions/usages
        - PackageItem for packages
        - AttributeItem for attributes
        - PortItem for ports
        - ConnectionItem for connections
        
        Each item would:
        1. Extend gaphas.Item
        2. Define visual representation (draw method)
        3. Handle user interactions (move, resize, connect)
        4. Maintain reference to sysmlpy element for synchronization
        """
        # Example implementation (would need actual gaphas classes):
        """
        from gaphas.item import Item
        from gaphas.geometry import Rectangle
        
        class SysMLPartItem(Item):
            def __init__(self, diagram_element: DiagramElement):
                super().__init__()
                self.diagram_element = diagram_element
                self.min_width = 100
                self.min_height = 60
                self.matrix = Matrix()
                
            def draw(self, context):
                # Draw the part box
                cr = context.cairo
                cr.rectangle(0, 0, self.width, self.height)
                cr.set_source_rgb(1, 0.95, 0.9)  # Light orange
                cr.fill_preserve()
                cr.set_source_rgb(0, 0, 0)
                cr.set_line_width(2)
                cr.stroke()
                
                # Draw stereotype
                if self.diagram_element.stereotype:
                    cr.move_to(10, 15)
                    cr.set_font_size(10)
                    cr.show_text(f"<<{self.diagram_element.stereotype}>>")
                
                # Draw name
                cr.move_to(10, 35)
                cr.set_font_size(12)
                cr.select_font_face("", cairo.FONT_WEIGHT_BOLD)
                cr.show_text(self.diagram_element.name)
            
            def point(self, x, y):
                # Handle point-in-item detection
                return 0 <= x <= self.width and 0 <= y <= self.height
        
        # Create appropriate item type
        if elem.element_type == 'part':
            return SysMLPartItem(elem)
        elif elem.element_type == 'package':
            return SysMLPackageItem(elem)
        # ... etc
        """
        return None
    
    def create_connections(self, relationships: list[DiagramRelationship]):
        """
        Create gaphas connections between items.
        
        This would create Line items that connect the diagram items.
        """
        if not self.canvas:
            raise RuntimeError("Canvas not initialized. Call setup_canvas() first.")
        
        for rel in relationships:
            source_item = self._item_map.get(rel.source_id)
            target_item = self._item_map.get(rel.target_id)
            
            if source_item and target_item:
                connection = self._create_connection(rel, source_item, target_item)
                if connection:
                    self.canvas.add(connection)
    
    def _create_connection(self, rel: DiagramRelationship, source_item: Any, target_item: Any) -> Optional[Any]:
        """
        Create a gaphas connection between two items.
        
        This would create Line items with appropriate styling based on relationship type.
        """
        # Example implementation:
        """
        from gaphas.connector import Line
        
        class SysMLConnection(Line):
            def __init__(self, relationship: DiagramRelationship, source, target):
                super().__init__()
                self.relationship = relationship
                self.head = source
                self.tail = target
                
                # Set line style based on relationship type
                if relationship.relationship_type == 'composition':
                    self.head_end = CompositionHead()
                elif relationship.relationship_type == 'aggregation':
                    self.head_end = AggregationHead()
            
            def draw(self, context):
                super().draw(context)
                # Draw label if any
                if self.relationship.label:
                    cr = context.cairo
                    cr.move_to(self.line[0].x, self.line[0].y)
                    cr.show_text(self.relationship.label)
        
        return SysMLConnection(rel, source_item, target_item)
        """
        return None
    
    def synchronize_to_textual(self) -> str:
        """
        Synchronize graphical changes back to textual SysML v2 representation.
        
        This would:
        1. Collect all changes from gaphas items
        2. Update the sysmlpy model accordingly
        3. Generate updated SysML v2 text
        
        Returns:
            str: Updated SysML v2 textual representation
        """
        # Example implementation:
        """
        from sysmlpy.formatting import format_model
        
        # Update model based on graphical changes
        for elem_id, item in self._item_map.items():
            # Get position, size, etc. from item
            # Update corresponding sysmlpy element
            pass
        
        # Generate textual representation
        return format_model(self.model)
        """
        return ""
    
    def handle_element_move(self, elem_id: str, new_position: tuple[float, float]):
        """
        Handle when a user moves an element in the diagram.
        
        This could:
        1. Update layout metadata (not part of SysML semantics)
        2. Trigger auto-layout if needed
        3. Maintain semantic relationships
        """
        # Position is visual-only, doesn't affect semantic model
        pass
    
    def handle_element_resize(self, elem_id: str, new_size: tuple[float, float]):
        """
        Handle when a user resizes an element in the diagram.
        
        Size is visual-only, doesn't affect semantic model.
        """
        pass
    
    def handle_connection_created(self, source_id: str, target_id: str, connection_type: str):
        """
        Handle when a user creates a new connection in the diagram.
        
        This would:
        1. Create a new relationship in the sysmlpy model
        2. Update the textual representation
        3. Add the connection to the diagram
        """
        pass
    
    def handle_element_created(self, element_type: str, position: tuple[float, float]):
        """
        Handle when a user creates a new element in the diagram.
        
        This would:
        1. Create a new element in the sysmlpy model
        2. Generate a unique name
        3. Add the element to the diagram
        4. Update the textual representation
        """
        pass
    
    def handle_element_deleted(self, elem_id: str):
        """
        Handle when a user deletes an element from the diagram.
        
        This would:
        1. Remove the element from the sysmlpy model
        2. Remove all connected relationships
        3. Update the textual representation
        4. Remove from diagram
        """
        pass
    
    def export_svg(self, svg_path: str, width: int = 800, height: int = 600):
        """
        Export the current diagram to SVG format.
        
        This uses Cairo's SVG surface to render the gaphas canvas to SVG.
        
        Parameters:
            svg_path: Path where the SVG file should be saved
            width: Width of the SVG canvas in pixels
            height: Height of the SVG canvas in pixels
        
        Example usage:
            integration.export_svg("diagram.svg", 1200, 800)
        """
        if not self.canvas:
            raise RuntimeError("Canvas not initialized. Call setup_canvas() first.")
        
        try:
            import cairo
            from gaphas.painter import ItemPainter
            
            # Create SVG surface
            surface = cairo.SVGSurface(svg_path, width, height)
            cr = cairo.Context(surface)
            
            # Paint all items
            painter = ItemPainter()
            items = list(self.canvas.get_all_items())
            painter.paint(items=items, cairo=cr)
            
            # Finalize
            cr.show_page()
            surface.flush()
            surface.finish()
            
            print(f"SVG exported to: {svg_path}")
            
        except ImportError as e:
            print(f"Cannot export SVG: {e}")
            print("Ensure cairo and gaphas are installed")
            raise
    
    def export_png(self, png_path: str, width: int = 800, height: int = 600):
        """
        Export the current diagram to PNG format.
        
        This uses Cairo's image surface to render the gaphas canvas to PNG.
        
        Parameters:
            png_path: Path where the PNG file should be saved
            width: Width of the PNG image in pixels
            height: Height of the PNG image in pixels
        
        Example usage:
            integration.export_png("diagram.png", 1200, 800)
        """
        if not self.canvas:
            raise RuntimeError("Canvas not initialized. Call setup_canvas() first.")
        
        try:
            import cairo
            from gaphas.painter import ItemPainter
            
            # Create image surface
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
            cr = cairo.Context(surface)
            
            # Paint all items
            painter = ItemPainter()
            items = list(self.canvas.get_all_items())
            painter.paint(items=items, cairo=cr)
            
            # Save to PNG
            cr.show_page()
            surface.write_to_png(png_path)
            
            print(f"PNG exported to: {png_path}")
            
        except ImportError as e:
            print(f"Cannot export PNG: {e}")
            print("Ensure cairo and gaphas are installed")
            raise


class SysMLDiagramItem:
    """
    Base class for SysML v2 diagram items.
    
    This would extend gaphas.Item and provide common functionality
    for all SysML diagram elements.
    
    Example implementation:
    
    from gaphas.item import Item
    from gaphas.geometry import Rectangle
    
    class SysMLDiagramItem(Item):
        def __init__(self, diagram_element: DiagramElement):
            super().__init__()
            self.diagram_element = diagram_element
            self.min_width = 100
            self.min_height = 60
            self.width = 100
            self.height = 60
            
        def draw(self, context):
            cr = context.cairo
            
            # Draw background
            cr.rectangle(0, 0, self.width, self.height)
            cr.set_source_rgb(*self._get_background_color())
            cr.fill_preserve()
            
            # Draw border
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(2)
            cr.stroke()
            
            # Draw stereotype
            if self.diagram_element.stereotype:
                cr.move_to(10, 15)
                cr.set_font_size(10)
                cr.show_text(f"<<{self.diagram_element.stereotype}>>")
            
            # Draw name
            cr.move_to(10, 35)
            cr.set_font_size(12)
            cr.select_font_face("", cairo.FONT_WEIGHT_BOLD)
            cr.show_text(self.diagram_element.name)
        
        def _get_background_color(self) -> tuple[float, float, float]:
            colors = {
                'package': (0.91, 0.96, 0.97),
                'part': (1.0, 0.96, 0.90),
                'attribute': (0.94, 0.94, 0.94),
                'port': (0.91, 0.97, 0.91),
            }
            return colors.get(self.diagram_element.element_type, (1, 1, 1))
        
        def point(self, x, y):
            return 0 <= x <= self.width and 0 <= y <= self.height
        
        def get_handle(self, pos):
            # Return handles for resizing
            return None
    """
    pass


class SysMLConnectionItem:
    """
    Base class for SysML v2 connection items.
    
    This would extend gaphas.Line and provide common functionality
    for all SysML relationships.
    
    Example implementation:
    
    from gaphas.connector import Line
    
    class SysMLConnectionItem(Line):
        def __init__(self, relationship: DiagramRelationship):
            super().__init__()
            self.relationship = relationship
            
        def draw(self, context):
            super().draw(context)
            
            # Draw label if any
            if self.relationship.label:
                cr = context.cairo
                mid_point = self.line[len(self.line) // 2]
                cr.move_to(mid_point.x, mid_point.y - 10)
                cr.show_text(self.relationship.label)
    """
    pass
