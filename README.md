# SysML Canvas

Interactive SysML v2 diagrams with human judgement — place, arrange, and style
elements by hand while the model stays machine-true.

[sysmlpy](https://pypi.org/project/sysmlpy/) parses your SysML v2 text and
keeps it the source of semantic truth; [gaphas](https://gaphas.readthedocs.io/)
gives you a canvas where the visual layer is yours to judge. Layout, color,
geometry, and emphasis are human decisions — the semantics never are.

## Overview

SysML v2 has a textual notation that is the source of semantic truth. This
tool allows users to create visual diagrams from that textual representation
while maintaining semantic consistency — the graphical model carries the same
meaning as the text.

### Features

- **SysML v2 parsing** via sysmlpy with multiplicity and type extraction
- **Interactive diagrams** via gaphas with Cairo rendering (GTK 4)
- **Custom SysML items** — part blocks with attribute compartments, rounded
  corners, configurable colors, fonts, and stereotypes (`<<part def>>`,
  `<<part>>`)
- **Proper connections** — using gaphas's constraint system
  (MatrixProjection + LineConstraint) so edges stay attached to ports when
  nodes are dragged
- **Multiplicity labels** on relationship endpoints (`[1]`, `[4]`, `[1..2]`)
- **Model browser** — GTK 4 ListView (TreeListModel) showing all elements and
  relationships hierarchically
- **Drag-and-drop** from the model browser onto a blank canvas, with automatic
  connection creation when both endpoints are present
- **Line geometry** — straight, orthogonal (Manhattan), and curved (bezier)
  routing with per-connection right-click context menu
- **Configurable styling** — fill/stroke colors, line width, corner radius,
  font size per element via color picker and spin buttons
- **JSON save/load** of diagram layout keyed by qualified element names
  (`Vehicle::Car::engine`) so layout survives model rebuilds
- **File menu** — Load SysML file, Save/Load Layout, Export SVG/PNG, Quit
- **SVG/PNG export** from interactive mode and headless mode

## Installation

### Prerequisites

This project requires GTK 4 and Cairo system libraries.

**Ubuntu/Debian:**
```bash
sudo apt-get install -y libcairo2-dev pkg-config python3-dev \
  libgirepository-2.0-dev gir1.2-gtk-4.0
```

**Fedora:**
```bash
sudo dnf install cairo-devel gobject-introspection-devel gtk4-devel
```

**macOS:**
```bash
brew install cairo gobject-introspection gtk4
```

### Install with Poetry

```bash
git clone https://github.com/mycr0ft/sysml_canvas.git
cd sysml_canvas
poetry install
```

## Usage

### Interactive Mode

```bash
poetry run python interactive_example.py
```

This opens a GTK window with:
- **Left panel** — model browser tree (drag elements into the diagram)
- **Center** — blank diagram canvas (drop elements, drag to reposition)
- **Right panel** — styling controls (colors, line width, corner radius, font)
- **Menu bar** — File > Load SysML…, Save/Load Layout, Export, Quit

Drag elements from the model browser into the diagram. Connections appear
automatically when both endpoints are on the canvas. Right-click elements and
connections for context menus (show/hide attributes, line geometry, label
position).

### Static Diagram Generation

```bash
poetry run python example.py
```

Generates `vehicle_diagram.png` and `vehicle_diagram.svg` from the example
SysML model using matplotlib (no display required).

### Headless Gaphas Test

```bash
poetry run python test_gaphas.py
```

Tests gaphas rendering without a display, outputting `gaphas_test.svg` and
`gaphas_test.png`.

### Tests

```bash
poetry run pytest tests/ -v
```

## Architecture

```
sysml_canvas/
├── __init__.py
├── model_extractor.py      # Parse SysML v2 text, extract elements/relationships
├── renderer.py             # Matplotlib-based static rendering
├── gaphas_integration.py   # Bridge layer for gaphas (documented)
└── diagram_state.py        # JSON serialization of layout/styling

interactive_example.py       # GTK 4 interactive editor
example.py                   # Static matplotlib renderer
test_gaphas.py              # Headless gaphas test
```

### Key Design Decisions

1. **Textual model is source of truth** — the SysML v2 text defines
   semantics; the diagram only stores visual layout (positions, colors, fonts)
2. **Qualified names as keys** — diagram state is keyed by
   `Package::Element::child` paths so it survives model rebuilds
3. **Gaphas constraint system** — connections use MatrixProjection to
   project handle and port positions to canvas coordinates, ensuring edges
   stay attached during drag operations
4. **GObject wrapper for ListView** — `ModelItem(GObject.Object)` wraps
   elements for the GTK 4 `TreeListModel`/`ListView` API

## License

Copyright © 2025

Licensed under the [Apache License 2.0](LICENSE) (full text also at
`LICENSES/Apache-2.0.txt`).

This project uses [gaphas](https://github.com/gaphor/gaphas) (Apache 2.0) and
[sysmlpy](https://pypi.org/project/sysmlpy/).