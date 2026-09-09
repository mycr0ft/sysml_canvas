"""
Model Extractor - Converts sysmlpy models to diagram-friendly format
"""

from dataclasses import dataclass, field
from typing import Any, Optional
from sysmlpy import parse


@dataclass
class DiagramElement:
    """Represents a visual element in the diagram"""
    id: str
    name: str
    element_type: str  # part, attribute, package, etc.
    stereotype: str = ""  # def, usage, etc.
    parent_id: Optional[str] = None
    properties: dict = field(default_factory=dict)
    children: list[str] = field(default_factory=list)
    sysml_element: Any = None  # Reference to original sysmlpy element
    
    def __post_init__(self):
        if self.sysml_element:
            self._extract_properties()
    
    def _extract_properties(self):
        """Extract properties from the sysml element"""
        elem = self.sysml_element
        if hasattr(elem, '__dict__'):
            for key, value in elem.__dict__.items():
                if not key.startswith('_') and key not in ['children', 'name', 'parent', 'grammar']:
                    if isinstance(value, (str, int, float, bool, type(None))):
                        self.properties[key] = value


@dataclass
class DiagramRelationship:
    """Represents a connection between diagram elements"""
    id: str
    source_id: str
    target_id: str
    relationship_type: str  # composition, aggregation, association, etc.
    label: str = ""
    properties: dict = field(default_factory=dict)


