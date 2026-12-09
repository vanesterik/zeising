import xml.etree.ElementTree as ET

from zeising.recipe import Logo
from zeising.render import construction_svg, grid_html, logo_svg

SVG_PATH = "{http://www.w3.org/2000/svg}path"

CRESCENT = Logo.model_validate({
    "name": "crescent",
    "base_shape": "circle",
    "rationale": "A waxing moon.",
    "root": {"op": "difference", "children": [
        {"kind": "circle", "size": 55},
        {"kind": "circle", "size": 55, "at": [21, -13]},
    ]},
})


def _cells(n: int = 9):
    return [(CRESCENT, logo_svg(CRESCENT), construction_svg(CRESCENT))] * n


def test_logo_svg_single_path():
    paths = ET.fromstring(logo_svg(CRESCENT)).findall(f".//{SVG_PATH}")
    assert len(paths) == 1
    assert paths[0].get("fill") == "#111"


def test_color_applied():
    path = ET.fromstring(logo_svg(CRESCENT, color="#c0392b")).find(f".//{SVG_PATH}")
    assert path.get("fill") == "#c0392b"


def test_construction_has_guides():
    assert len(ET.fromstring(construction_svg(CRESCENT)).findall(f".//{SVG_PATH}")) == 3


def test_grid_has_nine_cells_and_rows():
    html = grid_html("Roaster", _cells(), ["Circle", "Triangle", "Square"])
    assert html.count('class="cell"') == 9
    assert all(label in html for label in ("Circle", "Triangle", "Square"))


def test_grid_escapes_text():
    html = grid_html("<script>x</script> & co", _cells(), None)
    assert "&lt;script&gt;x&lt;/script&gt; &amp; co" in html
    assert "<script>x" not in html


def test_grid_construction_toggle():
    html = grid_html("Roaster", _cells(), None)
    assert html.count('type="checkbox"') == 1
    assert "<script" not in html  # works where scripts are blocked
    assert 'class="construction"' in html
