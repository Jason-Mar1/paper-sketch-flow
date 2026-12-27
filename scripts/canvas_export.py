"""Export a pixel-coordinate diagram as SVG, PNG and PDF (Python 3.7+)."""

import base64
import io
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib as mpl
from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import PathPatch, Polygon
from matplotlib.text import Text
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D
from matplotlib import image as mpl_image


_SVG = "http://www.w3.org/2000/svg"
_XLINK = "http://www.w3.org/1999/xlink"
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:-]*$")


class _PlainText(Text):
    """Keep dollar signs literal even on Matplotlib versions without parse_math."""

    def _preprocess_math(self, s):
        return s, False


def _positive(value, name):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError("{} must be a positive finite number".format(name))
    if not math.isfinite(value) or value <= 0:
        raise ValueError("{} must be a positive finite number".format(name))
    return value


def _font_for(family, bold, value, warnings, cache):
    family = family or "DejaVu Sans"
    chars = frozenset(ord(c) for c in value if not c.isspace())
    key = (family, bool(bold), chars)
    if key in cache:
        return cache[key]
    candidates = [family, "Microsoft YaHei", "SimHei", "SimSun", "Noto Sans CJK SC",
                  "Source Han Sans SC", "WenQuanYi Micro Hei", "PingFang SC", "Heiti SC",
                  "Arial Unicode MS", "DejaVu Sans", "STIXGeneral"]
    seen = set()
    for candidate in candidates:
        if candidate.lower() in seen:
            continue
        seen.add(candidate.lower())
        prop = font_manager.FontProperties(
            family=[candidate], weight="bold" if bold else "normal")
        try:
            filename = font_manager.findfont(prop, fallback_to_default=False)
            face = font_manager.get_font(filename)
            cmap = face.get_charmap()
            if not chars.issubset(cmap):
                continue
            actual = font_manager.FontProperties(fname=filename).get_name()
        except (ValueError, RuntimeError, OSError):
            continue
        if actual.casefold() != family.casefold():
            warning = "Font {!r} unavailable or missing glyphs; using {!r}.".format(
                family, actual)
            if warning not in warnings:
                warnings.append(warning)
        result = (filename, actual)
        cache[key] = result
        return result
    missing = " ".join("U+{:04X}".format(c) for c in sorted(chars))
    raise ValueError("No installed font can render {!r} (characters: {}).".format(
        family, missing))


def _office_font_attributes(root):
    """Expand Matplotlib font shorthands ignored by Office's SVG importer."""
    spec = re.compile(
        r"(?:(italic|oblique|normal)\s+)?(?:(bold|[1-9]00|normal)\s+)?"
        r"(\d+(?:\.\d+)?)(px|pt)\s+(.+)$", re.I)
    for node in root.iter("{%s}text" % _SVG):
        unused = []
        for rule in node.get("style", "").split(";"):
            key, _, value = rule.strip().partition(":")
            key, value = key.strip(), value.strip()
            if not key:
                continue
            match = spec.fullmatch(value) if key == "font" else None
            if match:
                style, weight, size, unit, family = match.groups()
                if style:
                    node.set("font-style", style)
                if weight:
                    node.set("font-weight", weight)
                if "," not in family:
                    family = family.strip("'\"")
                node.set("font-family", family)
                node.set("font-size", size if unit == "px" else size + unit)
            elif key in ("fill", "text-anchor", "font-weight", "font-style",
                         "font-family", "font-size"):
                node.set(key, value)
            else:
                unused.append(rule.strip())
        if unused:
            node.set("style", "; ".join(unused))
        else:
            node.attrib.pop("style", None)


def _svg_groups(raw, groups):
    """Wrap the actual SVG artist nodes in one <g> per input group."""
    for prefix, uri in (("", _SVG), ("xlink", _XLINK),
                        ("dc", "http://purl.org/dc/elements/1.1/"),
                        ("cc", "http://creativecommons.org/ns#"),
                        ("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#")):
        ET.register_namespace(prefix, uri)
    root = ET.fromstring(raw)
    _office_font_attributes(root)
    # Matplotlib also creates ids (for example, axes_1). Keep user group ids
    # exact by renaming conflicting internal ids and their SVG references.
    group_names = {group for group, _ in groups}
    existing = {node.get("id") for node in root.iter() if node.get("id")}
    renamed = {}
    number = 0
    for original in sorted(group_names & existing):
        while True:
            number += 1
            replacement = "psflow-internal-{:06d}".format(number)
            if replacement not in existing and replacement not in group_names:
                break
        renamed[original] = replacement
        existing.add(replacement)
    if renamed:
        for node in root.iter():
            if node.get("id") in renamed:
                node.set("id", renamed[node.get("id")])
            for attr, value in list(node.attrib.items()):
                if attr in ("href", "{%s}href" % _XLINK) and value.startswith("#"):
                    node.set(attr, "#" + renamed.get(value[1:], value[1:]))
                elif "url(#" in value:
                    node.set(attr, re.sub(r"url\(#([^)]+)\)",
                                          lambda m: "url(#{})".format(
                                              renamed.get(m.group(1), m.group(1))), value))
        groups = [(group, [renamed.get(gid, gid) for gid in gids])
                  for group, gids in groups]
    parent = {child: node for node in root.iter() for child in node}
    by_id = {node.get("id"): node for node in root.iter() if node.get("id")}
    for group, gids in groups:
        if group in by_id:
            raise ValueError("SVG group id collides with an existing id: {}".format(group))
        nodes = [by_id[gid] for gid in gids if gid in by_id]
        if not nodes:
            continue
        container = parent[nodes[0]]
        if any(parent.get(node) is not container for node in nodes):
            raise ValueError("SVG artists for group {!r} have different parents".format(group))
        order = list(container)
        nodes.sort(key=order.index)
        index = order.index(nodes[0])
        wrapper = ET.Element("{%s}g" % _SVG, {"id": group})
        for node in nodes:
            container.remove(node)
            wrapper.append(node)
        container.insert(index, wrapper)
        by_id[group] = wrapper
    return ET.tostring(root, encoding="utf-8"), root


