from PIL import Image, ImageDraw, ImageFont
import pathlib
out = pathlib.Path(__file__).resolve().parent / 'store'; out.mkdir(parents=True, exist_ok=True)
PINK = (255, 131, 187); GREEN = (47, 208, 138); LIME = (217, 249, 157); DARK = (11, 11, 18)

def font(name, size):
    for p in (rf'C:/Windows/Fonts/{name}',):
        try: return ImageFont.truetype(p, size)
        except Exception: pass
    return ImageFont.load_default()

# 1) 512x512 app icon (same art as launcher icon: rounded dark square, pink/green split circle)
im = Image.new('RGBA', (512, 512), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
d.rounded_rectangle([0, 0, 511, 511], radius=112, fill=DARK)
d.pieslice([110, 110, 402, 402], 90, 270, fill=PINK)
d.pieslice([110, 110, 402, 402], 270, 90, fill=GREEN)
d.ellipse([228, 228, 284, 284], fill=DARK)
im.save(out / 'icon-512.png')

# 2) 1024x500 feature graphic
fg = Image.new('RGB', (1024, 500), (7, 7, 10)); g = ImageDraw.Draw(fg)
cx, cy, r = 190, 250, 112
g.pieslice([cx - r, cy - r, cx + r, cy + r], 90, 270, fill=PINK)
g.pieslice([cx - r, cy - r, cx + r, cy + r], 270, 90, fill=GREEN)
g.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=(7, 7, 10))
g.text((350, 128), 'Pocket LP', font=font('segoeuib.ttf', 86), fill=(246, 245, 248))
g.text((352, 240), 'Uniswap LP tracker  ·  USD + sats  ·  33 chains', font=font('segoeui.ttf', 28), fill=(180, 178, 188))
g.rounded_rectangle([352, 312, 352 + 300, 312 + 50], radius=25, fill=LIME)
g.text((372, 323), 'Free beta  ·  Android', font=font('segoeuib.ttf', 22), fill=(17, 17, 17))
g.text((352, 398), 'Read-only. No keys. No account.', font=font('segoeui.ttf', 24), fill=(120, 118, 128))
fg.save(out / 'feature-1024x500.png')
print('assets ok', sorted(p.name for p in out.iterdir()))
