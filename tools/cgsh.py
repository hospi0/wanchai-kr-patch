# -*- coding: utf-8 -*-
r"""완차이 탐색(3D) 모드 글자 — CGSH.BIN (2026-12-06)
  CGSH.BIN = 장면 4개(프로그램+자료 묶음), 장면마다 0x06082100 에 실림. 디스크 A·B 같음.
  장면마다: 16×16 4bpp 글꼴(칸 4개=128 B, 코드 0x20+n → n번째 글자, 0x20=빈칸) + 대사 표(30 B 칸, 0 채움, 1바이트 코드, 00 끝).
  글꼴 VRAM 적재: 리터럴(장면 시작+0x06082100 기준) → 글꼴 시작. 표 시작도 리터럴로 참조(장면당 10~11곳).
  python tools/cgsh.py ocr   → work/cgsh/glyphs.tsv(코드→추정 글자·점수) · strings.tsv · 글자판 png
"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
BASE = 0x06082100
# (장면 시작, 끝, 글꼴 시작, 글자 수, 표 시작, 칸 수)
SEG = [(0x0, 0x2F800, 0x8698, 133, 0x2E160, 48),
       (0x2F800, 0x57800, 0x36FE0, 137, 0x56214, 51),
       (0x57800, 0x86000, 0x5FC60, 131, 0x84828, 50),
       (0x86000, 0xBD800, 0x8E168, 167, 0xBC300, 54)]
REC = 30
OUT = os.path.join(ROOT, 'work', 'cgsh')


def load():
    import disc
    return disc.read(0, 'CGSH.BIN')


def glyph(c, f, code):
    o = f + (code - 0x20) * 128
    a = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            cell = o + ((2 if y >= 8 else 0) + (1 if x >= 8 else 0)) * 32
            b = c[cell + (y % 8) * 4 + (x % 8) // 2]
            a[y][x] = 1 if ((b >> 4) if x % 2 == 0 else b & 15) else 0
    return a


def strings(c):
    out = []
    for si, (s, e, f, n, t, k) in enumerate(SEG):
        for j in range(k):
            r = c[t + j * REC:t + j * REC + REC]
            out.append((si, j, t + j * REC, bytes(r.rstrip(b'\0'))))
    return out


def ocr():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    c = load()
    cands = [chr(x) for x in range(0x3041, 0x3097)] + [chr(x) for x in range(0x30A1, 0x30FB)] + list('ー…、。・？！「」『』（）．，：～－０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ')
    for hi in range(0x88, 0xA0):
        for lo in list(range(0x40, 0x7F)) + list(range(0x80, 0xFD)):
            try:
                ch = bytes([hi, lo]).decode('cp932')
                if '一' <= ch <= '鿿': cands.append(ch)
            except UnicodeDecodeError:
                pass
    for hi in range(0xE0, 0xEB):
        for lo in list(range(0x40, 0x7F)) + list(range(0x80, 0xFD)):
            try:
                ch = bytes([hi, lo]).decode('cp932')
                if '一' <= ch <= '鿿': cands.append(ch)
            except UnicodeDecodeError:
                pass
    F = ImageFont.truetype('C:/Windows/Fonts/msgothic.ttc', 16)
    R = {}
    for ch in cands:
        im = Image.new('L', (20, 20), 0); ImageDraw.Draw(im).text((2, 2), ch, font=F, fill=255)
        R[ch] = (np.array(im) > 127).astype(np.int16)
    names = list(R); stack = np.stack([R[k] for k in names])
    rows = []
    for si, (s, e, f, n, t, k) in enumerate(SEG):
        used = set(b for _, _, _, r in [x for x in strings(c) if x[0] == si] for b in r)
        for code in range(0x21, 0x20 + n):
            g = np.array(glyph(c, f, code), np.int16)
            if not g.any():
                rows.append((si, code, '', 0, '', code in used)); continue
            best = (-1, '', '')
            for dy in range(0, 5):
                for dx in range(0, 5):
                    G = np.zeros((20, 20), np.int16); G[dy:dy + 16, dx:dx + 16] = g
                    inter = (stack & G).sum((1, 2)); uni = (stack | G).sum((1, 2))
                    sc = inter / np.maximum(uni, 1)
                    o = np.argsort(-sc)[:2]
                    if sc[o[0]] > best[0]:
                        best = (sc[o[0]], names[o[0]], names[o[1]])
            rows.append((si, code, best[1], round(float(best[0]), 2), best[2], code in used))
        print('장면', si, '끝', flush=True)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'glyphs_ocr.tsv'), 'w', encoding='utf-8', newline='\n') as fo:
        fo.write('장면\t코드\t글자\t점수\t다음후보\t쓰임\n')
        for r in rows:
            fo.write('%d\t%02X\t%s\t%.2f\t%s\t%d\n' % r)


def sheet():
    from PIL import Image, ImageDraw
    c = load()
    for si, (s, e, f, n, t, k) in enumerate(SEG):
        cols = 16; S = 3
        im = Image.new('RGB', (cols * 24 * S, ((n + cols - 1) // cols) * 30 * S), (30, 30, 30))
        d = ImageDraw.Draw(im)
        for i in range(n):
            code = 0x20 + i; x0 = (i % cols) * 24 * S; y0 = (i // cols) * 30 * S
            d.text((x0 + 2, y0), '%02X' % code, fill=(255, 200, 0))
            g = glyph(c, f, code)
            for y in range(16):
                for x in range(16):
                    if g[y][x]:
                        d.rectangle([x0 + x * S, y0 + 12 + y * S, x0 + x * S + S - 1, y0 + 12 + y * S + S - 1], fill=(255, 255, 255))
        im.save(os.path.join(OUT, 'font_%d.png' % si))


LINE = 14          # 대사 한 줄 글자 수(찍기 루프 0x06082E4E: 열 > 34 이면 줄바꿈, 대사 시작 열 8 → 14자)
FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri14.bdf'


def norm(s):
    import re
    s = s.replace("'", '’')
    return re.sub(r'([,.…!?」])\s+', r'\1', s)      # 부호 뒤 공백 지움(전프로젝트 규칙)


def wrap(s):
    """14자 넘으면 낱말 경계에서 줄을 채움(빈칸으로 줄 끝까지 채워 다음 줄로)"""
    if len(s) <= LINE:
        return s
    out = ''; col = 0
    for w in s.split(' '):
        if col and col + 1 + len(w) > LINE:
            out += ' ' * (LINE - col); col = 0
        elif col:
            out += ' '; col += 1
        out += w; col += len(w)
        while col >= LINE:
            col -= LINE
    return out


def load_tr():
    import csv
    T = {}
    for r in csv.reader(open(os.path.join(OUT, 'tr.tsv'), encoding='utf-8'), delimiter='\t'):
        if r[0] != '장면':
            T[(int(r[0]), int(r[1]))] = r[3]
    return T


def to_cells(px):
    b = bytearray(128)
    for y in range(16):
        for x in range(16):
            if px[y][x]:
                i = ((2 if y >= 8 else 0) + (1 if x >= 8 else 0)) * 32 + (y % 8) * 4 + (x % 8) // 2
                b[i] |= (0x10 if x % 2 == 0 else 0x01)
    return bytes(b)


def patch(c, log=print):
    """CGSH.BIN → 한글판(같은 크기). 장면마다 글꼴 n 칸·대사 칸(30 B) 제자리."""
    import bdf
    g, m = bdf.load(FONT)
    c = bytearray(c); T = load_tr(); bad = []
    for si, (s, e, f, n, t, k) in enumerate(SEG):
        texts = {j: wrap(norm(T[(si, j)])) for j in range(1, k)}
        chars = sorted(set(''.join(texts.values())) - {' '})
        if len(chars) > n - 1:
            sys.exit('⛔ 장면 %d 글자 %d > 글꼴 칸 %d' % (si, len(chars), n - 1))
        code = {' ': 0x20}
        for i, ch in enumerate(chars):
            code[ch] = 0x21 + i
        for i in range(n):
            gl = bytes(128)
            if 1 <= i <= len(chars):
                ch = chars[i - 1]
                if ord(ch) not in g:
                    sys.exit('⛔ 글꼴에 없는 글자 %r' % ch)
                gl = to_cells(bdf.render(g[ord(ch)], m['ascent'], cell=16, shift_x=1, shift_y=-2))
            c[f + i * 128:f + i * 128 + 128] = gl
        for j, tx in texts.items():
            b = bytes(code[ch] for ch in tx)
            if len(b) > REC - 1:
                bad.append((si, j, tx)); continue
            c[t + j * REC:t + j * REC + REC] = b.ljust(REC, b'\0')
        log('탐색 장면 %d: 글자 %d/%d · 대사 %d' % (si, len(chars), n - 1, len(texts)))
    if bad:
        sys.exit('⛔ 30 B 넘침 %r' % bad)
    return bytes(c)


def preview():
    """장면마다 원문|한글 대사를 게임처럼(16×16, 14자 줄) 찍은 그림 → work/cgsh/preview_<n>.png"""
    from PIL import Image
    o = load(); c = patch(o, log=lambda *a: None)
    for si, (s, e, f, n, t, k) in enumerate(SEG):
        def lines_of(buf):
            out = []
            for j in range(1, k):
                r = buf[t + j * REC:t + j * REC + REC].rstrip(b'\0')
                out.append([r[i:i + LINE] for i in range(0, len(r), LINE)])
            return out
        A, B = lines_of(o), lines_of(c)
        W = 16 * LINE + 16
        H = sum(16 * max(len(a), len(b)) + 6 for a, b in zip(A, B)) + 4
        im = Image.new('RGB', (W * 2 + 8, H), (40, 20, 60)); y = 2
        for a, b in zip(A, B):
            for col, (buf, lines) in enumerate(((o, a), (c, b))):
                for li, ln in enumerate(lines):
                    for i, cd in enumerate(ln):
                        gl = glyph(buf, f, cd)
                        for yy in range(16):
                            for xx in range(16):
                                if gl[yy][xx]:
                                    im.putpixel((col * (W + 8) + 8 + i * 16 + xx, y + li * 16 + yy), (255, 255, 255))
            y += 16 * max(len(a), len(b)) + 6
        im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(os.path.join(OUT, 'preview_%d.png' % si))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    {'ocr': ocr, 'sheet': sheet, 'preview': preview}[sys.argv[1]]()
