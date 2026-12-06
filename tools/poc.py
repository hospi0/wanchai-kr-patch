# -*- coding: utf-8 -*-
r"""완차이 커넥션 PoC (2026-12-06) — 받은 스샷 화면 일부만 한글로.
  글자 = STRDAT.TXT SJIS 평문(앞 머리에 u32 위치표, 문자열 0 끝). 같은 바이트 길이 제자리(남으면 전각 공백 0x8140).
  글꼴 = KANJI.FNT: 표 u16[10528] (색인 = SJIS − 0x8140, 0xFFFF = 없음) + 글자 12×11 1bpp 17 B(11줄×12비트 + 4비트) × 1,054.
         RAM 0x060C0000 에 통째로, 바로 뒤는 다른 데이터 → 글자 늘리기 불가(PoC). 그래서 STRDAT/WINDAT/ACDMAIN 에서 0~1번 쓰이는 한자 글자를 덮어
         그 한자 SJIS 코드를 한글 코드로 씀(표 안 바꿈).
  대사 상자 = 한 줄 25칸(12-06 실기 스샷으로 정정, 26 아님) 자동 줄바꿈 → 낱말 경계에 맞춰 공백으로 밀어 줌.
  python tools/poc.py [--write]
"""
import collections, hashlib, os, shutil, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bdf
from cdrom_ecc import recalc_sector

DISC = 'WanChai Connection (Japan) (Disc A)'
SRC = os.path.join(r'D:\hospi\My Documents\한글패치\SS\ss', DISC)
T1 = DISC + ' (Track 1).bin'
T1_MD5 = '1a64372c'
OUT = os.path.join(ROOT, 'work', 'build')
LBA = {'KANJI.FNT': (1036, 38974), 'STRDAT.TXT': (1056, 100196)}
TAB_N = 10528; GLY0 = TAB_N * 2; GSZ = 17

# (위치, 원문, 번역) — 번역은 바이트 길이 ≤ 원문, 모자라면 전각 공백으로 채움
EDITS = [
    (0x11AA, '被害者の怪我の具合と、発見者や目撃者の証言を調べて報告しろ。刑事は足で考えるもんだぞ。',
             '피해자의　부상　정도와　발견자・목격자　증언을　　조사해　보고해．형사는　발로　뛴다．'),
    (0x2466, '発見現場から２０メートル離れた地点に、車のタイヤの跡がありました。日本製のタイヤですね。',
             '현장에서　２０미터　떨어진　곳에　차　타이어　　　자국이　있었습니다．일본　타이어네요．'),
    (0x0635, 'タイヤの跡', '바퀴　자국'),
    (0x1026, 'はじめから', '처음부터'),
    (0x1031, '続きから', '이어서'),
    (0x103A, 'コンフィグ', '설정'),
    (0x078A, '記録する', '기록한다'),
    (0x0793, '呼び出す', '불러낸다'),
    (0x079C, '話す', '대화'),
    (0x0141, '本部長席', '본부장석'),   # 장소 이름표(왼쪽 위) — 12-06 하스피 요청
    (0x0377, '本部長', '본부장'),
]


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            h.update(c)
    return h.hexdigest()


def sjis_count(b):
    c = collections.Counter(); i = 0
    while i < len(b) - 1:
        x = b[i]
        if (0x81 <= x <= 0x9F or 0xE0 <= x <= 0xEF) and 0x40 <= b[i + 1] <= 0xFC and b[i + 1] != 0x7F:
            c[(x << 8) | b[i + 1]] += 1; i += 2
        else:
            i += 1
    return c


