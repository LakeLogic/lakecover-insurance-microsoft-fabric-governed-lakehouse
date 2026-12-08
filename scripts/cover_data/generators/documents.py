"""Minimal, deterministic Word (.docx), Excel (.xlsx) and image (.jpg) writers for the synthetic documents.

The .docx and .xlsx writers need nothing beyond the standard library: each is a zip of a few XML parts.
Every zip entry carries a fixed timestamp, so the same content always gives the same bytes.

The .jpg writer draws a damage photo placeholder and its caption with Pillow when it is installed.
Without Pillow it writes nothing and returns False; the generator then lists the images as skipped
in the manifest.
"""
from __future__ import annotations

import zipfile
from xml.sax.saxutils import escape

_FIXED = (2026, 1, 1, 0, 0, 0)


def _zip(path: str, parts) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts:
            info = zipfile.ZipInfo(name, date_time=_FIXED)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, body)


_DOCX_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    "</Types>"
)
_DOCX_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>'
)


def write_docx(path: str, lines: list[str]) -> None:
    """One paragraph per line."""
    paras = "".join(f'<w:p><w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>' for line in lines)
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paras}</w:body></w:document>"
    )
    _zip(path, (("[Content_Types].xml", _DOCX_TYPES), ("_rels/.rels", _DOCX_RELS), ("word/document.xml", doc)))


_XLSX_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
    "</Types>"
)
_XLSX_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="xl/workbook.xml"/></Relationships>'
)
_WB_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
    'Target="worksheets/sheet1.xml"/></Relationships>'
)


def _col(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def write_xlsx(path: str, rows: list[list], sheet: str = "Bordereau") -> None:
    """One sheet; every cell an inline string, so a reader sees exactly the text written. Empty rows stay empty."""
    xml_rows = []
    for r, row in enumerate(rows, 1):
        cells = "".join(f'<c r="{_col(c)}{r}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'
                        for c, v in enumerate(row) if v not in (None, ""))
        xml_rows.append(f'<row r="{r}">{cells}</row>')
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(xml_rows)}</sheetData></worksheet>"
    )
    wb = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    _zip(path, (("[Content_Types].xml", _XLSX_TYPES), ("_rels/.rels", _XLSX_RELS), ("xl/workbook.xml", wb),
                ("xl/_rels/workbook.xml.rels", _WB_RELS), ("xl/worksheets/sheet1.xml", sheet_xml)))


def write_photo_image(path: str, lines: list[str]) -> bool:
    """A plain placeholder 'damage photo' with the caption lines burned in. False when Pillow is not installed."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:  # pragma: no cover - depends on the environment
        return False
    img = Image.new("RGB", (640, 400), (214, 220, 226))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 599, 279], outline=(90, 100, 110), width=3)
    draw.line([40, 40, 599, 279], fill=(150, 160, 170), width=2)
    draw.line([40, 279, 599, 40], fill=(150, 160, 170), width=2)
    y = 296
    for line in lines:
        draw.text((40, y), line, fill=(20, 30, 40))
        y += 22
    draw.text((40, 372), "PLACEHOLDER - SYNTHETIC - NOT A REAL PHOTO", fill=(160, 40, 40))
    img.save(path, format="JPEG", quality=85)
    return True
