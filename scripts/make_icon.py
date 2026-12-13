"""Build rust/assets/icon.ico: the game's own icon (rust/assets/game_icon.png, extracted locally from
the installed game, not kept in the repo) with a wrench badge so the tool is easy to tell apart.
Usage: py -3 scripts/make_icon.py   (needs Pillow)"""
from pathlib import Path
from PIL import Image, ImageDraw

A = Path(__file__).resolve().parent.parent / "rust" / "assets"
base = Image.open(A / "game_icon.png").convert("RGBA").resize((256, 256), Image.LANCZOS)
S = 4; N = 256 * S
ov = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
cx, cy, r = int(N * 0.815), int(N * 0.815), int(N * 0.175)        # badge, bottom-right
d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(27, 20, 24, 255), outline=(123, 216, 143, 255), width=int(N * 0.022))
w = Image.new("RGBA", (N, N), (0, 0, 0, 0)); wd = ImageDraw.Draw(w)   # wrench, upright, then rotated
col = (242, 230, 234, 255); m = N // 2
hw, hl = int(r * 0.17), int(r * 0.78)
wd.rounded_rectangle([m - hw, m - hl + int(r * .25), m + hw, m + hl], radius=hw, fill=col)
hr = int(r * 0.36); hy = m - hl + int(r * .12)
wd.ellipse([m - hr, hy - hr, m + hr, hy + hr], fill=col)
jw = int(hr * 0.42)
wd.rectangle([m - jw, hy - hr - 4, m + jw, hy + int(hr * .15)], fill=(0, 0, 0, 0))
wd.ellipse([m - int(hw * .55), m + hl - int(hw * 2.2), m + int(hw * .55), m + hl - int(hw * 1.1)], fill=(27, 20, 24, 255))
w = w.rotate(-45, resample=Image.BICUBIC, center=(m, m))
ov.alpha_composite(w, (cx - m, cy - m))
out = Image.alpha_composite(base, ov.resize((256, 256), Image.LANCZOS))
out.save(A / "icon_preview.png")
out.save(A / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
print("wrote", A / "icon.ico")
