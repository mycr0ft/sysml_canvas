"""
Diagram Renderer - Visualizes SysML v2 diagrams using matplotlib
This is a prototype renderer. For production use, integrate with gaphas.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import networkx as nx
from typing import Optional
from .model_extractor import DiagramElement, DiagramRelationship


class DiagramRenderer:
    """Renders SysML v2 diagrams using matplotlib"""
    
    # Color scheme for different element types
    COLORS = {
        'package': '#E8F4F8',
        'part': '#FFF4E6',
        'attribute': '#F0F0F0',
        'port': '#E8F8E8',
        'connection': '#F8E8E8',
        'default': '#FFFFFF'
    }
    
    # Stereotype symbols
    STEREOTYPES = {
        'def': '<<def>>',
        'usage': '<<usage>>',
    }
    
    def __init__(self, figsize=(12, 8)):
        self.figsize = figsize
        self.fig = None
        self.ax = None
        self.pos = {}  # Element positions
        
    def render(self, elements: dict[str, DiagramElement], 
               relationships: list[DiagramRelationship],
               title: str = "SysML v2 Diagram",
               save_path: Optional[str] = None,
               show: bool = True):
        """Render the diagram"""
        self.fig, self.ax = plt.subplots(figsize=self.figsize)
        self.ax.set_title(title, fontsize=16, fontweight='bold')
        self.ax.axis('off')
        
        # Calculate layout
        self._calculate_layout(elements, relationships)
        
        # Draw elements
        for elem_id, elem in elements.items():
            if elem_id in self.pos:
                self._draw_element(elem, self.pos[elem_id])
        
        # Draw relationships
        for rel in relationships:
            if rel.source_id in self.pos and rel.target_id in self.pos:
                self._draw_relationship(rel, elements)
        
        # Add legend
        self._draw_legend()
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"Diagram saved to: {save_path}")
        
        if show:
            plt.show()
        else:
            plt.close(self.fig)
    
    def export_svg(self, elements: dict[str, DiagramElement], 
                   relationships: list[DiagramRelationship],
                   title: str = "SysML v2 Diagram",
                   svg_path: str = "diagram.svg"):
        """Export diagram as SVG"""
        self.fig, self.ax = plt.subplots(figsize=self.figsize)
        self.ax.set_title(title, fontsize=16, fontweight='bold')
        self.ax.axis('off')
        
        # Calculate layout
        self._calculate_layout(elements, relationships)
        
        # Draw elements
        for elem_id, elem in elements.items():
            if elem_id in self.pos:
                self._draw_element(elem, self.pos[elem_id])
        
        # Draw relationships
        for rel in relationships:
            if rel.source_id in self.pos and rel.target_id in self.pos:
                self._draw_relationship(rel, elements)
        
        # Add legend
        self._draw_legend()
        
        plt.tight_layout()
        plt.savefig(svg_path, format='svg', bbox_inches='tight')
        plt.close(self.fig)
        print(f"SVG diagram saved to: {svg_path}")
    
    def _calculate_layout(self, elements: dict[str, DiagramElement], 
                         relationships: list[DiagramRelationship]):
        """Calculate element positions using hierarchical layout"""
        # Build networkx graph
        G = nx.DiGraph()
        
        for elem_id in elements:
            G.add_node(elem_id)
        
        for rel in relationships:
            G.add_edge(rel.source_id, rel.target_id)
        
        # Use hierarchical layout
        try:
            # Try to use graphviz layout if available
            self.pos = nx.nx_agraph.graphviz_layout(G, prog='dot')
        except:
            # Fall back to spring layout
            self.pos = nx.spring_layout(G, k=2, iterations=50)
        
        # Scale positions to fit the figure
        if self.pos:
            x_coords = [p[0] for p in self.pos.values()]
            y_coords = [p[1] for p in self.pos.values()]
            
            x_min, x_max = min(x_coords), max(x_coords)
            y_min, y_max = min(y_coords), max(y_coords)
            
            # Normalize to 0-10 range
            for elem_id in self.pos:
                x, y = self.pos[elem_id]
                self.pos[elem_id] = (
                    (x - x_min) / (x_max - x_min + 0.001) * 10,
                    (y - y_min) / (y_max - y_min + 0.001) * 10
                )
    
    def _draw_element(self, elem: DiagramElement, pos: tuple[float, float]):
        """Draw a single element"""
        x, y = pos
        
        # Determine size based on element type
        if elem.element_type == 'package':
            width, height = 3.0, 2.0
        elif elem.element_type == 'part':
            width, height = 2.0, 1.2
        else:
            width, height = 1.5, 0.8
        
        # Get color
        color = self.COLORS.get(elem.element_type, self.COLORS['default'])
        
        # Draw box
        bbox = FancyBboxPatch(
            (x - width/2, y - height/2),
            width, height,
            boxstyle="round,pad=0.1",
            facecolor=color,
            edgecolor='black',
            linewidth=2
        )
        self.ax.add_patch(bbox)
        
        # Draw stereotype
        if elem.stereotype:
            stereotype_text = self.STEREOTYPES.get(elem.stereotype, f"<<{elem.stereotype}>>")
            self.ax.text(
                x, y + height/4,
                stereotype_text,
                ha='center', va='center',
                fontsize=8, fontstyle='italic',
                color='gray'
            )
        
        # Draw name
        self.ax.text(
            x, y - height/6,
            elem.name,
            ha='center', va='center',
            fontsize=10, fontweight='bold'
        )
        
        # Draw properties if any
        if elem.properties:
            prop_text = "\n".join([f"{k}: {v}" for k, v in list(elem.properties.items())[:3]])
            self.ax.text(
                x, y - height/2 - 0.3,
                prop_text,
                ha='center', va='top',
                fontsize=7, color='gray'
            )
    
    def _draw_relationship(self, rel: DiagramRelationship, elements: dict[str, DiagramElement]):
        """Draw a relationship between elements"""
        source_pos = self.pos[rel.source_id]
        target_pos = self.pos[rel.target_id]
        
        # Determine arrow style based on relationship type
        if rel.relationship_type == 'composition':
            arrow_style = "Simple,tail_width=0.5,head_width=4,head_length=6"
            color = 'black'
        elif rel.relationship_type == 'aggregation':
            arrow_style = "Simple,tail_width=0.5,head_width=4,head_length=6"
            color = 'gray'
        else:
            arrow_style = "Simple,tail_width=0.5,head_width=2,head_length=4"
            color = 'blue'
        
        # Draw arrow
        arrow = FancyArrowPatch(
            source_pos, target_pos,
            arrowstyle=arrow_style,
            color=color,
            linewidth=1.5,
            connectionstyle="arc3,rad=0.1"
        )
        self.ax.add_patch(arrow)
        
        # Draw label if any
        if rel.label:
            mid_x = (source_pos[0] + target_pos[0]) / 2
            mid_y = (source_pos[1] + target_pos[1]) / 2
            self.ax.text(
                mid_x, mid_y,
                rel.label,
                ha='center', va='center',
                fontsize=8,
                bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='gray')
            )
    
    def _draw_legend(self):
        """Draw a legend showing element types"""
        legend_elements = []
        
        for elem_type, color in self.COLORS.items():
            if elem_type != 'default':
                patch = mpatches.Patch(color=color, label=elem_type.capitalize())
                legend_elements.append(patch)
        
        self.ax.legend(
            handles=legend_elements,
            loc='upper right',
            title='Element Types',
            frameon=True
        )