def _arrow_points(points, lw):
    """Return a trimmed polyline and an arrow triangle ending at the last point."""
    tip = points[-1]
    j = len(points) - 2
    while j >= 0 and points[j] == tip:
        j -= 1
    if j < 0:
        raise ValueError("An arrow needs at least two distinct points")
    vx, vy = tip[0] - points[j][0], tip[1] - points[j][1]
    segment = math.hypot(vx, vy)
    ux, uy = vx / segment, vy / segment
    length = min(max(10.0, 3.5 * lw), 14.0, segment)
    half = 0.40 * length
    bx, by = tip[0] - ux * length, tip[1] - uy * length
    triangle = [tip, (bx - uy * half, by + ux * half),
                (bx + uy * half, by - ux * half)]
    trim = 0.85 * length
    line = list(points[:j + 1]) + [(tip[0] - ux * trim, tip[1] - uy * trim)]
    return line, triangle


def export_figure(stem, width, height, items, title, scale=2):
    """Write <stem>.svg, <stem>.png and <stem>.pdf; return a list of warnings.

    Coordinates and font sizes are in canvas pixels, with origin at top left.
    Text and math items receive bbox=[left, top, right, bottom] in those units.
    """
    width, height = _positive(width, "width"), _positive(height, "height")
    if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
        raise ValueError("scale must be a positive integer")
    stem = Path(stem)
    warnings, fonts, groups, text_boxes = [], {}, [], []
    group_ids = set()
    marker_count = 0
    rc = {"svg.fonttype": "none", "svg.image_inline": True,
          "pdf.fonttype": 42, "ps.fonttype": 42, "mathtext.fontset": "stix",
          "text.usetex": False, "svg.hashsalt": "paper-sketch-flow"}
    with mpl.rc_context(rc):
        # 72 dpi makes a point exactly one canvas pixel for vector geometry.
        fig = Figure(figsize=(width / 72.0, height / 72.0), dpi=72,
                     facecolor="white")
        canvas = FigureCanvasAgg(fig)
        ax = fig.add_axes([0, 0, 1, 1], frameon=False)
        ax.set_xlim(0, width)
        ax.set_ylim(height, 0)
        ax.set_aspect("auto")
        ax.set_axis_off()

        def add_marker(artist, gids, z):
            nonlocal marker_count
            marker_count += 1
            gid = "psflow-object-{:06d}".format(marker_count)
            artist.set_gid(gid)
            artist.set_zorder(z)
            artist.set_clip_on(False)
            gids.append(gid)

        for index, item in enumerate(items):
            group = item.get("group")
            if not isinstance(group, str) or not _ID.match(group):
                raise ValueError("Item {} has an invalid group id: {!r}".format(index, group))
            if not groups or groups[-1][0] != group:
                if group in group_ids:
                    raise ValueError("Group {!r} must be contiguous".format(group))
                group_ids.add(group)
                groups.append((group, []))
            gids = groups[-1][1]
            kind = item.get("kind")
            z = index + 1
            if kind == "line":
                points = [tuple(map(float, p)) for p in item["points"]]
                if len(points) < 2:
                    raise ValueError("Line {} needs at least two points".format(index))
                lw = float(item.get("lw", 1))
                line_points, triangle = (points, None)
                if item.get("arrow", False):
                    line_points, triangle = _arrow_points(points, lw)
                xs, ys = zip(*line_points)
                line, = ax.plot(xs, ys, color=item.get("stroke", "#000000"),
                                linewidth=lw, linestyle="--" if item.get("dash") else "-",
                                solid_capstyle="butt", dash_capstyle="butt")
                add_marker(line, gids, z)
                if triangle:
                    patch = Polygon(triangle, closed=True,
                                    facecolor=item.get("stroke", "#000000"),
                                    edgecolor="none", linewidth=0)
                    ax.add_patch(patch)
                    add_marker(patch, gids, z)
            elif kind in ("polygon", "ellipse"):
                fill = item.get("fill", "none")
                stroke = item.get("stroke", "none")
                lw = float(item.get("lw", 1))
                if kind == "polygon":
                    patch = Polygon(item["points"], closed=True, facecolor=fill,
                                    edgecolor=stroke, linewidth=lw)
                else:
                    from matplotlib.patches import Ellipse
                    patch = Ellipse((item["cx"], item["cy"]),
                                    2 * float(item["rx"]), 2 * float(item["ry"]),
                                    facecolor=fill, edgecolor=stroke, linewidth=lw)
                ax.add_patch(patch)
                add_marker(patch, gids, z)
            elif kind in ("text", "math"):
                value = str(item["value"])
                x, y = float(item["x"]), float(item["y"])
                size = _positive(item.get("size", 14), "item {} size".format(index))
                align = item.get("align", "center")
                if align not in ("left", "center", "right"):
                    raise ValueError("Invalid alignment on item {}: {!r}".format(index, align))
                color = item.get("color", "#000000")
                if kind == "text":
                    filename, actual = _font_for(item.get("font"), item.get("bold", False),
                                                 value, warnings, fonts)
                    prop = font_manager.FontProperties(
                        family=[actual], fname=filename, size=size,
                        weight="bold" if item.get("bold", False) else "normal")
                    artist = _PlainText(x=x, y=y, text=value, color=color,
                                        fontproperties=prop, transform=ax.transData,
                                        horizontalalignment=align, verticalalignment="center",
                                        multialignment=align, usetex=False)
                    ax.add_artist(artist)
                    add_marker(artist, gids, z)
                    item["font"] = actual
                    text_boxes.append((item, artist))
                else:
                    if "$" in value:
                        raise ValueError("Math item {} must omit dollar delimiters".format(index))
                    try:
                        path = TextPath((0, 0), "$" + value + "$", size=size,
                                        prop=font_manager.FontProperties(
                                            family="STIXGeneral",
                                            weight="bold" if item.get("bold") else "normal"))
                        box = path.get_extents()
                        if not all(math.isfinite(v) for v in
                                   (box.x0, box.y0, box.x1, box.y1)):
                            raise ValueError("expression has no visible glyphs")
                    except (ValueError, RuntimeError) as exc:
                        raise ValueError("Invalid math item {} ({!r}): {}".format(
                            index, value, exc))
                    dx = x - (box.x0 if align == "left" else
                              box.x1 if align == "right" else (box.x0 + box.x1) / 2)
                    dy = y + (box.y0 + box.y1) / 2
                    transform = Affine2D().scale(1, -1).translate(dx, dy) + ax.transData
                    patch = PathPatch(path, transform=transform, facecolor=color,
                                      edgecolor="none", linewidth=0)
                    ax.add_patch(patch)
                    add_marker(patch, gids, z)
                    item["bbox"] = [float(box.x0 + dx), float(dy - box.y1),
                                    float(box.x1 + dx), float(dy - box.y0)]
                    item["font"] = "STIXGeneral"
            elif kind == "image":
                data = item["data"]
                prefix = "data:image/png;base64,"
                if not isinstance(data, str) or not data.startswith(prefix):
                    raise ValueError("Image item {} requires a PNG data URL".format(index))
                try:
                    buf = io.BytesIO(base64.b64decode(data[len(prefix):], validate=True))
                    pixels = mpl_image.imread(buf, format="png")
                except (ValueError, OSError) as exc:
                    raise ValueError("Invalid PNG on item {}: {}".format(index, exc))
                x, y = float(item["x"]), float(item["y"])
                w = _positive(item["w"], "image width")
                h = _positive(item["h"], "image height")
                artist = ax.imshow(pixels, extent=(x, x + w, y + h, y),
                                   origin="upper", interpolation="none", aspect="auto")
                add_marker(artist, gids, z)
            else:
                raise ValueError("Unknown kind on item {}: {!r}".format(index, kind))

        canvas.draw()
        renderer = canvas.get_renderer()
        inv = ax.transData.inverted()
        for item, artist in text_boxes:
            bounds = artist.get_window_extent(renderer=renderer)
            left, top = inv.transform((bounds.x0, bounds.y1))
            right, bottom = inv.transform((bounds.x1, bounds.y0))
            item["bbox"] = [float(left), float(top), float(right), float(bottom)]

        svg_buffer, png_buffer, pdf_buffer = io.BytesIO(), io.BytesIO(), io.BytesIO()
        fig.savefig(svg_buffer, format="svg", dpi=72, facecolor="white",
                    metadata={"Title": str(title)})
        svg, root = _svg_groups(svg_buffer.getvalue(), groups)
        # Match the SVG viewport's CSS pixel size to the input canvas.
        root.set("width", "{:g}px".format(width))
        root.set("height", "{:g}px".format(height))
        svg = b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="utf-8")
        fig.savefig(png_buffer, format="png", dpi=72 * scale, facecolor="white",
                    metadata={"Title": str(title)})
        fig.savefig(pdf_buffer, format="pdf", dpi=72, facecolor="white",
                    metadata={"Title": str(title)})

    stem.parent.mkdir(parents=True, exist_ok=True)
    for suffix, data in ((".svg", svg), (".png", png_buffer.getvalue()),
                         (".pdf", pdf_buffer.getvalue())):
        Path(str(stem) + suffix).write_bytes(data)
    return warnings
