"""버거대왕 통합 차트 릴스 — 코스피·삼전·하닉 내일 예상만 한 편에 (2026-12-02 지훈 님 결정).

  python3 tools/chartreel.py <날짜 YYYY-MM-DD> [표지 종목 kospi|samsung|hynix]
    → cards/<날짜>-chartreel/ 에 reel.mp4(릴스) + c01~c05.jpg(카드뉴스: 표지·코스피·삼전·하닉·마무리)
      caption.txt 는 따로 쓴다. 올리기는 chartpost.yml(dir=cards/<날짜>-chartreel) 한 번.

재료는 그날 세 종목 세트 폴더(cards/<날짜>-<종목>-set/)의 spec.json, tomorrow.png, cover.png 를 그대로 쓴다.
목차·어제 예상 채점·보조지표는 넣지 않는다. 흐름:
  표지(사진 통째 + 흰 큰 글씨) → 종목마다 [이름+등락률 숫자 올라감 → 한 줄 질문 → 내일 차트가 왼쪽부터 그려짐
  → 지지·저항 숫자가 아래에서 올라옴] → 다음 종목은 옆으로 밀려 들어옴 → 검은 화면 로고
색: 기본 검정, 좋은 신호 빨강, 나쁜 신호 파랑.
"""
import json, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from chartset import F, spans, write, fitf, num, INK, RED, BLUE, M  # noqa: E402

RW, RH, FPS = 1080, 1920, 30
ORDER = ["kospi", "samsung", "hynix"]
COVER_T, SEG_T, SLIDE_T, END_T = 2.2, 6.4, 0.35, 2.0


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def prog(t, a, d):
    return ease((t - a) / d)


def title_parts(title):
    m = re.match(r"(.*?)\s*\{([rb]):([+-]?)([\d.]+)%\}", title)
    name, col, sign, val = m.group(1), m.group(2), m.group(3), float(m.group(4))
    return name, (RED if col == "r" else BLUE), sign, val


NAMECOL = {"kospi": "#FF8A00", "samsung": "#2F6FED", "hynix": "#E5383B"}   # 표지에서 종목 이름 색
KW = {"kospi": "11b-kospi", "samsung": "12b-samsung", "hynix": "13b-hynix"}


def level_why(date, key, price):
    """키움 내일 예상 글(kiwoom/<날짜>/1Xb-종목.md)의 '5,352 - 오늘 저가, 피봇 1차 지지' 줄에서 이유를 가져온다."""
    p = os.path.join(ROOT, "kiwoom", date, KW[key] + ".md")
    if not os.path.exists(p):
        return ""
    want = f"{price:,.0f}"
    for line in open(p, encoding="utf-8"):
        m = re.match(r"\s*([\d,]+)\s*-\s*(.+)", line)
        if m and m.group(1) == want:
            return m.group(2).strip()
    return ""


