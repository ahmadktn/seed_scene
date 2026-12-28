"""Draws the simple framing sketch shown with each result.

These are NOT AI images. Each one is a small SVG drawing whose framing follows the
camera text and whose colours follow the lighting text.
"""
import html
import re

# words to look for: (sky, ground, person, sun or lamp)
PALETTES = [
    (("cool", "blue", "night"), ("#7fb9d6", "#3f7391", "#173548", "#e2f4fb")),
    (("warm", "gold", "sun", "glow"), ("#ffc890", "#d97b52", "#5a2620", "#fff3d6")),
    (("neon", "bright"), ("#f29cab", "#8c4a78", "#33203f", "#fff0b8")),
    (("shadow", "tense", "dark"), ("#59656c", "#343d42", "#14191c", "#c4ced2")),
]
DEFAULT_PALETTE = ("#cfe6ec", "#93b3bd", "#33474f", "#ffffff")
PERSON_X = [150, 200, 125, 185, 140, 170]  # where the person stands in each scene


def draw_sketch(camera, lighting, index=0):
    camera_text, light_text = (camera or "").lower(), (lighting or "").lower()

    sky, ground, person, lamp = DEFAULT_PALETTE
    for words, palette in PALETTES:
        if any(word in light_text for word in words):
            sky, ground, person, lamp = palette
            break

    # A closer shot means a bigger person.
    if "close" in camera_text:
        size, feet = 4.4, 460
    elif "wide" in camera_text:
        size, feet = 0.75, 154
    else:
        size, feet = 1.8, 212

    # A high camera sees more ground; a low camera sees more sky.
    # \b means "whole word", so "slow pan" is not mistaken for "low".
    if re.search(r"\bhigh\b", camera_text):
        horizon = 72
    elif re.search(r"\blow\b", camera_text):
        horizon = 148
    else:
        horizon = 112
    x = PERSON_X[index % len(PERSON_X)]
    lamp_x = 70 if x > 160 else 250

    return f"""<svg viewBox="0 0 320 180" role="img" aria-label="Framing sketch: {html.escape(camera or '')}">
<rect width="320" height="180" fill="{sky}"/>
<circle cx="{lamp_x}" cy="46" r="24" fill="{lamp}"/>
<path d="M0 {horizon}Q90 {horizon - 14} 170 {horizon}T320 {horizon - 4}V180H0Z" fill="{ground}"/>
<g transform="translate({x} {feet}) scale({size})" fill="{person}"><circle cy="-85" r="11"/>
<path d="M-15-38C-16-80 16-80 15-38L10 0H2L0-30-2 0H-10Z"/></g>
<path d="M12 28V12H28M292 12H308V28M308 152V168H292M28 168H12V152" fill="none" stroke="#fff" stroke-width="2.5"/>
</svg>"""
