"""속보 표지 훅 버전: 사진 크게 + 큰 글씨 한 방. 설명은 2장부터.
  python3 tools/hookcover.py <spec.json>
spec "hook": {"mode": "full"|"bottom", "crop": [x0,y0,x1,y1], "lines": [[글, 크기상한], ..], "small": "..", "credit": ".."}
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
from chartset import F, W, H, RW, RH, M, fitf, write
from breaking import Breaking, tag_bar


def fade(c, y0, y1, a0, a1):
    g = Image.new("L", (1, c.height), 0)
    for y in range(y0, c.height):
        t = min(1, (y - y0) / max(1, y1 - y0))
        g.putpixel((0, y), int(a0 + (a1 - a0) * t))
    return Image.composite(Image.new("RGB", c.size, "black"), c, g.resize(c.size))


class Hook(Breaking):
    def cover(self):
        sp = self.sp; hk = sp["hook"]
        im = Image.open(self.p(sp["photo"])).convert("RGB")
        if hk.get("crop"):
            im = im.crop(tuple(hk["crop"]))
        c = Image.new("RGB", (W, H), "black")
        if hk["mode"] == "full":          # 사진 꽉 채우고 글씨는 아래
            c.paste(im.resize((W, H), Image.LANCZOS), (0, 0))
            c = fade(c, 680, 960, 0, 232)
        else:                             # 글씨는 위, 사진은 아래 크게
            top = hk["top"]; ph = H - top
            r = ph / im.height
            im = im.resize((round(im.width * r), ph), Image.LANCZOS)
            l = max(0, min(im.width - W, round(hk["cx"] * r - W / 2)))
            c.paste(im.crop((l, 0, l + W, ph)), (0, top))
            g = Image.new("L", (1, 90))
            for y in range(90):
                g.putpixel((0, y), int(255 * (1 - y / 89)))
            c.paste(Image.new("RGB", (W, 90), "black"), (0, top), g.resize((W, 90)))
        d = ImageDraw.Draw(c)
        fonts = []
        for text, cap in hk["lines"]:
            fonts.append((text,) + tuple(fitf(d, [text], "Black", cap, W - 2 * M)))
        total = sum(int(s * 1.16) for _, _, s in fonts)
        if hk["mode"] == "full":
            y = H - 140 - total
            tag_bar(d, y - 110)
        else:
            tag_bar(d, 42)
            y = 142
        for text, f, s in fonts:
            write(d, M, y, text, f, base="#FFFFFF", dark=True); y += int(s * 1.16)
        if hk.get("small"):
            f2, _ = fitf(d, [hk["small"]], "Bold", 42, W - 2 * M)
            sy = H - 112 if hk["mode"] == "full" else y + 14
            write(d, M, sy, hk["small"], f2, base="#D9D9D9", dark=True)
        d.text((M, H - 44), hk.get("credit", "@stock_burger_king"), font=F("Bold", 24), fill="#E0E0E0")
        return c

    def reel_cover(self):                 # 피드 4:5 자르기와 똑같이 가운데에
        c = Image.new("RGB", (RW, RH), "black")
        c.paste(self.cover(), (0, (RH - H) // 2))
        return c


if __name__ == "__main__":
    Hook(sys.argv[1]).build()
