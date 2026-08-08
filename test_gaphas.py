#!/usr/bin/env python3
"""
Headless test for Gaphas integration

This verifies that gaphas is working and can:
1. Create a canvas
2. Add items
3. Export to SVG/PNG
"""

import cairo
from gaphas import Canvas, Element, Line
from gaphas.painter import ItemPainter

from sysml_diagrammer import ModelExtractor


class SysMLPartItem(Element):
    """Custom item for SysML parts"""
    
    def __init__(self, connections, name, stereotype="def"):
        super().__init__(connections, width=120, height=80)
        self.name = name
        self.stereotype = stereotype
    
    def draw(self, context):
        """Draw the part box"""
        cr = context.cairo
        
        # Draw background
        cr.rectangle(0, 0, self.width, self.height)
        cr.set_source_rgb(1.0, 0.96, 0.90)  # Light orange
        cr.fill_preserve()
        
        # Draw border
        cr.set_source_rgb(0, 0, 0)
        cr.set_line_width(2)
        cr.stroke()
        
        # Draw stereotype
        if self.stereotype:
            cr.move_to(10, 20)
            cr.set_font_size(10)
            cr.set_source_rgb(0.5, 0.5, 0.5)
            cr.show_text(f"<<{self.stereotype}>>")
        
        # Draw name
        cr.move_to(10, 45)
        cr.set_font_size(14)
        cr.set_source_rgb(0, 0, 0)
        cr.select_font_face("", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.show_text(self.name)


class SysMLAttributeItem(Element):
    """Custom item for SysML attributes"""
    
    def __init__(self, connections, name):
        super().__init__(connections, width=100, height=40)
        self.name = name
    
    def draw(self, context):
        """Draw the attribute box"""
        cr = context.cairo
        
        # Draw background
        cr.rectangle(0, 0, self.width, self.height)
        cr.set_source_rgb(0.94, 0.94, 0.94)  # Light gray
        cr.fill_preserve()
        
        # Draw border
        cr.set_source_rgb(0, 0, 0)
        cr.set_line_width(1)
        cr.stroke()
        
        # Draw name
        cr.move_to(10, 25)
        cr.set_font_size(12)
        cr.set_source_rgb(0, 0, 0)
        cr.show_text(self.name)


class SysMLConnectionItem(Line):
    """Custom line for SysML relationships"""
    
    def __init__(self, relationship_type="composition"):
        super().__init__()
        self.relationship_type = relationship_type
    
    def draw_head(self, context):
        """Draw the head of the connection"""
        cr = context.cairo
        
        if self.relationship_type == "composition":
            # Draw filled diamond
            cr.move_to(0, 0)
            cr.line_to(10, -5)
            cr.line_to(20, 0)
            cr.line_to(10, 5)
            cr.close_path()
            cr.set_source_rgb(0, 0, 0)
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
            cr.set_source_rgb(0, 0, 0)
            cr.stroke()
        
        # Start line from diamond
        cr.move_to(20, 0)
    
    def draw_tail(self, context):
        """Draw the tail of the connection"""
        cr = context.cairo
        cr.line_to(0, 0)
        cr.stroke()


def create_sysml_canvas(sysml_text):
    """Create a gaphas canvas from SysML text"""
    
    # Parse the model
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    # Create canvas
    canvas = Canvas()
    item_map = {}
    
    # Create items for each element
    y_offset = 50
    x_offset = 50
    
    for elem_id, elem in elements.items():
        if elem.element_type == 'part':
            item = SysMLPartItem(canvas.connections, elem.name, elem.stereotype)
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
    
    return canvas, item_map


def export_svg(canvas, filename, width=1200, height=800):
    """Export canvas to SVG"""
    painter = ItemPainter()
    
    surface = cairo.SVGSurface(filename, width, height)
    cr = cairo.Context(surface)
    painter.paint(items=list(canvas.get_all_items()), cairo=cr)
    cr.show_page()
    surface.flush()
    surface.finish()
    
    print(f"SVG exported to: {filename}")


def export_png(canvas, filename, width=1200, height=800):
    """Export canvas to PNG"""
    painter = ItemPainter()
    
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(surface)
    painter.paint(items=list(canvas.get_all_items()), cairo=cr)
    cr.show_page()
    surface.write_to_png(filename)
    
    print(f"PNG exported to: {filename}")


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
    
    part def Car {
        part engine : Engine;
        part wheels : Wheel[4];
    }
}
"""


def main():
    """Main entry point"""
    print("=" * 60)
    print("Gaphas Integration Test")
    print("=" * 60)
    
    print("\n1. Parsing SysML model...")
    canvas, item_map = create_sysml_canvas(SYSML_EXAMPLE)
    
    print(f"   Created canvas with {len(item_map)} items")
    print(f"   Items in canvas: {len(list(canvas.get_all_items()))}")
    
    print("\n2. Exporting to SVG...")
    export_svg(canvas, "gaphas_test.svg")
    
    print("\n3. Exporting to PNG...")
    export_png(canvas, "gaphas_test.png")
    
    print("\n4. Test completed successfully!")
    print("   Gaphas is working and can render SysML diagrams")
    print("=" * 60)


if __name__ == "__main__":
    main()
