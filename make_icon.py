"""Generuje icon.ico dla aplikacji DynamicBar.

Ciemna pigułka (fiolet / niebieski / czerń) z subtelnie świecącymi oczkami.
Wymaga: pip install pillow
Użycie:  python make_icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT_PATH = Path(__file__).resolve().parent / "icon.ico"
SIZES = [(16, 16), (32, 32), (48, 48), (256, 256)]

S = 1024  # rozmiar roboczy (supersampling), potem skalowanie w dół

# Geometria pigułki
PILL_BOX = (56, 272, S - 56, S - 272)
PILL_RADIUS = (PILL_BOX[3] - PILL_BOX[1]) // 2

# Kolory
GLOW_PURPLE = (120, 80, 255)
EYE_GLOW = (110, 170, 255)
EYE_CORE = (215, 238, 255)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(size, stops):
    """Pionowy gradient wg listy (pozycja 0..1, kolor RGB)."""
    w, h = size
    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / (h - 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                color = lerp(c0, c1, (t - p0) / (p1 - p0))
                break
        draw.line([(0, y), (w, y)], fill=color)
    return img


def pill_mask(box=PILL_BOX, radius=PILL_RADIUS):
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius, fill=255)
    return mask


def glow_layer(draw_fn, color, blur, alpha=255):
    """Warstwa RGBA z rozmytą poświatą rysowanego kształtu."""
    mask = Image.new("L", (S, S), 0)
    draw_fn(ImageDraw.Draw(mask))
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    mask = mask.point(lambda v: v * alpha // 255)
    layer = Image.new("RGBA", (S, S), color + (0,))
    layer.putalpha(mask)
    return layer


def build_icon():
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mask = pill_mask()

    # 1) Zewnętrzna poświata pigułki (fioletowo-niebieska)
    outer = glow_layer(
        lambda d: d.rounded_rectangle(PILL_BOX, radius=PILL_RADIUS, fill=255),
        GLOW_PURPLE, blur=34, alpha=120,
    )
    canvas = Image.alpha_composite(canvas, outer)

    # 2) Korpus: gradient fiolet -> niebieski -> czerń
    body = vertical_gradient(
        (S, S),
        [
            (0.00, (28, 28, 40)),
            (0.27, (92, 58, 190)),    # fiolet u góry pigułki
            (0.50, (38, 48, 140)),    # niebieski w środku
            (0.78, (12, 12, 30)),
            (1.00, (4, 4, 10)),       # czerń na dole
        ],
    ).convert("RGBA")
    body.putalpha(mask)
    canvas = Image.alpha_composite(canvas, body)

    # 3) Delikatny połysk w górnej połowie (przycięty do pigułki)
    gloss = Image.new("L", (S, S), 0)
    ImageDraw.Draw(gloss).rounded_rectangle(
        (PILL_BOX[0] + 60, PILL_BOX[1] + 22, PILL_BOX[2] - 60, 470),
        radius=140, fill=70,
    )
    gloss = gloss.filter(ImageFilter.GaussianBlur(18))
    gloss = Image.composite(gloss, Image.new("L", (S, S), 0), mask)
    gloss_layer = Image.new("RGBA", (S, S), (190, 170, 255, 0))
    gloss_layer.putalpha(gloss)
    canvas = Image.alpha_composite(canvas, gloss_layer)

    # 4) Wewnętrzne ciemnienie krawędzi dla głębi
    inner = Image.new("L", (S, S), 0)
    ImageDraw.Draw(inner).rounded_rectangle(PILL_BOX, radius=PILL_RADIUS, outline=255, width=46)
    inner = inner.filter(ImageFilter.GaussianBlur(26))
    inner = Image.composite(inner, Image.new("L", (S, S), 0), mask).point(lambda v: v * 110 // 255)
    shade = Image.new("RGBA", (S, S), (0, 0, 8, 0))
    shade.putalpha(inner)
    canvas = Image.alpha_composite(canvas, shade)

    # 5) Cienki, świecący rant
    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rim_grad = vertical_gradient(
        (S, S), [(0.0, (170, 140, 255)), (0.5, (70, 110, 255)), (1.0, (40, 40, 110))]
    ).convert("RGBA")
    rim_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(rim_mask).rounded_rectangle(
        PILL_BOX, radius=PILL_RADIUS, outline=150, width=9
    )
    rim_mask = rim_mask.filter(ImageFilter.GaussianBlur(1.5))
    rim_grad.putalpha(rim_mask)
    rim = Image.alpha_composite(rim, rim_grad)
    canvas = Image.alpha_composite(canvas, rim)

    # 6) Oczka: poświata + rdzeń
    cy = S // 2 + 6
    eyes = [(S // 2 - 128, cy), (S // 2 + 128, cy)]
    ew, eh = 50, 80  # półosie elips

    def draw_eyes(d, grow=0):
        for cx, y in eyes:
            d.ellipse((cx - ew - grow, y - eh - grow, cx + ew + grow, y + eh + grow), fill=255)

    canvas = Image.alpha_composite(canvas, glow_layer(lambda d: draw_eyes(d, 26), EYE_GLOW, 46, 150))
    canvas = Image.alpha_composite(canvas, glow_layer(lambda d: draw_eyes(d, 6), EYE_GLOW, 16, 200))

    eye_body = glow_layer(lambda d: draw_eyes(d, 0), EYE_GLOW, 3, 255)
    canvas = Image.alpha_composite(canvas, eye_body)

    def draw_core(d):
        for cx, y in eyes:
            d.ellipse((cx - ew * 0.55, y - eh * 0.62, cx + ew * 0.55, y + eh * 0.62), fill=255)

    canvas = Image.alpha_composite(canvas, glow_layer(draw_core, EYE_CORE, 7, 255))

    return canvas


def main():
    master = build_icon().resize((256, 256), Image.LANCZOS)
    master.save(OUT_PATH, format="ICO", sizes=SIZES)
    print(f"Zapisano: {OUT_PATH}  (rozmiary: {', '.join(f'{w}x{h}' for w, h in SIZES)})")


if __name__ == "__main__":
    main()