class ModelExtractor:
    """Extracts diagram elements and relationships from sysmlpy models"""
    
    def __init__(self):
        self.elements: dict[str, DiagramElement] = {}
        self.relationships: list[DiagramRelationship] = []
        self._id_counter = 0
    
    def _generate_id(self) -> str:
        """Generate a unique ID for diagram elements"""
        self._id_counter += 1
        return f"elem_{self._id_counter}"
    
    def _get_multiplicity(self, elem) -> str:
        """Extract multiplicity string from a SysML element's grammar.
        
        Returns the multiplicity as a string like '1', '4', '1..2', or '*'.
        Defaults to '1' when no multiplicity is specified.
        """
        if not hasattr(elem, 'grammar') or not hasattr(elem.grammar, 'usage'):
            return '1'
        
        try:
            usage = elem.grammar.usage
            decl = usage.declaration
            feature_decl = decl.declaration
            spec = feature_decl.specialization
            mult = spec.multiplicity
            
            if mult is None:
                return '1'
            
            bounds = []
            for child in mult.children:
                for range_obj in child.children:
                    for member in range_obj.children:
                        for rel in member.children:
                            literal = rel.element
                            if hasattr(literal, 'element'):
                                bounds.append(str(literal.element))
            
            if len(bounds) == 1:
                return bounds[0]
            elif len(bounds) == 2:
                return f'{bounds[0]}..{bounds[1]}'
            else:
                return '1'
        except (AttributeError, TypeError):
            return '1'
    
    def extract_from_text(self, sysml_text: str) -> tuple[dict[str, DiagramElement], list[DiagramRelationship]]:
        """Parse SysML v2 text and extract diagram elements"""
        model, errors = parse(sysml_text)
        if errors:
            print(f"Parse errors: {errors}")
        
        self.elements.clear()
        self.relationships.clear()
        self._id_counter = 0
        
        self._extract_element(model)
        self._extract_relationships(model)
        
        return self.elements, self.relationships
    
    def _extract_element(self, elem, parent_id: Optional[str] = None) -> Optional[str]:
        """Recursively extract elements from the model"""
        elem_type = type(elem).__name__.lower()
        name = getattr(elem, 'name', 'unnamed')
        
        # Skip non-visual elements
        if elem_type in ['model', 'name']:
            if hasattr(elem, 'children'):
                for child in elem.children:
                    self._extract_element(child, parent_id)
            return None
        
        # Create diagram element
        elem_id = self._generate_id()
        
        # Determine stereotype
        stereotype = ""
        if hasattr(elem, 'grammar'):
            grammar_name = type(elem.grammar).__name__
            if 'Definition' in grammar_name:
                stereotype = f"{elem_type} def"
            elif 'Usage' in grammar_name:
                stereotype = elem_type
        
        diagram_elem = DiagramElement(
            id=elem_id,
            name=name,
            element_type=elem_type,
            stereotype=stereotype,
            parent_id=parent_id,
            sysml_element=elem
        )
        
        self.elements[elem_id] = diagram_elem
        
        # Add to parent's children list
        if parent_id and parent_id in self.elements:
            self.elements[parent_id].children.append(elem_id)
        
        # Recursively process children
        if hasattr(elem, 'children'):
            for child in elem.children:
                self._extract_element(child, elem_id)
        
        return elem_id
    
    def _extract_relationships(self, elem):
        """Extract relationships between elements"""
        if not hasattr(elem, 'children'):
            return
        
        elem_id = self._get_element_id(elem)
        
        if not elem_id:
            # If this element doesn't have a diagram ID, skip it
            for child in elem.children:
                self._extract_relationships(child)
            return
        
        for child in elem.children:
            child_type = type(child).__name__.lower()
            child_id = self._get_element_id(child)
            
            if not child_id:
                # Child doesn't have a diagram ID, skip this relationship
                continue
            
            # Determine relationship type based on element type
            rel_type = "composition"
            if child_type == 'attribute':
                rel_type = "aggregation"
            elif child_type == 'part':
                if hasattr(child, 'grammar'):
                    grammar_name = type(child.grammar).__name__
                    if 'Usage' in grammar_name:
                        rel_type = "composition"
            
            # Extract multiplicity for the relationship label
            multiplicity = self._get_multiplicity(child)
            
            # Create relationship with multiplicity label
            rel = DiagramRelationship(
                id=f"rel_{len(self.relationships) + 1}",
                source_id=elem_id,
                target_id=child_id,
                relationship_type=rel_type,
                label=f"[{multiplicity}]"
            )
            self.relationships.append(rel)
            
            # Recursively process children
            self._extract_relationships(child)
    
    def _get_element_id(self, sysml_elem) -> Optional[str]:
        """Get the diagram element ID for a sysml element"""
        for elem_id, diagram_elem in self.elements.items():
            if diagram_elem.sysml_element is sysml_elem:
                return elem_id
        return None
    
    def get_element_by_name(self, name: str) -> Optional[DiagramElement]:
        """Find a diagram element by name"""
        for elem in self.elements.values():
            if elem.name == name:
                return elem
        return None
    
    def get_children(self, elem_id: str) -> list[DiagramElement]:
        """Get child elements of a given element"""
        if elem_id not in self.elements:
            return []
        return [self.elements[child_id] for child_id in self.elements[elem_id].children]
    
    def get_parent(self, elem_id: str) -> Optional[DiagramElement]:
        """Get parent element of a given element"""
        if elem_id not in self.elements:
            return None
        parent_id = self.elements[elem_id].parent_id
        if parent_id:
            return self.elements.get(parent_id)
        return None
    
    def get_qualified_name(self, elem_id: str) -> str:
        """Get the qualified name path for an element (e.g. 'Vehicle::Car::engine').
        
        This is used as a stable key for serialization so that diagram state
        can survive model rebuilds.
        """
        if elem_id not in self.elements:
            return ""
        parts = []
        current_id = elem_id
        while current_id:
            elem = self.elements.get(current_id)
            if not elem:
                break
            parts.append(elem.name)
            current_id = elem.parent_id
        parts.reverse()
        return "::".join(parts)
    
    def find_by_qualified_name(self, qualified_name: str) -> Optional[str]:
        """Find an element ID by its qualified name path."""
        for elem_id in self.elements:
            if self.get_qualified_name(elem_id) == qualified_name:
                return elem_id
        return None
    
    def get_relationship_key(self, rel: DiagramRelationship) -> str:
        """Get a stable key for a relationship based on source and target qualified names."""
        source_qname = self.get_qualified_name(rel.source_id)
        target_qname = self.get_qualified_name(rel.target_id)
        return f"{source_qname}->{target_qname}"
    
    def get_child_attributes(self, elem_id: str) -> list[tuple[str, str]]:
        """Return (name, type_str) display pairs for the direct attribute children of an element."""
        result = []
        if elem_id not in self.elements:
            return result
        for child_id in self.elements[elem_id].children:
            child = self.elements.get(child_id)
            if not child or child.element_type != 'attribute':
                continue
            type_str = self._get_attribute_type(child.sysml_element)
            result.append((child.name, type_str))
        return result
    
    def _get_attribute_type(self, sysml_elem) -> str:
        """Best-effort extraction of an attribute's type string (e.g. 'Real')."""
        try:
            usage = sysml_elem.grammar.usage
            decl = usage.declaration
            feature_decl = decl.declaration
            spec = feature_decl.specialization
            for s in (spec.specializations or []):
                if not hasattr(s, 'relationship'):
                    continue
                rel = s.relationship
                typing = getattr(rel, 'typing', None)
                if typing is None:
                    continue
                for ft in (typing.relationships or []):
                    owned = getattr(ft, 'relationship', None)
                    if owned is None:
                        continue
                    feature_type = getattr(owned, 'type', None)
                    if feature_type is None:
                        continue
                    qname = getattr(feature_type, 'type', None)
                    if qname is None:
                        continue
                    names = getattr(qname, 'names', None)
                    if names:
                        return "::".join(names)
        except (AttributeError, TypeError):
            pass
        return ""
