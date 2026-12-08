import os, sys, subprocess
sys.path.insert(0, "tools")
from PIL import Image, ImageDraw
from chartset import F
D = os.path.dirname(os.path.abspath(__file__))
W, H, M = 1080, 1920, 80
RED, BLUE = "#E53935", "#2F6BFF"

def base():
    c = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(c)
    lg = Image.open(f"{D}/logo.png").convert("RGB").resize((150, 150))
    c.paste(lg, (M, 150))
    d.rectangle((M + 180, 175, M + 180 + 300, 245), fill=RED)
    d.text((M + 205, 182), "BREAKING", font=F("Black", 46), fill="white")
    d.text((M + 180, 255), "삼성증권 고객 안내문", font=F("Bold", 34), fill="#BBBBBB")
    n = Image.open(f"{D}/notice.jpg").convert("RGB").crop((0, 560, 837, 835))
    n = n.resize((W - 2 * M, round(275 * (W - 2 * M) / 837)))
    c.paste(n, (M, 980))
    return c, d

def lines(d, y, rows):
    for t, size, col in rows:
        d.text((M, y), t, font=F("Black", size), fill=col); y += int(size * 1.2)

# 1장: 훅
c, d = base()
lines(d, 400, [("삼성증권", 120, "white"), ("계좌비밀번호까지", 120, BLUE), ("털렸다..", 120, "white")])
d.text((M, 1400), "1만3,895명 유출 · 주민번호·카드번호·잔고 포함", font=F("Bold", 38), fill="#DDDDDD")
d.text((M, 1460), "회사 \"암호화 상태라 거래는 어렵다\"", font=F("Bold", 38), fill="#999999")
c.save(f"{D}/f1.png")
# 2장: 전송 유도
c, d = base()
lines(d, 400, [("삼성증권 쓰는 친구", 108, "white"), ("지금 이거", 108, "white"), ("보내주세요", 130, RED)])
d.text((M, 1400), "유출 조회하고 비번 바꾸라고", font=F("Black", 64), fill="white")
d.text((M, 1490), "댓글에 태그 or 종이비행기", font=F("Black", 64), fill="#FFD54F")
d.text((M, H - 120), "@stock_burger_king · 출처 삼성증권 안내문, 한국경제", font=F("Bold", 30), fill="#888888")
c.save(f"{D}/f2.png")

subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
  "-loop", "1", "-t", "4", "-i", f"{D}/f1.png", "-loop", "1", "-t", "5", "-i", f"{D}/f2.png",
  "-i", "assets/music/breaking/breaking1.mp3",
  "-filter_complex", "[0][1]xfade=transition=fade:duration=0.4:offset=3.6,format=yuv420p[v];[2:a]afade=t=out:st=7.8:d=1[a]",
  "-map", "[v]", "-map", "[a]", "-t", "8.6", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
  "-movflags", "+faststart", f"{D}/reel.mp4"], check=True)
