"""Write canvas items as an uncompressed, editable diagrams.net document."""

import base64
import html
import zlib
from urllib.parse import quote
from xml.etree import ElementTree as ET


def _num(value):
    """Compact decimal representation for mxGraph geometry and styles."""
    return format(float(value), ".12g")


def _bounds(item):
    kind = item["kind"]
    if kind in ("line", "polygon"):
        xs, ys = zip(*item["points"])
        return min(xs), min(ys), max(xs), max(ys)
    if kind == "ellipse":
        x, y, rx, ry = (item[k] for k in ("cx", "cy", "rx", "ry"))
        return x - rx, y - ry, x + rx, y + ry
    if kind == "image":
        x, y, w, h = (item[k] for k in ("x", "y", "w", "h"))
        return x, y, x + w, y + h
    if kind in ("text", "math"):
        left, top, right, bottom = item["bbox"]
        w, h = _extent(right - left), _extent(bottom - top)
        x, y = item["x"], item["y"]
        align = item["align"]
        left = x - (w / 2 if align == "center" else w if align == "right" else 0)
        return left, y - h / 2, left + w, y + h / 2
    raise ValueError("Unknown item kind: " + str(kind))


def _extent(value):
    return value if value > 0 else 1


def _box_geometry(cell, box, origin):
    left, top, right, bottom = box
    return ET.SubElement(cell, "mxGeometry", {
        "x": _num(left - origin[0]), "y": _num(top - origin[1]),
        "width": _num(_extent(right - left)),
        "height": _num(_extent(bottom - top)), "as": "geometry",
    })


def _paint(item, fill=True):
    style = "strokeColor={};strokeWidth={};".format(
        item["stroke"], _num(item["lw"]))
    if fill:
        style += "fillColor={};".format(item["fill"])
    return style


def _polygon_stencil(points, box):
    """Encode a variable aspect mxGraph stencil in diagrams.net's format."""
    left, top, right, bottom = box
    w, h = _extent(right - left), _extent(bottom - top)
    shape = ET.Element("shape", {
        "name": "Polygon", "w": "100", "h": "100",
        "aspect": "variable", "strokewidth": "inherit",
    })
    foreground = ET.SubElement(shape, "foreground")
    path = ET.SubElement(foreground, "path")
    for i, (x, y) in enumerate(points):
        ET.SubElement(path, "move" if i == 0 else "line", {
            "x": _num((x - left) * 100 / w),
            "y": _num((y - top) * 100 / h),
        })
    ET.SubElement(path, "close")
    ET.SubElement(foreground, "fillstroke")
    xml = ET.tostring(shape, encoding="unicode")
    # Graph.decompress uses raw DEFLATE followed by decodeURIComponent.
    encoded = quote(xml, safe="~()*!.'-_").encode("ascii")
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    compressed = compressor.compress(encoded) + compressor.flush()
    return base64.b64encode(compressed).decode("ascii")


def _image_uri(data):
    # diagrams.net expands the compact form when loading an image style.
    # A literal semicolon would split the style into two properties.
    return "data:image/png," + data.split(",", 1)[1]


def _add_item(root, item, cell_id, parent, origin):
    kind = item["kind"]
    box = _bounds(item)
    attrs = {"id": cell_id, "parent": parent}
    if kind == "line":
        style = ("edgeStyle=none;noEdgeStyle=1;rounded=0;curved=0;"
                 "html=1;startArrow=none;endArrow={};endFill=1;"
                 "dashed={};").format(
            "block" if item["arrow"] else "none", 1 if item["dash"] else 0)
        attrs.update({"edge": "1", "style": style + _paint(item, False)})
        cell = ET.SubElement(root, "mxCell", attrs)
        geometry = ET.SubElement(cell, "mxGeometry", {
            "relative": "1", "as": "geometry",
        })
        points = item["points"]
        for point, role in ((points[0], "sourcePoint"), (points[-1], "targetPoint")):
            ET.SubElement(geometry, "mxPoint", {
                "x": _num(point[0] - origin[0]),
                "y": _num(point[1] - origin[1]), "as": role,
            })
        if len(points) > 2:
            array = ET.SubElement(geometry, "Array", {"as": "points"})
            for x, y in points[1:-1]:
                ET.SubElement(array, "mxPoint", {
                    "x": _num(x - origin[0]), "y": _num(y - origin[1]),
                })
        return

    attrs["vertex"] = "1"
    if kind == "polygon":
        stencil = _polygon_stencil(item["points"], box)
        attrs["style"] = "shape=stencil({});html=1;{}".format(stencil, _paint(item))
    elif kind == "ellipse":
        attrs["style"] = "ellipse;html=1;" + _paint(item)
    elif kind in ("text", "math"):
        value = html.escape(item["value"], quote=False)
        if kind == "math":
            value = r"\(" + value + r"\)"
        else:
            value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
        attrs["value"] = value
        attrs["style"] = (
            "text;html=1;whiteSpace=nowrap;align={};verticalAlign=middle;"
            "spacing=0;strokeColor=none;fillColor=none;fontSize={};"
            "fontFamily={};fontStyle={};fontColor={};"
        ).format(item["align"], _num(item["size"]), item["font"],
                 1 if item["bold"] else 0, item["color"])
    elif kind == "image":
        attrs["style"] = (
            "shape=image;html=1;imageAspect=0;image={};"
        ).format(_image_uri(item["data"]))
    else:
        raise ValueError("Unknown item kind: " + str(kind))
    cell = ET.SubElement(root, "mxCell", attrs)
    _box_geometry(cell, box, origin)


def write_drawio(path, width, height, items, title):
    """Write items in canvas pixels to an uncompressed diagrams.net .drawio file.

    A group is placed at the first occurrence of its ID. Its members retain their
    relative order and use coordinates local to that native group.
    """
    groups = {}
    for item in items:
        group = item.get("group")
        if group is not None:
            box = _bounds(item)
            if group in groups:
                old = groups[group]
                box = (min(old[0], box[0]), min(old[1], box[1]),
                       max(old[2], box[2]), max(old[3], box[3]))
            groups[group] = box

    document = ET.Element("mxfile", {
        "host": "app.diagrams.net", "type": "device", "compressed": "false",
    })
    diagram = ET.SubElement(document, "diagram", {"id": "page-1", "name": str(title)})
    model = ET.SubElement(diagram, "mxGraphModel", {
        "grid": "1", "gridSize": "10", "guides": "1", "tooltips": "1",
        "connect": "1", "arrows": "1", "fold": "1", "page": "1",
        "pageScale": "1", "pageWidth": _num(width), "pageHeight": _num(height),
        "math": "1", "shadow": "0",
    })
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    written = set()
    for index, item in enumerate(items):
        group = item.get("group")
        parent, origin = "1", (0, 0)
        if group is not None:
            parent = "g_" + group.encode("utf-8").hex()
            box = groups[group]
            origin = box[:2]
            if group not in written:
                cell = ET.SubElement(root, "mxCell", {
                    "id": parent, "value": "", "style": "group",
                    "vertex": "1", "connectable": "0", "parent": "1",
                })
                _box_geometry(cell, box, (0, 0))
                written.add(group)
        _add_item(root, item, "c{}".format(index + 1), parent, origin)

    ET.ElementTree(document).write(path, encoding="utf-8", xml_declaration=True)
