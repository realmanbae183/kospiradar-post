import os, sys, subprocess
sys.path.insert(0, "tools")
from PIL import Image, ImageDraw
from chartset import F
D = os.path.dirname(os.path.abspath(__file__))
RED = "#E53935"
ROWS = [
 ("대신증권", "고객 3만8,490명 · 이름·이메일·주소"),
 ("미래에셋자산운용", "웹 시스템 무단 접근"),
 ("한양증권", "31건 · 주민번호 포함 3건"),
 ("미래에셋증권", "고객 3,800여명 계좌번호 · 임직원 3만5,255명"),
 ("삼성증권", "1만3,895명 · 계좌비밀번호·주민번호까지"),
 ("한국거래소", "공시 담당자 138명 등"),
 ("금융투자협회", "16명 정보 유출"),
 ("에프앤가이드", "해킹으로 정보 유출"),
 ("NH투자증권", "고객 2,919명 계좌번호 · 임직원 등 5,042명"),
 ("에너지인프라자산운용", "해킹 피해"),
 ("금융보안원", "보안 평가 사이트 침해"),
 ("한국예탁결제원", "개인주주 주소 유출 정황"),
]
def render(W, H, top):
    c = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(c)
    ft = F("Black", 92)
    t1, t2, t3 = "올해 털린 ", "증권가 해킹", " 목록"
    x = (W - d.textlength(t1 + t2 + t3, font=ft)) / 2
    y = top
    d.text((x, y), t1, font=ft, fill="black"); x += d.textlength(t1, font=ft)
    w2 = d.textlength(t2, font=ft)
    d.rectangle((x - 8, y + 8, x + w2 + 8, y + 118), fill=RED)
    d.text((x, y), t2, font=ft, fill="white"); x += w2
    d.text((x, y), t3, font=ft, fill="black")
    y += 175
    d.text((60, y), "10월 대신증권부터 12월 예탁결제원까지", font=F("Bold", 36), fill="#666666")
    y += 80
    fn, fd = F("Black", 44), F("Medium", 36)
    step = 88 if H > 1500 else 72
    for name, desc in ROWS:
        d.text((60, y), name, font=fn, fill=RED if name == "삼성증권" else "black")
        nx = 60 + d.textlength(name, font=fn)
        d.text((nx, y + 6), " — " + desc, font=fd, fill="#222222")
        y += step
    y += 30
    d.text((60, y), "증권사 5곳 유출만 합쳐도 10만명 육박", font=F("Black", 46), fill="black")
    d.text((60, H - 70), "@stock_burger_king · 출처: 각 사 공지, 한국경제·비즈워치·딜사이트 등 보도", font=F("Bold", 26), fill="#888888")
    return c, d
c, d = render(1080, 1350, 60); c.save(f"{D}/c01.jpg", quality=92)
c, d = render(1080, 1920, 230)
d.text((60, 1690), "주식 하는 친구 태그하고", font=F("Black", 60), fill="black")
d.text((60, 1770), "비번 바꾸라고 보내주세요", font=F("Black", 60), fill=RED)
c.save(f"{D}/reel.png")
subprocess.run(["ffmpeg","-y","-loglevel","error","-loop","1","-t","10","-i",f"{D}/reel.png","-i","assets/music/breaking/breaking2.mp3",
 "-filter_complex","[1:a]afade=t=out:st=9:d=1[a]","-map","0:v","-map","[a]","-t","10","-r","30","-pix_fmt","yuv420p",
 "-c:v","libx264","-preset","veryfast","-c:a","aac","-movflags","+faststart",f"{D}/reel.mp4"],check=True)
