"""Tests for diagram state serialization"""

import json
import os
import tempfile

import pytest
from sysml_diagrammer import ModelExtractor
from sysml_diagrammer.diagram_state import DiagramState, ElementStyle, RelationshipStyle


def test_element_style_defaults():
    """Test ElementStyle default values"""
    style = ElementStyle()
    assert style.fill_color == "#FFF4E6"
    assert style.stroke_color == "#000000"
    assert style.line_width == 2.0
    assert style.corner_radius == 10.0
    assert style.font_size == 14.0
    assert style.matrix == [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]


def test_relationship_style_defaults():
    """Test RelationshipStyle default values"""
    style = RelationshipStyle()
    assert style.relationship_type == "composition"
    assert style.label == ""
    assert style.label_pos == "target"
    assert style.stroke_color == "#000000"
    assert style.line_width == 2.0


def test_qualified_name():
    """Test qualified name extraction for stable serialization keys"""
    sysml_text = """
    package Vehicle {
        part def Car {
            part engine : Engine;
        }
    }
    """
    extractor = ModelExtractor()
    elements, _ = extractor.extract_from_text(sysml_text)
    
    # Find the engine part
    for elem_id, elem in elements.items():
        if elem.name == 'engine':
            qname = extractor.get_qualified_name(elem_id)
            assert qname == "Vehicle::Car::engine"
            break


def test_relationship_key():
    """Test relationship key generation"""
    sysml_text = """
    package Vehicle {
        part def Car {
            part engine : Engine;
        }
        part def Engine {
        }
    }
    """
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    for rel in relationships:
        if elements[rel.target_id].name == 'Engine':
            key = extractor.get_relationship_key(rel)
            assert "->" in key
            assert "Engine" in key


def test_save_and_load_json():
    """Test saving and loading diagram state to/from JSON file"""
    state = DiagramState()
    
    # Add some element styles
    state.elements["Vehicle::Engine"] = ElementStyle(
        matrix=[1.0, 0.0, 0.0, 1.0, 100.0, 200.0],
        width=150.0,
        height=90.0,
        fill_color="#FF0000",
        stroke_color="#0000FF",
        line_width=3.0,
        corner_radius=15.0,
        font_size=16.0,
    )
    
    # Add some relationship styles
    state.relationships["Vehicle::Car->Vehicle::Engine"] = RelationshipStyle(
        relationship_type="composition",
        label="[1]",
        label_pos="target",
        stroke_color="#00FF00",
        line_width=2.5,
        handle_positions=[[170.0, 90.0], [100.0, 200.0]],
    )
    
    # Save to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        filename = f.name
    
    try:
        state.save_to_file(filename)
        
        # Load into a new state
        loaded = DiagramState()
        loaded.load_from_file(filename)
        
        # Verify elements
        assert "Vehicle::Engine" in loaded.elements
        elem = loaded.elements["Vehicle::Engine"]
        assert elem.fill_color == "#FF0000"
        assert elem.stroke_color == "#0000FF"
        assert elem.width == 150.0
        assert elem.height == 90.0
        assert elem.matrix == [1.0, 0.0, 0.0, 1.0, 100.0, 200.0]
        assert elem.line_width == 3.0
        assert elem.corner_radius == 15.0
        assert elem.font_size == 16.0
        
        # Verify relationships
        assert "Vehicle::Car->Vehicle::Engine" in loaded.relationships
        rel = loaded.relationships["Vehicle::Car->Vehicle::Engine"]
        assert rel.relationship_type == "composition"
        assert rel.label == "[1]"
        assert rel.label_pos == "target"
        assert rel.stroke_color == "#00FF00"
        assert rel.line_width == 2.5
        assert rel.handle_positions == [[170.0, 90.0], [100.0, 200.0]]
    finally:
        os.unlink(filename)


def test_json_format():
    """Test that the JSON output has the expected structure"""
    state = DiagramState()
    state.elements["Test"] = ElementStyle(fill_color="#ABCDEF")
    state.relationships["A->B"] = RelationshipStyle(label="[0..*]")
    
    json_str = state.to_json()
    data = json.loads(json_str)
    
    assert "version" in data
    assert data["version"] == "1.0"
    assert "elements" in data
    assert "relationships" in data
    assert "Test" in data["elements"]
    assert data["elements"]["Test"]["fill_color"] == "#ABCDEF"
    assert "A->B" in data["relationships"]
    assert data["relationships"]["A->B"]["label"] == "[0..*]"


def test_from_json():
    """Test loading state from a JSON string"""
    json_str = json.dumps({
        "version": "1.0",
        "elements": {
            "Test::Element": {
                "matrix": [1.0, 0.0, 0.0, 1.0, 50.0, 60.0],
                "width": 100.0,
                "height": 50.0,
                "fill_color": "#112233",
                "stroke_color": "#445566",
                "line_width": 1.5,
                "corner_radius": 5.0,
                "font_size": 12.0,
                "font_family": "",
                "stereotype_color": "#808080",
            }
        },
        "relationships": {}
    })
    
    state = DiagramState()
    state.from_json(json_str)
    
    assert "Test::Element" in state.elements
    elem = state.elements["Test::Element"]
    assert elem.fill_color == "#112233"
    assert elem.width == 100.0
    assert elem.matrix[4] == 50.0


def test_survives_model_rebuild():
    """Test that qualified names survive a model rebuild from text"""
    sysml_text = """
    package Vehicle {
        part def Engine {
            attribute power : Real;
        }
    }
    """
    
    # First extraction
    extractor1 = ModelExtractor()
    elements1, rels1 = extractor1.extract_from_text(sysml_text)
    
    # Save qualified names
    qnames1 = {}
    for elem_id in elements1:
        qnames1[elem_id] = extractor1.get_qualified_name(elem_id)
    
    # Second extraction (simulating rebuild)
    extractor2 = ModelExtractor()
    elements2, rels2 = extractor2.extract_from_text(sysml_text)
    
    # Verify qualified names match
    qnames2 = {}
    for elem_id in elements2:
        qnames2[elem_id] = extractor2.get_qualified_name(elem_id)
    
    # The set of qualified names should be the same
    assert set(qnames1.values()) == set(qnames2.values())
    assert "Vehicle::Engine" in qnames2.values()
    assert "Vehicle::Engine::power" in qnames2.values()
