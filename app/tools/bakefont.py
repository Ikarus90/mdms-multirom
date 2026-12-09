from PIL import Image, ImageDraw, ImageFont
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 10)
def render(ch):
    im = Image.new('L', (16, 16), 0); d = ImageDraw.Draw(im); d.fontmode = '1'
    d.text((0, 0), ch, font=f, fill=255); return im
H = render('H'); bb = H.getbbox(); top = bb[1]; print('H bbox', bb)
out = bytearray()
for c in range(0x20, 0x60):
    im = render(chr(c)); rows = []
    for y in range(8):
        v = 0
        for x in range(8):
            yy = y + top
            if yy < 16 and im.getpixel((x, yy)) > 127: v |= 0x80 >> x
        rows.append(v)
    out += bytes(rows)
open('mdms/data/font.bin', 'wb').write(out)
# preview
pv = Image.new('L', (64 * 9, 9), 0)
for i in range(64):
    for y in range(8):
        for x in range(8):
            if out[i*8+y] & (0x80 >> x): pv.putpixel((i*9+x, y), 255)
pv.resize((64*9*3, 27), Image.NEAREST).save('fontprev.png')
