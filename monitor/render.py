"""Pictures: true colour views and a map of when each change began."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BLUE, GREEN, RED = 0, 1, 2

# One colour per year a change began (colour-blind safe ordering).
YEAR_COLOURS = {
    2021: (68, 1, 84), 2022: (59, 82, 139), 2023: (33, 145, 140),
    2024: (94, 201, 98), 2025: (253, 231, 37), 2026: (240, 80, 40),
}


def true_colour(img, gain=3.5):
    """(6, H, W) reflectance -> (H, W, 3) 8-bit picture. Unseen pixels are grey."""
    rgb = np.stack([img[RED], img[GREEN], img[BLUE]], axis=-1).astype(float) * gain
    rgb = np.clip(np.nan_to_num(rgb, nan=0.5), 0, 1)
    return (rgb ** (1 / 1.2) * 255).astype(np.uint8)


def change_overlay(base_rgb, first, months, alpha=0.75):
    """Paint changed pixels over a picture, coloured by the year the change began."""
    out = base_rgb.astype(float).copy()
    for t in np.unique(first[first >= 0]):
        year = int(months[t][:4])
        colour = np.array(YEAR_COLOURS.get(year, (255, 255, 255)), float)
        mask = first == t
        out[mask] = (1 - alpha) * out[mask] + alpha * colour
    return out.astype(np.uint8)


def side_by_side(left, right, left_label, right_label, scale=2):
    gap = 12
    h, w = left.shape[:2]
    canvas = Image.new("RGB", (w * 2 + gap, h + 28), "white")
    canvas.paste(Image.fromarray(left), (0, 28))
    canvas.paste(Image.fromarray(right), (w + gap, 28))
    draw = ImageDraw.Draw(canvas)
    draw.text((4, 8), left_label, fill="black")
    draw.text((w + gap + 4, 8), right_label, fill="black")
    return canvas.resize((canvas.width * scale, canvas.height * scale), Image.NEAREST)


def with_legend(picture, title, scale=2):
    """Enlarge a picture and add a title and the year colour key above it."""
    img = Image.fromarray(picture)
    img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    size = max(12, img.width // 110)            # text grows with the picture
    font = ImageFont.load_default(size)
    band = size * 4
    canvas = Image.new("RGB", (img.width, img.height + band), "white")
    canvas.paste(img, (0, band))
    draw = ImageDraw.Draw(canvas)
    draw.text((size, size // 2), title, fill="black", font=font)
    x = size
    for year, colour in YEAR_COLOURS.items():
        draw.rectangle([x, size * 2.3, x + size, size * 3.3], fill=colour)
        draw.text((x + size * 1.4, size * 2.2), str(year), fill="black", font=font)
        x += size * 6
    return canvas
