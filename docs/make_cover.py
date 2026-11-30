"""Textless cover: search pages and a pinned instruction note going into one envelope
(Phi gets everything in a single message), and a heartbeat line along the bottom (the
blank line that keeps the public stream open).

Drawn at 2x and downsampled; written at 1376x578 (dev.to) and 1200x675 (Builder
Center), each named by a hash of its bytes.

    python3 docs/make_cover.py docs
"""

import hashlib
import io
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SURFACE = (26, 26, 25)
PAPER = (236, 233, 224)
PAPER_2 = (214, 210, 199)
MUTED = (128, 127, 120)
BLUE = (57, 135, 229)
ORANGE = (217, 89, 38)


def arrow_head(d, tip, angle, size, fill):
    a1, a2 = angle + math.radians(150), angle - math.radians(150)
    pts = [
        tip,
        (tip[0] + size * math.cos(a1), tip[1] + size * math.sin(a1)),
        (tip[0] + size * math.cos(a2), tip[1] + size * math.sin(a2)),
    ]
    d.polygon(pts, fill=fill)


def page(d, x, y, w, h, u, fill, accent):
    d.rounded_rectangle([x, y, x + w, y + h], 8 * u, fill=fill)
    for i, ln in enumerate([0.75, 0.55, 0.8, 0.45, 0.65]):
        ly = y + 28 * u + i * 26 * u
        col = accent if i == 0 else MUTED
        d.rounded_rectangle([x + 22 * u, ly - 5 * u, x + 22 * u + (w - 44 * u) * ln, ly + 5 * u], 5 * u, fill=col)


def draw(w, h):
    S = 2
    W, H = w * S, h * S
    img = Image.new("RGB", (W, H), SURFACE)
    d = ImageDraw.Draw(img)
    u = min(H / 578, W / 1376)
    cx, cy = W / 2, H * 0.44

    # search results: a fanned stack of pages on the left, sliding right
    pw, ph = 170 * u, 170 * u
    px = cx - 470 * u
    for i, ang in enumerate([-10, -4, 2]):
        layer = Image.new("RGBA", (int(pw + 60 * u), int(ph + 60 * u)), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        page(ld, 30 * u, 30 * u, pw, ph, u, PAPER if i == 2 else PAPER_2, BLUE)
        layer = layer.rotate(ang, resample=Image.BICUBIC, expand=False)
        img.paste(layer, (int(px + i * 14 * u - 30 * u), int(cy - ph / 2 - 30 * u + i * 6 * u)), layer)
    d = ImageDraw.Draw(img)
    ax0, ax1 = px + pw + 60 * u, cx - 190 * u
    d.line([ax0, cy, ax1 - 18 * u, cy], fill=PAPER, width=int(10 * u))
    arrow_head(d, (ax1, cy), 0, 34 * u, PAPER)

    # the envelope: one message, blue
    ew, eh = 330 * u, 210 * u
    ex, ey = cx - ew / 2 + 40 * u, cy - eh / 2
    d.rounded_rectangle([ex, ey, ex + ew, ey + eh], 14 * u, fill=BLUE)
    lw = int(9 * u)
    d.line([ex + 10 * u, ey + 12 * u, ex + ew / 2, ey + eh * 0.55], fill=SURFACE, width=lw)
    d.line([ex + ew - 10 * u, ey + 12 * u, ex + ew / 2, ey + eh * 0.55], fill=SURFACE, width=lw)

    # the instruction note pinned to the front of the envelope, orange
    nw, nh = 120 * u, 96 * u
    nx, ny = ex + ew - nw * 0.55, ey - nh * 0.45
    note = Image.new("RGBA", (int(nw + 40 * u), int(nh + 40 * u)), (0, 0, 0, 0))
    nd = ImageDraw.Draw(note)
    nd.rounded_rectangle([20 * u, 20 * u, 20 * u + nw, 20 * u + nh], 6 * u, fill=ORANGE)
    for i, ln in enumerate([0.7, 0.5, 0.6]):
        ly = 20 * u + 30 * u + i * 20 * u
        nd.rounded_rectangle([38 * u, ly - 4 * u, 38 * u + (nw - 36 * u) * ln, ly + 4 * u], 4 * u, fill=PAPER)
    note = note.rotate(8, resample=Image.BICUBIC, expand=False)
    img.paste(note, (int(nx - 20 * u), int(ny - 20 * u)), note)
    d = ImageDraw.Draw(img)
    pin = (nx + nw * 0.5, ny + 14 * u)
    r = 11 * u
    d.ellipse([pin[0] - r, pin[1] - r, pin[0] + r, pin[1] + r], fill=PAPER)

    # out to the right: arrow toward the reader
    bx0, bx1 = ex + ew + 40 * u, ex + ew + 200 * u
    d.line([bx0, cy, bx1 - 18 * u, cy], fill=PAPER, width=int(10 * u))
    arrow_head(d, (bx1, cy), 0, 34 * u, PAPER)

    # heartbeat line along the bottom: flat, a blip, flat, a blip
    base = H * 0.80
    xs = [W * 0.08]
    pts = [(xs[0], base)]
    beat = [(0, 0), (14, -10), (28, 0), (40, 0), (52, 46), (68, -92), (84, 30), (98, 0)]
    step = (W * 0.84) / 3
    for k in range(3):
        x0 = W * 0.08 + k * step + step * 0.55
        pts.append((x0, base))
        pts.extend((x0 + bx * u, base + by * u) for bx, by in beat)
    pts.append((W * 0.92, base))
    d.line(pts, fill=ORANGE, width=int(8 * u), joint="curve")

    return img.resize((w, h), Image.LANCZOS)


def save(img, out_dir: Path, stem: str) -> Path:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    data = buf.getvalue()
    path = out_dir / f"{stem}.{hashlib.sha256(data).hexdigest()[:8]}.jpg"
    path.write_bytes(data)
    return path


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    for (w, h), stem in [((1376, 578), "devto-cover"), ((1200, 675), "builder-cover")]:
        p = save(draw(w, h), out, stem)
        print(f"wrote {p} {w}x{h} {p.stat().st_size // 1024} KB")
