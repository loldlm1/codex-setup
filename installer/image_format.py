"""Structural checks for staged image bytes. Visual acceptance is separate."""
import re
import zlib
import xml.etree.ElementTree as ET


def check_styles(value):
    # Allow local paint servers. Reject external resources, CSS escapes and imports.
    text = re.sub(r"url\(\s*['\"]?#[\w.:-]+['\"]?\s*\)", "", value, flags=re.I)
    if re.search(r"url\s*\(|[:][/]|data:|@|\\|/\*|(?:image|image-set|src)\s*\(", text, re.I):
        raise ValueError


def check_svg(data):
    # Accept a conservative static subset, preserving the original XML verbatim.
    doc = data.decode("utf-8-sig")
    if "<!DOCTYPE" in doc or "<?" in re.sub(r"^<\?xml\s+[^?]*\?>", "", doc) or "\0" in doc:
        raise ValueError
    try:
        root = ET.fromstring(doc)
    except ET.ParseError:
        raise ValueError from None
    ns = "{http://www.w3.org/2000/svg}"
    shapes = {"path", "rect", "circle", "ellipse", "polygon", "polyline", "line", "text"}
    elements = shapes | {"svg", "g", "style", "title", "desc", "defs", "linearGradient", "radialGradient",
                         "stop", "clipPath", "mask", "pattern", "symbol", "use", "tspan", "textPath",
                         "marker", "filter", "feGaussianBlur", "feOffset", "feBlend", "feColorMatrix",
                         "feMerge", "feMergeNode", "feDropShadow", "feComposite", "feFlood"}
    if root.tag != ns + "svg" or not any(node.tag in {ns + tag for tag in shapes} for node in root.iter()):
        raise ValueError
    for node in root.iter():
        if not node.tag.startswith(ns) or node.tag[len(ns):] not in elements:
            raise ValueError
        if node.tag == ns + "style":
            if len(node):
                raise ValueError
            check_styles(node.text or "")
        for attr, value in node.attrib.items():
            name = attr.split("}")[-1].lower()
            if name.startswith("on") or name in ("base", "src"):
                raise ValueError
            if name == "href" and not re.fullmatch(r"#[\w.:-]+", value):
                raise ValueError
            check_styles(value)


def png(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"):
        raise ValueError
    pos = 8
    pixels = False
    alpha = data[25:26] in (b"\x04", b"\x06")
    while pos + 12 <= len(data):
        end = pos + 8 + int.from_bytes(data[pos:pos+4])
        tag = data[pos+4:pos+8]
        if end + 4 > len(data) or zlib.crc32(data[pos+4:end]) != int.from_bytes(data[end:end+4]):
            raise ValueError
        pixels |= tag == b"IDAT" and end > pos + 8
        alpha |= tag == b"tRNS"
        if tag == b"IEND" and end + 4 == len(data) and pixels:
            return int.from_bytes(data[16:20]), int.from_bytes(data[20:24]), alpha
        pos = end + 4
    raise ValueError


def jpeg(data):
    if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
        raise ValueError
    pos = 2
    size = None
    while pos + 9 < len(data) and data[pos] == 255:
        tag = data[pos+1]
        length = int.from_bytes(data[pos+2:pos+4])
        if length < 2:
            raise ValueError
        if tag in (192, 193, 194):
            size = int.from_bytes(data[pos+7:pos+9]), int.from_bytes(data[pos+5:pos+7]), False
        pos += length + 2
        if tag == 218 and size and pos < len(data) - 2:
            return size
    raise ValueError


def webp(data):
    if (data[:4] != b"RIFF" or data[8:12] != b"WEBP"
            or int.from_bytes(data[4:8], "little") + 8 != len(data)):
        raise ValueError
    pos = 12
    alpha = False
    while pos + 8 <= len(data):
        tag = data[pos:pos+4]
        size = int.from_bytes(data[pos+4:pos+8], "little")
        value = data[pos+8:pos+8+size]
        if len(value) != size:
            raise ValueError
        alpha |= tag == b"ALPH"
        if tag == b"VP8 " and size > 10 and value[3:6] == b"\x9d\x01\x2a":
            return int.from_bytes(value[6:8], "little") & 16383, int.from_bytes(value[8:10], "little") & 16383, alpha
        if tag == b"VP8L" and size > 5 and value[0] == 47:
            bits = int.from_bytes(value[1:5], "little")
            return (bits & 16383) + 1, (bits >> 14 & 16383) + 1, bool(bits & 1 << 28)
        pos += 8 + size + size % 2
    raise ValueError


def check_raster(fmt, data):
    try:
        w, h, alpha = {"png": png, "jpeg": jpeg, "webp": webp}[fmt](data)
        if w and h:
            return f"{w}x{h}", alpha
    except ValueError:
        pass
    raise ValueError("Check raster content against the intended format.")


def check_gif(data, settings):
    """Walk extension and image sub-blocks, excluding marker bytes inside compressed data."""
    def table_size(flags):
        return 6 << (flags & 7) if flags & 128 else 0

    if not data.startswith(b"GIF89a") or len(data) < 14:
        raise ValueError
    w, h = int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")
    pos = 13 + table_size(data[10])
    delay = None
    count = 0
    while pos < len(data):
        tag = data[pos]
        if tag == 59 and pos == len(data) - 1 and w and h and count == settings.get("frame_count", 9):
            return f"{w}x{h}"
        if tag == 33 and pos + 7 < len(data):
            if data[pos+1:pos+3] == b"\xf9\x04":
                delay = int.from_bytes(data[pos+4:pos+6], "little") * 10
            pos += 2
        elif tag == 44 and pos + 11 < len(data):
            if delay is None or abs(settings.get("frame_duration_ms", 200) - delay) > 5:
                raise ValueError
            count += 1
            delay = None
            pos += 11 + table_size(data[pos+9])
            if pos >= len(data) or not data[pos]:
                raise ValueError
        else:
            raise ValueError
        while pos < len(data) and data[pos]:
            pos += data[pos] + 1
        pos += 1
    raise ValueError
