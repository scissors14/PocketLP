"""Generate the Pocket LP Discord server icon (512 + 1024) and server banner (960x540)."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import pathlib, math

OUT = pathlib.Path(__file__).resolve().parent / 'store'
OUT.mkdir(parents=True, exist_ok=True)
PINK = (255, 131, 187); GREEN = (47, 208, 138); LIME = (217, 249, 157)
BLURPLE = (88, 101, 242); DARK = (11, 11, 18); TXT = (244, 243, 247); MUT = (160, 157, 172)

def font(name, size):
    for p in (rf'C:/Windows/Fonts/{name}', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        try: return ImageFont.truetype(p, size)
        except Exception: pass
    return ImageFont.load_default()

def vgrad(w, h, top, bot):
    im = Image.new('RGB', (w, h)); d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    return im

def glow(im, cx, cy, r, color, alpha):
    layer = Image.new('RGBA', im.size, (0, 0, 0, 0)); g = ImageDraw.Draw(layer)
    g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.45))
    im.alpha_composite(layer)

def coin(d, cx, cy, r, ring=True):
    if ring:
        d.ellipse([cx - r - 26, cy - r - 26, cx + r + 26, cy + r + 26], outline=(255, 255, 255, 30), width=14)
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 90, 270, fill=PINK + (255,))
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 270, 90, fill=GREEN + (255,))
    d.ellipse([cx - r * 0.21, cy - r * 0.21, cx + r * 0.21, cy + r * 0.21], fill=DARK + (255,))
    # soft highlight on top-left
    d.arc([cx - r + 26, cy - r + 26, cx + r - 26, cy + r - 26], 190, 258, fill=(255, 255, 255, 70), width=18)
    d.arc([cx - r + 26, cy - r + 26, cx + r - 26, cy + r - 26], 288, 340, fill=(255, 255, 255, 36), width=18)

# ---------------- server icon: 512 (drawn at 2048, circle-safe) ----------------
S = 4; N = 512 * S
icon = vgrad(N, N, (24, 22, 46), (8, 8, 13)).convert('RGBA')
glow(icon, N * 0.30, N * 0.22, N * 0.55, BLURPLE, 150)
glow(icon, N * 0.80, N * 0.86, N * 0.50, PINK, 70)
glow(icon, N * 0.16, N * 0.84, N * 0.42, GREEN, 55)
d = ImageDraw.Draw(icon, 'RGBA')
cx = cy = N / 2; r = N * 0.335
coin(d, cx, cy, r)
for size in (512, 1024):
    icon.convert('RGB').resize((size, size), Image.LANCZOS).save(OUT / f'discord-icon-{size}.png', optimize=True)

# ---------------- server banner: 960x540 (drawn 1920x1080) ----------------
BW, BH = 1920, 1080
ban = vgrad(BW, BH, (22, 20, 44), (8, 8, 13)).convert('RGBA')
glow(ban, BW * 0.18, BH * 0.30, BH * 0.62, BLURPLE, 150)
glow(ban, BW * 0.92, BH * 0.85, BH * 0.55, PINK, 65)
glow(ban, BW * 0.05, BH * 0.95, BH * 0.45, GREEN, 55)
d = ImageDraw.Draw(ban, 'RGBA')
coin(d, 330, 540, 235)
d.text((680, 300), 'Pocket LP', font=font('segoeuib.ttf', 172), fill=TXT)
d.text((688, 512), 'Community Discord', font=font('segoeuib.ttf', 66), fill=LIME)
d.text((690, 606), 'LP talk  ·  fees  ·  sats  ·  gas  ·  updates first', font=font('segoeui.ttf', 40), fill=MUT)
x = 690
for label in ('Read-only', '33 chains', 'Free beta', 'Open source'):
    f = font('segoeuib.ttf', 34); w = d.textlength(label, font=f)
    d.rounded_rectangle([x, 700, x + w + 56, 774], radius=37, fill=(17, 17, 23, 230), outline=(60, 60, 76, 255), width=2)
    d.text((x + 28, 716), label, font=f, fill=TXT); x += w + 82
ban.convert('RGB').resize((960, 540), Image.LANCZOS).save(OUT / 'discord-banner-960x540.png', optimize=True)
print('ok', [p.name for p in OUT.glob('discord-*')])
