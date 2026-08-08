#!/usr/bin/env python3
"""
Example usage of the SysML v2 Diagrammer

This demonstrates how to:
1. Parse SysML v2 textual notation
2. Extract diagram elements
3. Render a visual diagram
4. (Future) Integrate with gaphas for interactive editing
"""

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend

from sysml_diagrammer import ModelExtractor, DiagramRenderer

# Example SysML v2 model
SYSML_EXAMPLE = """
package Vehicle {
    part def Engine {
        attribute power : Real;
        attribute torque : Real;
    }
    
    part def Wheel {
        attribute diameter : Real;
        attribute width : Real;
    }
    
    part def Transmission {
        attribute type : String;
        attribute gears : Integer;
    }
    
    part def Car {
        part engine : Engine;
        part frontLeftWheel : Wheel;
        part frontRightWheel : Wheel;
        part rearLeftWheel : Wheel;
        part rearRightWheel : Wheel;
        part transmission : Transmission;
    }
}

package ElectricVehicle {
    part def Battery {
        attribute capacity : Real;
        attribute voltage : Real;
    }
    
    part def Motor {
        attribute power : Real;
    }
    
    part def ElectricCar {
        part battery : Battery;
        part motor : Motor;
        part car : Vehicle::Car;
    }
}
"""

def main():
    print("=" * 60)
    print("SysML v2 Diagrammer - Prototype Demo")
    print("=" * 60)
    
    # Step 1: Parse and extract model elements
    print("\n1. Parsing SysML v2 model...")
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(SYSML_EXAMPLE)
    
    print(f"   Found {len(elements)} elements")
    print(f"   Found {len(relationships)} relationships")
    
    # Step 2: Display extracted elements
    print("\n2. Extracted elements:")
    for elem_id, elem in elements.items():
        indent = "   " * (0 if not elem.parent_id else 1)
        print(f"{indent}- {elem.element_type}: {elem.name} ({elem.stereotype})")
        if elem.children:
            for child_id in elem.children:
                child = elements[child_id]
                print(f"      - {child.element_type}: {child.name}")
    
    # Step 3: Render diagram
    print("\n3. Rendering diagram...")
    renderer = DiagramRenderer(figsize=(14, 10))
    renderer.render(
        elements,
        relationships,
        title="Vehicle System Architecture",
        save_path="vehicle_diagram.png",
        show=False
    )
    
    print("\n4. Diagram rendered successfully!")
    print("   - Saved to: vehicle_diagram.png")
    
    # Step 3b: Export as SVG
    print("\n3b. Exporting SVG...")
    renderer.export_svg(
        elements,
        relationships,
        title="Vehicle System Architecture",
        svg_path="vehicle_diagram.svg"
    )
    print("   - SVG saved to: vehicle_diagram.svg")
    
    # Step 4: Demonstrate model queries
    print("\n5. Model queries:")
    
    # Find all parts
    parts = [e for e in elements.values() if e.element_type == 'part']
    print(f"   - Total parts: {len(parts)}")
    
    # Find all attributes
    attributes = [e for e in elements.values() if e.element_type == 'attribute']
    print(f"   - Total attributes: {len(attributes)}")
    
    # Find specific element
    engine = extractor.get_element_by_name('Engine')
    if engine:
        print(f"   - Engine element: {engine.name} (type: {engine.element_type})")
        print(f"     Properties: {engine.properties}")
    
    print("\n" + "=" * 60)
    print("Demo complete!")
    print("=" * 60)
    print("\nNext steps for gaphas integration:")
    print("1. Install GTK libraries (see gaphas_integration.py)")
    print("2. Install gaphas: pip install gaphas")
    print("3. Use GaphasIntegration class for interactive editing")
    print("4. Implement bidirectional sync between graphical and textual")


if __name__ == "__main__":
    main()
