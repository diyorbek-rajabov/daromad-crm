"""seed_demo uchun haqiqiy ochiladigan kichik fayllar (faqat standart kutubxona)."""

import io
import random
import struct
import zipfile
import zlib


def png(seed, width=1100, height=760):
    """Pushti gradient ustida yengil shovqinli rasm."""
    rng = random.Random(seed)
    base = [rng.randrange(150, 230), rng.randrange(40, 120), rng.randrange(70, 140)]
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        noise = rng.randbytes(width)
        for x in range(width):
            light = (x * 60 // width) + (y * 50 // height) + (noise[x] & 7)
            rows += bytes(min(255, channel + light) for channel in base)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(rows), 1)) + chunk(b"IEND", b"")


def pdf(title, lines, attachment_kb=0):
    """Bir sahifali PDF. attachment_kb: skaner nusxasi o'rnidagi ichki ma'lumot hajmi."""
    ascii_text = lambda text: text.replace("‘", "'").replace("’", "'").encode("ascii", "replace").decode()
    escape = lambda text: ascii_text(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    body = f"BT /F1 22 Tf 60 760 Td ({escape(title)}) Tj /F1 12 Tf 0 -40 Td "
    body += " ".join(f"({escape(line)}) Tj 0 -20 Td" for line in lines) + " ET"
    content = body.encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    if attachment_kb:
        blob = random.Random(title).randbytes(attachment_kb * 1024)
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(blob), blob))
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for number, data in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n%s\nendobj\n" % (number, data))
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    out.writelines(b"%010d 00000 n \n" % offset for offset in offsets)
    out.write(b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref))
    return out.getvalue()


def csv(header, rows):
    return ("\ufeff" + "\n".join(",".join(map(str, row)) for row in [header, *rows])).encode()


def docx(paragraphs):
    ns = "http://schemas.openxmlformats.org"
    text = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{ns}/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Override PartName="/word/document.xml" ContentType='
        '"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="rId1" '
        f'Type="{ns}/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": f'<w:document xmlns:w="{ns}/wordprocessingml/2006/main"><w:body>{text}</w:body></w:document>',
    }
    return archive({name: '<?xml version="1.0" encoding="UTF-8"?>' + xml for name, xml in parts.items()})


def archive(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, data in files.items():
            bundle.writestr(name, data)
    return out.getvalue()