class Seg:
    def __init__(self, d, key, date):
        self.sp = json.load(open(os.path.join(d, "spec.json"), encoding="utf-8"))
        self.dir = d
        self.key = key
        self.name, self.col, self.sign, self.val = title_parts(self.sp["title"])
        self.why = [self.sp.get("support_why") or level_why(date, key, self.sp["support"][0]),
                    self.sp.get("resist_why") or level_why(date, key, self.sp["resist"][0])]
        im = Image.open(os.path.join(d, self.sp.get("tomorrow_img", "tomorrow.png"))).convert("RGB")
        im = im.crop((0, int(im.height * 0.06), im.width, im.height))      # 맨 위 여백만 조금
        bw = RW - 2 * 70
        r = bw / im.width
        im = im.resize((bw, round(im.height * r)), Image.LANCZOS)
        if im.height > 940:
            r = 940 / im.height
            im = im.resize((round(im.width * r), 940), Image.LANCZOS)
        self.chart = im

    def frame(self, t):
        sp = self.sp
        c = Image.new("RGB", (RW, RH), "white")
        d = ImageDraw.Draw(c)
        # 1. 종목 이름 (밀려 들어옴, 등락률은 넣지 않음)
        p = prog(t, 0.0, 0.6)
        d.text((M - (1 - p) * 300, 150), self.name, font=F("Black", 150), fill=INK)
        # 2. 한 줄 질문
        p2 = prog(t, 0.45, 0.5)
        if p2 > 0:
            hk = Image.new("RGBA", (RW, 120), (255, 255, 255, 0))
            hd = ImageDraw.Draw(hk)
            write(hd, M, 0, sp["hook"], F("Black", 84))
            a = hk.getchannel("A").point(lambda q: int(q * p2))
            hk.putalpha(a)
            c.paste(hk, (0, int(350 + (1 - p2) * 40)), hk)
        # 3. 내일 차트가 왼쪽부터 그려짐
        p3 = prog(t, 0.8, 1.6)
        cx, cy = (RW - self.chart.width) // 2, 500
        if p3 > 0:
            w = max(1, int(self.chart.width * p3))
            c.paste(self.chart.crop((0, 0, w, self.chart.height)), (cx, cy))
            d.rounded_rectangle((cx - 2, cy - 2, cx + self.chart.width + 2, cy + self.chart.height + 2), radius=24,
                                outline="#E6E6E6", width=3)
        # 4. 지지·저항 + 무슨 선인지 한 줄 (아래에서 올라옴)
        base = cy + self.chart.height + 60
        fL, fW = F("Black", 96), F("Bold", 40)
        for k, (lab, colr, val, st) in enumerate([("지지", RED, sp["support"][0], 2.5), ("저항", BLUE, sp["resist"][0], 2.8)]):
            q = prog(t, st, 0.55)
            if q <= 0:
                continue
            lay = Image.new("RGBA", (RW, 170), (255, 255, 255, 0))
            ld = ImageDraw.Draw(lay)
            levels_line(ld, lab, colr, num(val), self.why[k], fL, fW, RW)
            lay.putalpha(lay.getchannel("A").point(lambda v_: int(v_ * q)))
            c.paste(lay, (0, int(base + k * 175 + (1 - q) * 60)), lay)
        return c


def levels_line(d, lab, colr, n, why, fL, fW, width):
    """'지지 5,352' 크게, 그 아래 회색으로 무슨 선인지."""
    txt = f"{lab} {n}"
    x = (width - d.textlength(txt, font=fL)) / 2
    d.text((x, 0), lab, font=fL, fill=colr)
    d.text((x + d.textlength(lab + " ", font=fL), 0), n, font=fL, fill=INK)
    if why:
        while d.textlength(why, font=fW) > width - 2 * M and fW.size > 26:
            fW = F("Bold", fW.size - 2)
        d.text(((width - d.textlength(why, font=fW)) / 2, fL.size + 14), why, font=fW, fill="#6B6B6B")


