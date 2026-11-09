"""Geração procedural de texturas.

Todas as texturas são desenhadas em tempo de execução com `Pillow` e
`numpy` — nenhuma imagem externa é baixada ou empacotada. Isso garante que
o projeto continue 100% livre de assets de terceiros (e de qualquer
questão de direitos de imagem), além de manter o tamanho do repositório
mínimo.
"""

from __future__ import annotations

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from iron_reaper.config3d import TEXTURE_SIZE

_RNG = np.random.default_rng(seed=1992)


def _add_noise(image: Image.Image, amount: float) -> Image.Image:
    """Soma ruído granular à imagem para evitar uma aparência "plástica" lisa."""
    array = np.array(image).astype(np.int16)
    noise = _RNG.integers(-int(255 * amount), int(255 * amount) + 1, size=array.shape[:2])
    for channel in range(3):
        array[:, :, channel] = np.clip(array[:, :, channel] + noise, 0, 255)
    return Image.fromarray(array.astype(np.uint8))


def generate_brick_texture(size: int = TEXTURE_SIZE) -> Image.Image:
    """Gera uma textura de parede de tijolos com argamassa entre as fileiras."""
    mortar_color = (58, 50, 48)
    image = Image.new("RGB", (size, size), mortar_color)
    draw = ImageDraw.Draw(image)

    rows = 6
    brick_h = size // rows
    for row in range(rows):
        y0 = row * brick_h
        y1 = y0 + brick_h - 3
        offset = (brick_h * 1.5) if row % 2 == 0 else 0.0
        brick_w = size // 4
        x = -brick_w + int(offset)
        while x < size:
            base_r, base_g, base_b = 132, 58, 46
            jitter = int(_RNG.integers(-12, 13))
            color = (
                max(0, min(255, base_r + jitter)),
                max(0, min(255, base_g + jitter // 2)),
                max(0, min(255, base_b + jitter // 2)),
            )
            draw.rectangle([x, y0, x + brick_w - 3, y1], fill=color)
            x += brick_w

    image = image.filter(ImageFilter.SMOOTH)
    return _add_noise(image, amount=0.05)


def generate_metal_panel_texture(size: int = TEXTURE_SIZE) -> Image.Image:
    """Gera um painel metálico com rebites e leve corrosão (rust) nas bordas."""
    base_color = (74, 78, 86)
    image = Image.new("RGB", (size, size), base_color)
    draw = ImageDraw.Draw(image)

    panel_margin = size // 16
    draw.rectangle(
        [panel_margin, panel_margin, size - panel_margin, size - panel_margin],
        outline=(34, 36, 40),
        width=max(2, size // 64),
    )

    rivet_radius = size // 48
    offsets = (panel_margin * 2, size - panel_margin * 2)
    for ox in offsets:
        for oy in offsets:
            draw.ellipse(
                [ox - rivet_radius, oy - rivet_radius, ox + rivet_radius, oy + rivet_radius],
                fill=(110, 112, 118),
                outline=(40, 40, 44),
            )

    # Manchas de corrosão (rust) espalhadas aleatoriamente.
    for _ in range(14):
        cx, cy = _RNG.integers(0, size, size=2)
        radius = int(_RNG.integers(size // 40, size // 14))
        rust_color = (96, 52, 28)
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=rust_color)

    image = image.filter(ImageFilter.GaussianBlur(radius=1.2))
    return _add_noise(image, amount=0.04)


def generate_hazard_panel_texture(size: int = TEXTURE_SIZE) -> Image.Image:
    """Gera um painel "de perigo" (faixas diagonais amarelo/preto) usado em
    pontos de interesse do mapa (ex.: tile_value == 3 nos mapas atuais).
    """
    image = Image.new("RGB", (size, size), (26, 24, 22))
    draw = ImageDraw.Draw(image)

    stripe_width = size // 8
    for offset in range(-size, size * 2, stripe_width * 2):
        draw.polygon(
            [
                (offset, 0),
                (offset + stripe_width, 0),
                (offset + stripe_width - size, size),
                (offset - size, size),
            ],
            fill=(214, 168, 24),
        )

    return _add_noise(image, amount=0.05)


def generate_floor_texture(size: int = TEXTURE_SIZE) -> Image.Image:
    """Gera uma textura de piso de concreto sujo, com manchas e trincas leves."""
    image = Image.new("RGB", (size, size), (46, 44, 42))
    draw = ImageDraw.Draw(image)

    for _ in range(40):
        cx, cy = _RNG.integers(0, size, size=2)
        radius = int(_RNG.integers(2, size // 10))
        shade = int(_RNG.integers(-14, 10))
        base = 46 + shade
        draw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            fill=(base, base - 2, base - 4),
        )

    image = image.filter(ImageFilter.GaussianBlur(radius=0.8))
    return _add_noise(image, amount=0.06)


def generate_ceiling_texture(size: int = TEXTURE_SIZE) -> Image.Image:
    """Gera uma textura de teto com painéis de grade metálica (estilo duto)."""
    image = Image.new("RGB", (size, size), (30, 31, 34))
    draw = ImageDraw.Draw(image)

    grid_step = size // 6
    for x in range(0, size, grid_step):
        draw.line([(x, 0), (x, size)], fill=(18, 19, 21), width=2)
    for y in range(0, size, grid_step):
        draw.line([(0, y), (size, y)], fill=(18, 19, 21), width=2)

    return _add_noise(image, amount=0.04)


def upload_texture(ctx: moderngl.Context, image: Image.Image) -> moderngl.Texture:
    """Sobe uma imagem PIL para a GPU como uma textura `moderngl` com mipmaps."""
    rgba = image.convert("RGB")
    texture = ctx.texture(rgba.size, components=3, data=rgba.tobytes())
    texture.build_mipmaps()
    texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    texture.repeat_x = True
    texture.repeat_y = True
    return texture
