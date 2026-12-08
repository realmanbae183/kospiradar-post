"""해킹 속보 한 장(4:5) — 증권사 사진 + 훅 + 전송 유도. python3 tools/hackcard.py <jobs.json>"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
from chartset import F
W, H, M = 1080, 1350, 70
COL = {"w": "white", "b": "#4F86FF", "r": "#E53935"}
def fit(d, t, size, maxw):
    f = F("Black", size)
    while d.textlength(t, font=f) > maxw: size -= 3; f = F("Black", size)
    return f, size
def make(j):
    out = os.path.join("cards", j["dir"]); os.makedirs(out, exist_ok=True)
    c = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(c)
    d.rectangle((M, 50, M + 270, 112), fill="#E53935"); d.text((M + 22, 55), "BREAKING", font=F("Black", 42), fill="white")
    d.text((M + 295, 62), j["firm"] + " 해킹", font=F("Bold", 36), fill="#BBBBBB")
    y = 140; size = min(fit(d, t, 104, W - 2 * M)[1] for t, _ in j["hook"])
    for t, col in j["hook"]:
        d.text((M, y), t, font=F("Black", size), fill=COL[col]); y += int(size * 1.18)
    top, bot = y + 30, 1090
    if j.get("photo"):
        im = Image.open(j["photo"]).convert("RGB"); ph = bot - top
        r = max(W / im.width, ph / im.height); im = im.resize((round(im.width * r), round(im.height * r)))
        cx = j.get("cx", 0.5); cy = j.get("cy", 0.5)
        l = round((im.width - W) * cx); t = round((im.height - ph) * cy)
        c.paste(im.crop((l, t, l + W, t + ph)), (0, top))
    else:
        d.rounded_rectangle((M, top + 20, W - M, bot - 20), 28, fill="#1C1C1C"); yy = top + 70
        for t in j["facts"]:
            d.text((M + 40, yy), t, font=F("Black", 54), fill="white"); yy += 100
    who = j["who"] + (" 친구" if j["who"].endswith("하는") else " 쓰는 친구")
    d.text((M, 1115), who + "한테 지금 보내주세요", font=fit(d, who + "한테 지금 보내주세요", 60, W - 2 * M)[0], fill="#FFD54F")
    d.text((M, 1200), j["note"], font=fit(d, j["note"], 40, W - 2 * M)[0], fill="#DDDDDD")
    d.text((M, H - 52), "@stock_burger_king · 출처 " + j["src"], font=F("Bold", 26), fill="#888888")
    c.save(f"{out}/card.jpg", quality=93)
    open(f"{out}/caption.txt", "w").write(j["caption"])
if __name__ == "__main__":
    for j in json.load(open(sys.argv[1])): make(j); print(j["dir"])
