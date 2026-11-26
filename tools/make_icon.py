"""生成 assets/app.ico 多尺寸应用图标。

需要 Pillow（仅图标生成使用，不在 requirement.txt 运行时依赖中）：
    python3 -m pip install pillow
    python3 tools/make_icon.py

配色取自 ui/app/theme.py：墨色 #1C1914、纸色 #F8F3E7、朱红 #A83226。
"""

import io
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

INK = (28, 25, 20, 255)
PAPER = (248, 243, 231, 255)
ACCENT = (168, 50, 38, 255)
ACCENT_DEEP = (127, 36, 27, 255)
LINE = (217, 205, 182, 255)

SUPERSAMPLE = 8
SIZES = (16, 24, 32, 48, 64, 128, 256)


def _check(draw, cx, cy, scale, width, color=PAPER):
    points = [
        (cx - 0.070 * scale, cy + 0.000 * scale),
        (cx - 0.018 * scale, cy + 0.052 * scale),
        (cx + 0.078 * scale, cy - 0.070 * scale),
    ]
    draw.line(points, fill=color, width=max(1, int(width)), joint="curve")
    radius = width / 2.0
    for x, y in (points[0], points[-1]):
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)


def draw(size):
    width = size * SUPERSAMPLE
    img = Image.new("RGBA", (width, width), (0, 0, 0, 0))
    draw_ctx = ImageDraw.Draw(img)

    # 底板：深墨圆角方形
    draw_ctx.rounded_rectangle(
        [0.015 * width, 0.015 * width, 0.985 * width, 0.985 * width],
        radius=0.215 * width,
        fill=INK,
    )

    detail = size >= 48
    if detail:
        book = [0.170 * width, 0.145 * width, 0.830 * width, 0.855 * width]
        radius = 0.050 * width
        spine_right = 0.275 * width
        mark_x1, mark_x2 = 0.722 * width, 0.778 * width
        seal_cx, seal_cy, seal_r = 0.555 * width, 0.445 * width, 0.155 * width
    else:
        book = [0.150 * width, 0.120 * width, 0.850 * width, 0.880 * width]
        radius = 0.060 * width
        spine_right = 0.282 * width
        mark_x1 = mark_x2 = 0.0
        seal_cx, seal_cy, seal_r = 0.590 * width, 0.500 * width, 0.170 * width

    # 书本封面
    draw_ctx.rounded_rectangle(book, radius=radius, fill=PAPER)

    # 书脊：左侧圆角、右侧平直
    draw_ctx.rounded_rectangle(
        [book[0], book[1], spine_right, book[3]], radius=radius, fill=ACCENT
    )
    draw_ctx.rectangle(
        [spine_right - radius, book[1], spine_right, book[3]], fill=ACCENT
    )

    if detail:
        # 书签
        draw_ctx.polygon(
            [
                (mark_x1, 0.145 * width),
                (mark_x2, 0.145 * width),
                (mark_x2, 0.300 * width),
                ((mark_x1 + mark_x2) / 2, 0.258 * width),
                (mark_x1, 0.300 * width),
            ],
            fill=ACCENT_DEEP,
        )

        # 账簿横线
        for y in (0.655, 0.715, 0.775):
            draw_ctx.line(
                [(0.345 * width, y * width), (0.735 * width, y * width)],
                fill=LINE,
                width=max(1, int(0.016 * width)),
            )

        # 印章外圈与对勾
        draw_ctx.ellipse(
            [
                seal_cx - seal_r,
                seal_cy - seal_r,
                seal_cx + seal_r,
                seal_cy + seal_r,
            ],
            fill=ACCENT,
        )
        inner = seal_r * 0.855
        draw_ctx.ellipse(
            [seal_cx - inner, seal_cy - inner, seal_cx + inner, seal_cy + inner],
            outline=PAPER,
            width=max(1, int(0.012 * width)),
        )
        _check(draw_ctx, seal_cx, seal_cy, width, 0.040 * width)
    else:
        # 小尺寸：实心朱印，32px 起保留对勾
        draw_ctx.ellipse(
            [
                seal_cx - seal_r,
                seal_cy - seal_r,
                seal_cx + seal_r,
                seal_cy + seal_r,
            ],
            fill=ACCENT,
        )
        if size >= 32:
            _check(draw_ctx, seal_cx, seal_cy, width, 0.058 * width)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def write_ico(path: Path, sizes=SIZES) -> None:
    entries = []
    payload = b""
    offset = 6 + 16 * len(sizes)
    for size in sizes:
        buf = io.BytesIO()
        draw(size).save(buf, format="PNG", optimize=True)
        png = buf.getvalue()
        dim = 0 if size >= 256 else size
        entries.append(
            struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        )
        offset += len(png)
        payload += png

    header = struct.pack("<HHH", 0, 1, len(sizes))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + b"".join(entries) + payload)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "assets"
    ico = out_dir / "app.ico"
    write_ico(ico)
    print("ico: %s (%d bytes)" % (ico, ico.stat().st_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