def glyph(ch, g, m):
    px = bdf.render(g[ord(ch)], m['ascent'], cell=16, shift_x=0, shift_y=-1)
    for y in range(16):
        for x in range(16):
            if px[y][x] and not (y < 11 and x < 10):
                sys.exit('⛔ %s 잉크가 원본 잉크 범위(0~10행·0~9열) 밖 (%d,%d)' % (ch, x, y))
    v = 0
    for y in range(11):
        for x in range(12):
            v = (v << 1) | px[y][x]
    return (v << 4).to_bytes(17, 'big')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    fnt = bytearray(open(os.path.join(ROOT, 'work', 'iso', 'KANJI.FNT'), 'rb').read())
    txt = bytearray(open(os.path.join(ROOT, 'work', 'iso', 'STRDAT.TXT'), 'rb').read())
    tab = struct.unpack('>%dH' % TAB_N, fnt[:GLY0])
    use = collections.Counter()
    for nm in ('STRDAT.TXT', 'WINDAT.DAT', 'ACDMAIN.BIN'):
        use.update(sjis_count(open(os.path.join(ROOT, 'work', 'iso', nm), 'rb').read()))
    onscreen = set(''.join(jp for _, jp, _ in EDITS))
    def ch_of(c):
        return bytes([c >> 8, c & 255]).decode('cp932', 'replace')
    cand = sorted((use[0x8140 + i], 0x8140 + i) for i, gi in enumerate(tab)
                  if gi != 0xFFFF and 0x889F <= 0x8140 + i < 0xA000 and 0x40 <= (0x8140 + i) & 255 <= 0xFC and (0x8140 + i) & 255 != 0x7F and use[0x8140 + i] <= 1 and ch_of(0x8140 + i) not in onscreen)
    hangul = []
    for _, _, ko in EDITS:
        for ch in ko:
            if '가' <= ch <= '힣' and ch not in hangul:
                hangul.append(ch)
    print('한글 %d자 · 덮을 수 있는 한자 글자 %d' % (len(hangul), len(cand)))
    if len(hangul) > len(cand):
        sys.exit('⛔ 글자 칸 모자람')
    g, m = bdf.load(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri9.bdf')
    cmap = {}
    for ch, (u, code) in zip(hangul, cand):
        gi = tab[code - 0x8140]
        fnt[GLY0 + gi * GSZ:GLY0 + gi * GSZ + GSZ] = glyph(ch, g, m); cmap[ch] = code
    for off, jp, ko in EDITS:
        jb = jp.encode('cp932')
        if bytes(txt[off:off + len(jb)]) != jb:
            sys.exit('⛔ 원문 불일치 %X' % off)
        kb = b''
        for ch in ko:
            if ch in cmap:
                kb += struct.pack('>H', cmap[ch])
            else:
                e = ch.encode('cp932')
                if len(e) != 2 or tab[int.from_bytes(e, 'big') - 0x8140] == 0xFFFF:
                    sys.exit('⛔ 글자 «%s» 글꼴에 없음' % ch)
                kb += e
        if len(kb) > len(jb):
            sys.exit('⛔ 넘침 %X %d > %d' % (off, len(kb), len(jb)))
        kb += '　'.encode('cp932') * ((len(jb) - len(kb)) // 2)
        assert len(kb) == len(jb)
        txt[off:off + len(kb)] = kb
    print('덮은 한자:', ' '.join('%s←%s(%d)' % (c, ch_of(cmap[c]), use[cmap[c]]) for c in hangul))
    if '--write' not in sys.argv:
        print('(검사만)'); return
    src = os.path.join(SRC, T1)
    if not md5(src).startswith(T1_MD5):
        sys.exit('⛔ 원본 md5 불일치')
    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, T1)
    shutil.copyfile(src, dst)
    ok = set()
    with open(dst, 'r+b') as fh:
        for nm, data in (('KANJI.FNT', fnt), ('STRDAT.TXT', txt)):
            lba, sz = LBA[nm]; assert sz == len(data)
            fh.seek(lba * 2352 + 16); assert fh.read(16) == open(os.path.join(ROOT, 'work', 'iso', nm), 'rb').read(16)
            for si in range((sz + 2047) // 2048):
                ok.add(lba + si)
                chunk = bytes(data[si * 2048:(si + 1) * 2048])
                fh.seek((lba + si) * 2352); sec = bytearray(fh.read(2352))
                if sec[16:16 + len(chunk)] == chunk:
                    continue
                sec[16:16 + len(chunk)] = chunk
                fh.seek((lba + si) * 2352); fh.write(recalc_sector(bytes(sec)))
    with open(src, 'rb') as a, open(dst, 'rb') as b:
        i = 0; bad = []
        while True:
            x = a.read(2352 * 512); y = b.read(2352 * 512)
            if not x:
                break
            if x != y:
                bad += [i + k for k in range(len(x) // 2352) if x[k * 2352:(k + 1) * 2352] != y[k * 2352:(k + 1) * 2352] and i + k not in ok]
            i += len(x) // 2352
        assert not bad, bad[:10]
    print('✅ 빌드 %s md5 %s' % (dst, md5(dst)))


if __name__ == '__main__':
    main()