def cover(seg_dir, names):
    im = Image.open(os.path.join(seg_dir, "cover.png")).convert("RGB")
    r = max(RW / im.width, RH / im.height)
    bg = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    l, t = (bg.width - RW) // 2, (bg.height - RH) // 2
    bg = bg.crop((l, t, l + RW, t + RH)).filter(ImageFilter.GaussianBlur(40))
    c = Image.composite(Image.new("RGB", (RW, RH), "black"), bg, Image.new("L", (RW, RH), 150))
    top, bot = 700, RH - 140
    r = min(RW / im.width, (bot - top) / im.height)                       # 사진은 자르지 않고 통째로
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    c.paste(im, ((RW - im.width) // 2, top + (bot - top - im.height) // 2))
    return c


def cover_frame(base, segs, t):
    c = base.copy()
    d = ImageDraw.Draw(c)
    p = prog(t, 0.0, 0.5)
    f1 = F("Black", 130)
    nxt = segs[0].sp.get("next", "내일")
    y = 200 + (1 - p) * 40
    d.text((M, y), f"{nxt} 차트 미리보기", font=f1 if d.textlength(f"{nxt} 차트 미리보기", font=f1) < RW - 2 * M else F("Black", 112), fill="#FFFFFF")
    f2 = F("Black", 120)
    x = M
    for k, s_ in enumerate(segs):                       # 코스피 · 삼전 · 하닉 이 하나씩 톡톡
        q = prog(t, 0.35 + k * 0.2, 0.3)
        if q <= 0:
            break
        lay = Image.new("RGBA", (RW, 160), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((0, 0), s_.name, font=f2, fill=NAMECOL[s_.key])
        lay.putalpha(lay.getchannel("A").point(lambda v_: int(v_ * q)))
        c.paste(lay, (int(x), int(380 + (1 - q) * 30)), lay)
        x += d.textlength(s_.name, font=f2) + 50
    return c


def end_frame(logo, t):
    c = Image.new("RGB", (RW, RH), "black")
    q = prog(t, 0.0, 0.5)
    lg = logo.copy()
    lg.putalpha(lg.getchannel("A").point(lambda v_: int(v_ * q)))
    c.paste(lg, ((RW - lg.width) // 2, (RH - lg.height) // 2), lg)
    return c


CW, CH = 1080, 1350


def card_cover(seg_dir, segs):
    """카드 1장: '내일 차트 미리보기' + 코스피·삼전·하닉 크게(색 다르게) + 사진(자르지 않고 통째로)."""
    c = Image.new("RGB", (CW, CH), "white"); d = ImageDraw.Draw(c)
    nxt = segs[0].sp.get("next", "내일")
    d.text((M, 80), f"{nxt} 차트 미리보기", font=F("Black", 100), fill=INK)
    f2 = F("Black", 118)
    x = M
    for s_ in segs:
        d.text((x, 215), s_.name, font=f2, fill=NAMECOL[s_.key])
        x += d.textlength(s_.name, font=f2) + 48
    im = Image.open(os.path.join(seg_dir, "cover.png")).convert("RGB")
    x0, y0, x1, y1 = M, 410, CW - M, CH - 70
    r = min((x1 - x0) / im.width, (y1 - y0) / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=40, fill=255)
    c.paste(im, ((x0 + x1 - im.width) // 2, y0 + (y1 - y0 - im.height) // 2), m)
    return c


def card_seg(s):
    """종목 한 장: 이름 / 질문 한 줄 / 내일 차트 / 지지·저항 + 무슨 선인지."""
    sp = s.sp
    c = Image.new("RGB", (CW, CH), "white"); d = ImageDraw.Draw(c)
    d.text((M, 60), s.name, font=F("Black", 104), fill=INK)
    write(d, M, 195, sp["hook"], F("Black", 58))
    ch = s.chart.copy()
    ch.thumbnail((CW - 2 * M, 690), Image.LANCZOS)
    cx, cy = (CW - ch.width) // 2, 290
    c.paste(ch, (cx, cy))
    d.rounded_rectangle((cx - 2, cy - 2, cx + ch.width + 2, cy + ch.height + 2), radius=22, outline="#E6E6E6", width=3)
    y = cy + ch.height + 30
    for k, (lab, colr, val) in enumerate([("지지", RED, sp["support"][0]), ("저항", BLUE, sp["resist"][0])]):
        lay = Image.new("RGB", (CW, 150), "white")
        levels_line(ImageDraw.Draw(lay), lab, colr, num(val), s.why[k], F("Black", 76), F("Bold", 34), CW)
        c.paste(lay, (0, y + k * 150))
    return c


def card_end(nxt="내일"):
    from cardnews import character
    c = Image.new("RGB", (CW, CH), "white"); d = ImageDraw.Draw(c)
    write(d, CW / 2, 120, f"{nxt} 이 선에서", F("Black", 110), align="center")
    write(d, CW / 2, 260, "어떻게 움직일지", F("Black", 110), align="center")
    write(d, CW / 2, 430, "팔로우하고 매일 장 마감 뒤 받아보기", F("Bold", 44), align="center", base="#6B6B6B")
    im = character("bd25_팔로우부탁", 680, cut_bg=True)
    c.paste(im, ((CW - im.width) // 2, CH - im.height - 90), im)
    t = "개인 기록이며 매수·매도 권유가 아닙니다. 투자 판단과 책임은 본인에게 있습니다."
    ff = F("Regular", 22)
    d.text(((CW - d.textlength(t, font=ff)) / 2, CH - 52), t, font=ff, fill="#A3A3A3")
    return c


def main():
    date = sys.argv[1]
    cov = sys.argv[2] if len(sys.argv) > 2 else "kospi"
    dirs = {k: os.path.join(ROOT, "cards", f"{date}-{k}-set") for k in ORDER}
    have = [k for k in ORDER if os.path.exists(os.path.join(dirs[k], "spec.json"))]
    if len(have) < 3:
        print("빠진 종목:", [k for k in ORDER if k not in have])
    segs = [Seg(dirs[k], k, date) for k in have]
    out = os.path.join(ROOT, "cards", f"{date}-chartreel")
    os.makedirs(out, exist_ok=True)
    cards = [card_cover(dirs[cov if cov in have else have[0]], segs)] + [card_seg(x) for x in segs] + [card_end(segs[0].sp.get("next", "내일"))]
    for i, im in enumerate(cards, 1):
        im.save(os.path.join(out, f"c{i:02d}.jpg"), quality=93)
    cbase = cover(dirs[cov if cov in have else have[0]], [s.name for s in segs])
    logo = Image.open(os.path.join(ROOT, "assets", "end_logo.png")).convert("RGBA")
    logo.thumbnail((520, 1100))
    total = COVER_T + SEG_T * len(segs) + END_T
    music = os.path.join(ROOT, "assets", "music", "chart", "kospi3.mp3")
    tmp = tempfile.mkdtemp()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}",
                           "-r", str(FPS), "-i", "-", "-i", music, "-filter_complex",
                           f"[1:a]atrim=0:{total},afade=t=out:st={total - 1.8}:d=1.8[a]", "-map", "0:v", "-map", "[a]",
                           "-t", f"{total}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", os.path.join(out, "reel.mp4")],
                          stdin=subprocess.PIPE)
    n = int(round(total * FPS))
    checks = {}
    for i in range(n):
        t = i / FPS
        if t < COVER_T:
            fr = cover_frame(cbase, segs, t)
            if t + SLIDE_T > COVER_T:                    # 표지 → 첫 종목 밀어내기
                q = ease((t - (COVER_T - SLIDE_T)) / SLIDE_T)
                nx = segs[0].frame(0)
                comp = Image.new("RGB", (RW, RH))
                comp.paste(fr, (int(-RW * q), 0)); comp.paste(nx, (int(RW * (1 - q)), 0)); fr = comp
        elif t < COVER_T + SEG_T * len(segs):
            k = int((t - COVER_T) // SEG_T)
            lt = t - COVER_T - k * SEG_T
            fr = segs[k].frame(lt)
            if lt > SEG_T - SLIDE_T:                      # 다음 종목(또는 로고)이 옆에서 밀려 들어옴
                q = ease((lt - (SEG_T - SLIDE_T)) / SLIDE_T)
                nx = segs[k + 1].frame(0) if k + 1 < len(segs) else end_frame(logo, 0)
                comp = Image.new("RGB", (RW, RH))
                comp.paste(fr, (int(-RW * q), 0)); comp.paste(nx, (int(RW * (1 - q)), 0)); fr = comp
            if abs(lt - 4.5) < 0.5 / FPS:
                checks[f"seg{k}"] = fr
        else:
            fr = end_frame(logo, t - COVER_T - SEG_T * len(segs))
        if abs(t - 1.6) < 0.5 / FPS:
            checks["cover"] = fr
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    s = Image.new("RGB", (360 * len(checks) + 10 * (len(checks) + 1), 660), "#DDD")
    for i, (k, im) in enumerate(checks.items()):
        s.paste(im.resize((360, 640)), (10 + i * 370, 10))
    s.save(os.path.join(tmp, "sheet.jpg"), quality=85)
    cs = Image.new("RGB", (324 * len(cards) + 10 * (len(cards) + 1), 425), "#DDD")
    for i, im in enumerate(cards):
        cs.paste(im.resize((324, 405)), (10 + i * 334, 10))
    cs.save(os.path.join(tmp, "cards.jpg"), quality=85)
    print(out, f"{total:.1f}s", tmp)


if __name__ == "__main__":
    main()
