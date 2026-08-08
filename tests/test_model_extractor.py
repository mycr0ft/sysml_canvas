"""Tests for the SysML v2 Diagrammer"""

import pytest
from sysml_diagrammer import ModelExtractor, DiagramElement, DiagramRelationship


def test_model_extractor_basic():
    """Test basic model extraction"""
    sysml_text = """
    package Vehicle {
        part def Engine {
            attribute power : Real;
        }
    }
    """
    
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    assert len(elements) > 0
    assert len(relationships) > 0
    
    # Check that we found the package
    packages = [e for e in elements.values() if e.element_type == 'package']
    assert len(packages) == 1
    assert packages[0].name == 'Vehicle'


def test_model_extractor_parts():
    """Test extraction of part definitions"""
    sysml_text = """
    package Test {
        part def Engine {
            attribute power : Real;
        }
        
        part def Car {
            part engine : Engine;
        }
    }
    """
    
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    # Check parts
    parts = [e for e in elements.values() if e.element_type == 'part']
    assert len(parts) >= 2
    
    # Check attributes
    attributes = [e for e in elements.values() if e.element_type == 'attribute']
    assert len(attributes) >= 1


def test_model_extractor_relationships():
    """Test relationship extraction"""
    sysml_text = """
    package Test {
        part def Engine {
            attribute power : Real;
        }
    }
    """
    
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    # Should have relationships between package and parts, and parts and attributes
    assert len(relationships) > 0
    
    # Check relationship types
    rel_types = [r.relationship_type for r in relationships]
    assert 'composition' in rel_types or 'aggregation' in rel_types


def test_diagram_element_properties():
    """Test DiagramElement dataclass"""
    elem = DiagramElement(
        id="test_1",
        name="TestElement",
        element_type="part",
        stereotype="def"
    )
    
    assert elem.id == "test_1"
    assert elem.name == "TestElement"
    assert elem.element_type == "part"
    assert elem.stereotype == "def"
    assert elem.properties == {}
    assert elem.children == []


def test_diagram_relationship():
    """Test DiagramRelationship dataclass"""
    rel = DiagramRelationship(
        id="rel_1",
        source_id="elem_1",
        target_id="elem_2",
        relationship_type="composition",
        label="contains"
    )
    
    assert rel.id == "rel_1"
    assert rel.source_id == "elem_1"
    assert rel.target_id == "elem_2"
    assert rel.relationship_type == "composition"
    assert rel.label == "contains"


def test_model_extractor_find_by_name():
    """Test finding elements by name"""
    sysml_text = """
    package Vehicle {
        part def Engine {
            attribute power : Real;
        }
    }
    """
    
    extractor = ModelExtractor()
    elements, relationships = extractor.extract_from_text(sysml_text)
    
    engine = extractor.get_element_by_name('Engine')
    assert engine is not None
    assert engine.name == 'Engine'
    assert engine.element_type == 'part'


def test_empty_model():
    """Test handling of empty model"""
    sysml_text = ""
    
    extractor = ModelExtractor()
    
    # Empty input should raise an error from sysmlpy
    with pytest.raises(ValueError, match="Base Model must be encapsulated by a package"):
        elements, relationships = extractor.extract_from_text(sysml_text)
