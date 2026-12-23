"""Draw the map symbol sheet used by the GIS map. Offline tool: needs Pillow.

Run from the repository root: ``python scripts/build_map_icons.py``. Symbols differ by glyph as
well as colour, and none of them uses the protected red cross or red crescent emblems.
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUTPUT = Path(__file__).resolve().parents[1] / "src/emergency_health_access/ui/map_files/map_icons.png"
CELL, SCALE = 96, 8
WHITE = (255, 255, 255, 255)
SYMBOLS = {"hospital": "#1B3A5C", "emergency_center": "#7A3E9D", "ambulance_center": "#2563C9",
           "clinic": "#4B7285", "destination": "#C2263E", "closed": "#C2263E"}


def bars(draw, *boxes):
    for box in boxes:
        draw.rectangle([value * SCALE for value in box], fill=WHITE)


def symbol(kind, color):
    size = CELL * SCALE
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def scaled(*values):
        return [value * SCALE for value in values]

    if kind == "destination":  # a pin whose tip marks the facility
        draw.ellipse(scaled(17, 2, 79, 64), fill=WHITE)
        draw.polygon(scaled(22, 48, 74, 48, 48, 95), fill=WHITE)
        draw.ellipse(scaled(22, 7, 74, 59), fill=color)
        draw.polygon(scaled(27, 49, 69, 49, 48, 87), fill=color)
        bars(draw, (43, 19, 53, 47), (34, 28, 62, 38))
    elif kind == "closed":
        draw.ellipse(scaled(6, 6, 90, 90), fill=WHITE)
        draw.ellipse(scaled(13, 13, 83, 83), fill=color)
        bars(draw, (26, 41, 70, 55))
    else:
        draw.rounded_rectangle(scaled(6, 6, 90, 90), radius=24 * SCALE, fill=WHITE)
        draw.rounded_rectangle(scaled(13, 13, 83, 83), radius=18 * SCALE, fill=color)
        if kind == "hospital":
            bars(draw, (29, 27, 40, 69), (56, 27, 67, 69), (38, 43, 58, 53))
        elif kind == "ambulance_center":
            bars(draw, (22, 32, 54, 60))
            draw.polygon(scaled(57, 40, 67, 40, 75, 50, 75, 60, 57, 60), fill=WHITE)
            for x in (35, 62):
                draw.ellipse(scaled(x - 8, 52, x + 8, 68), fill=color)
                draw.ellipse(scaled(x - 5, 55, x + 5, 65), fill=WHITE)
        elif kind == "emergency_center":
            bars(draw, (42, 25, 54, 71), (25, 42, 71, 54))
        else:
            bars(draw, (43, 32, 53, 64), (32, 43, 64, 53))
    return image.resize((CELL, CELL), Image.LANCZOS)


def main():
    sheet = Image.new("RGBA", (CELL * len(SYMBOLS), CELL), (0, 0, 0, 0))
    for index, (kind, color) in enumerate(SYMBOLS.items()):
        sheet.paste(symbol(kind, color), (index * CELL, 0))
    sheet.save(OUTPUT, optimize=True)
    print(f"{OUTPUT.name}: {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
