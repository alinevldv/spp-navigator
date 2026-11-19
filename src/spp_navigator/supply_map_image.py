"""Draw the supply chain map (SC-MAP) as a PNG for the exported SPP.

One column per step in process order, one box per site. Red border = open, unmitigated
vulnerability; grey border = site not active or only submitted for approval. Pillow is used
because it needs no system software (Graphviz is not available everywhere).
"""

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = (  # first one found is used; Pillow's built-in font is the fallback
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
)
BLUE, GREY, RED, TEXT = "#003399", "#9aa3b2", "#c81e1e", "#1f2937"
SCALE = 2  # draw at double size so the image stays sharp in Word and PDF


def font_path() -> str | None:
    """The first available TrueType font with wide character coverage, or None."""
    return next((p for p in FONT_CANDIDATES if Path(p).exists()), None)


def _font(size: int) -> ImageFont.ImageFont:
    path = font_path()
    return ImageFont.truetype(path, size * SCALE) if path else ImageFont.load_default(size * SCALE)


def render_supply_map_png(supply_map: dict, title: str) -> bytes:
    """PNG bytes of the map. supply_map is the dict from views.supply_map()."""
    steps = supply_map["steps"]
    title_font, head_font, body_font = _font(15), _font(12), _font(10)
    col_w, box_h, gap_x, gap_y, margin, head_h = 250, 74, 46, 14, 20, 40
    rows = max((len(s["sites"]) for s in steps), default=1)
    width = margin * 2 + len(steps) * col_w + max(len(steps) - 1, 0) * gap_x
    height = margin * 2 + 34 + head_h + rows * (box_h + gap_y) + 30
    img = Image.new("RGB", (max(width, 400) * SCALE, height * SCALE), "white")
    d = ImageDraw.Draw(img)

    def s(*xs: float) -> list[float]:
        return [x * SCALE for x in xs]

    d.text(s(margin, margin), title, fill=TEXT, font=title_font)
    top = margin + 34
    for i, step in enumerate(steps):
        x = margin + i * (col_w + gap_x)
        d.rounded_rectangle(s(x, top, x + col_w, top + head_h - 6), radius=6 * SCALE, fill=BLUE)
        d.text(
            s(x + 8, top + 9), _fit(d, step["step_name"], head_font, col_w - 16), fill="white", font=head_font
        )
        if i < len(steps) - 1:  # arrow to the next step
            ax, ay = x + col_w + 6, top + head_h / 2 - 3
            d.line(s(ax, ay, ax + gap_x - 12, ay), fill=GREY, width=2 * SCALE)
            d.polygon(s(ax + gap_x - 12, ay - 5, ax + gap_x - 4, ay, ax + gap_x - 12, ay + 5), fill=GREY)
        for j, site in enumerate(step["sites"]):
            y = top + head_h + j * (box_h + gap_y)
            inactive = not site["active"] or site["approval_status"] == "submitted"
            border = RED if site["vulnerable"] else GREY if inactive else BLUE
            fill = "#fff5f5" if site["vulnerable"] else "#f4f6f9" if inactive else "#ffffff"
            d.rounded_rectangle(
                s(x, y, x + col_w, y + box_h),
                radius=6 * SCALE,
                fill=fill,
                outline=border,
                width=(3 if site["vulnerable"] else 1) * SCALE,
            )
            share = f"{site['volume_share_pct']:g}% · " if site["volume_share_pct"] is not None else ""
            notes = []
            if site["approval_status"] == "submitted":
                notes.append("submitted")
            if not site["active"]:
                notes.append("non-active")
            if site.get("single_source"):
                notes.append("single source")
            if site["vulnerable"]:
                notes.append("open vulnerability")
            lines = [
                f"{site['site_id']} {site['name']}",
                f"{site['city']}, {site['country']}",
                f"{share}{site['material']}",
                ", ".join(notes),
            ]
            for k, line in enumerate(lines):
                if line:
                    colour = RED if (k == 3 and site["vulnerable"]) else TEXT
                    d.text(
                        s(x + 8, y + 6 + k * 16),
                        _fit(d, line, body_font, col_w - 16),
                        fill=colour,
                        font=body_font,
                    )
    legend_y = height - margin - 14
    d.text(
        s(margin, legend_y),
        "Red border: open vulnerability without mitigation. Grey: non-active or submitted site.",
        fill=GREY,
        font=body_font,
    )
    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _fit(d: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> str:
    """Shorten text with an ellipsis so it fits in max_w (unscaled) pixels."""
    if d.textlength(text, font=font) <= max_w * SCALE:
        return text
    while text and d.textlength(text + "…", font=font) > max_w * SCALE:
        text = text[:-1]
    return text + "…"
