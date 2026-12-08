"""해킹 속보 릴스(한 화면 2컷) 양치기용. python3 tools/hackreel.py <jobs.json>
jobs: [{"dir":..,"firm":..,"hook":[[글,색],..],"facts":[..],"note":..,"who":..,"music":..,"logo":선택,"notice":선택}]"""
import json, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
from chartset import F
W, H, M = 1080, 1920, 80
COL = {"w": "white", "b": "#2F6BFF", "r": "#E53935"}

def base(j):
    c = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(c)
    x = M
    if j.get("logo"):
        c.paste(Image.open(j["logo"]).convert("RGB").resize((150, 150)), (M, 150)); x = M + 180
        d.rectangle((x, 175, x + 300, 245), fill="#E53935"); d.text((x + 25, 182), "BREAKING", font=F("Black", 46), fill="white")
        d.text((x, 255), j["firm"], font=F("Bold", 34), fill="#BBBBBB")
    else:
        d.rectangle((M, 170, M + 300, 240), fill="#E53935"); d.text((M + 25, 177), "BREAKING", font=F("Black", 46), fill="white")
        d.text((M, 255), j["firm"] + " 해킹", font=F("Bold", 40), fill="#BBBBBB")
    if j.get("notice"):
        n = Image.open(j["notice"]).convert("RGB").crop(tuple(j["crop"]))
        n = n.resize((W - 2 * M, round(n.height * (W - 2 * M) / n.width))); c.paste(n, (M, 980))
    else:
        d.rounded_rectangle((M, 960, W - M, 1300), 28, fill="#1C1C1C")
        y = 1000
        for t in j["facts"]:
            d.text((M + 40, y), t, font=F("Black", 54), fill="white"); y += 95
    return c, d

def hook(d, rows, y=400, size=118):
    for t, col in rows:
        f = F("Black", size)
        while d.textlength(t, font=f) > W - 2 * M: size -= 4; f = F("Black", size)
        d.text((M, y), t, font=f, fill=COL[col]); y += int(size * 1.2)

def make(j, root):
    out = os.path.join(root, j["dir"]); os.makedirs(out, exist_ok=True)
    c, d = base(j); hook(d, j["hook"])
    d.text((M, 1400), j["note"], font=F("Bold", 38), fill="#DDDDDD")
    if j.get("note2"): d.text((M, 1460), j["note2"], font=F("Bold", 38), fill="#999999")
    c.save(f"{out}/f1.png")
    c, d = base(j); hook(d, [[j["who"] + (" 친구" if j["who"].endswith("하는") else " 쓰는 친구"), "w"], ["지금 이거", "w"], ["보내주세요", "r"]], size=108)
    d.text((M, 1400), "유출 조회하고 비번 바꾸라고", font=F("Black", 64), fill="white")
    d.text((M, 1490), "댓글에 태그 or 종이비행기", font=F("Black", 64), fill="#FFD54F")
    d.text((M, H - 120), "@stock_burger_king · 출처 " + j["src"], font=F("Bold", 30), fill="#888888")
    c.save(f"{out}/f2.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "4", "-i", f"{out}/f1.png",
        "-loop", "1", "-t", "5", "-i", f"{out}/f2.png", "-i", j["music"],
        "-filter_complex", "[0][1]xfade=transition=fade:duration=0.4:offset=3.6,format=yuv420p[v];[2:a]afade=t=out:st=7.8:d=1[a]",
        "-map", "[v]", "-map", "[a]", "-t", "8.6", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
        "-movflags", "+faststart", f"{out}/reel.mp4"], check=True)
    open(f"{out}/caption.txt", "w").write(j["caption"])

if __name__ == "__main__":
    jobs = json.load(open(sys.argv[1]))
    for j in jobs: make(j, "cards"); print(j["dir"])
