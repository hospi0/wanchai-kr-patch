# -*- coding: utf-8 -*-
r"""완차이 커넥션 정식 빌더 (2026-12-06) — work/tr/ko.tsv → 디스크 A·B 트랙 1
  글자: STRDAT.TXT 를 extract.rebuild 로 다시 조립(원본 배치·정렬 유지, 길이 바뀌면 뒤로 밂).
        파일이 커져 제자리(다음 파일 CGSH 바로 앞)에 못 들어감 → 트랙 끝 빈 섹터의 «고정 자리»로 옮기고 루트 디렉터리 기록(LBA·크기)만 고침.
        RAM 0x060D0000 적재(함수 0x06017158, 크기 제한 없음) — 뒤 0x060E8764~0x060FFCA8 는 9개 스테이트 전부 0, 실행 파일·RAM 참조 없음
        (0x060FFxxx = 스택·SGL) → 끝 한도 RAM_END 로 검사.
  글꼴: KANJI.FNT 표(SJIS−0x8140 → 글자 번호)는 그대로, 가나·한자 글자 칸에 한글(갈무리9, 원본 잉크 0~10행·0~9열)을 덮고 그 SJIS 코드를 한글 코드로 씀.
        쉼표 «,» 도 같은 방법(한국식 쉼표 그림, 하스피 12-06). 기호·숫자·로마자 칸은 남김(세이브 칸 «＃０１» 등).
  글 다듬기: 반각→전각(! ? & # - 숫자 A~X . · 공백) · 부호 뒤 공백 지움 · 대사 상자 한 줄 25칸 — 낱말이 줄 끝에 걸리면 전각 공백으로 다음 줄로 밂
        (줄 머리 공백 없음) · «－－안내－－» 와 번역에 둔 공백 두 칸 이상은 «새 줄» 표시로 보고 다시 계산.
  python tools/build.py [--write]   (--write = work/build/<디스크>/… 트랙 1 만들기)
"""
import collections, hashlib, json, os, re, shutil, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bdf, disc, extract
from cdrom_ecc import recalc_sector

TAB_N = 10528; GLY0 = TAB_N * 2; GSZ = 17
W = 25
STR_BASE = 0x060D0000; RAM_END = 0x060F8000
NEW_LBA = [229280, 230824]            # 트랙 끝 빈 섹터(디스크 A 마지막 파일 끝 229273, B 230816) — 빌드마다 고정
MD5 = ['1a64372c44a5b4d79bc2ca23301e3d9e', 'f0419141df1495a05ae063957fc1f919']
OUT = os.path.join(ROOT, 'work', 'build')
HALF = {c: chr(ord(c) + 0xFEE0) for c in '!?&#-0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'}
HALF.update({'.': '．', '·': '・', ' ': '　', ',': ','})
PUNCT = '、。，．！？」』…・,'
SP = '　'


def load_ko():
    rows = []
    for r in open(os.path.join(ROOT, 'work', 'tr', 'ko.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if r:
            n, pos, jp, ko = r.split('\t')
            rows.append((n, pos, jp, ko))
    return rows


def normalize(ko):
    # 말줄임 «...» → 한 칸 «…»(마침표 셋을 그린 새 글자 칸) — ．·・ 로 찍으면 칸마다 벌어짐(하스피 스샷 12-06 두 번)
    ko = re.sub(r'\.{2,}', lambda m: '…' * max(1, round(len(m.group()) / 3)), ko)
    s = ''.join(HALF.get(c, c) for c in ko)
    s = re.sub('([' + re.escape(PUNCT) + '])' + SP + '(?=[^' + SP + '－])', r'\1', s)   # 부호 뒤 공백(새 줄 표시 공백 둘 이상·안내 앞은 아래서)
    return s


def wrap(s):
    """25칸 낱말 줄 나눔. 반환 = 공백 채운 글"""
    if len(s) <= W:
        return s
    # 새 줄 표시: 공백 둘 이상 / 안내(－－) 앞 공백 / 안내 닫힘 뒤 공백
    s = re.sub(SP + '*(－{2,}[^－]+－{2,})' + SP + '*', lambda m: '\n' + m.group(1) + '\n', s)
    s = re.sub(SP + '{2,}', '\n', s)
    s = re.sub('(?<!\n)' + SP + '*(－{2,}[^－\n]+－*)$', lambda m: '\n' + m.group(1), s)   # 끝 안내(닫힘 없음 — 19:001)
    out = ''; col = 0
    for para in s.strip('\n').split('\n'):
        if col:
            out += SP * (W - col); col = 0
        for k, word in enumerate(para.split(SP)):
            if not word:
                continue
            if col and col + 1 + len(word) > W:
                out += SP * (W - col); col = 0
            elif col:
                out += SP; col += 1
            out += word; col = (col + len(word))
            while col > W:
                col -= W
            if col == W:
                col = 0
    return out


def glyph(ch, g, m):
    if ch == '…':       # 한 칸에 마침표 셋(마침표와 같은 높이 9행, x 1·4·7) — 하스피 12-06 «・・・» 거절
        px = [[1 if (y == 9 and x in (1, 4, 7)) else 0 for x in range(16)] for y in range(16)]
    else:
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


def build_data(log=print):
    rows = load_ko()
    idx = {x['pos']: x['off'] for x in json.load(open(os.path.join(ROOT, 'work', 'extract', 'index.json'), encoding='utf-8'))}
    fnt = bytearray(disc.read(0, 'KANJI.FNT')); assert fnt == disc.read(1, 'KANJI.FNT')
    d = disc.read(0, 'STRDAT.TXT')
    tab = struct.unpack('>%dH' % TAB_N, fnt[:GLY0])
    texts = {}; final = {}
    for n, pos, jp, ko in rows:
        t = wrap(normalize(ko))
        final[n] = t
    need = []
    for t in final.values():
        for ch in t:
            if ('가' <= ch <= '힣' or ch in ',…') and ch not in need:
                need.append(ch)
    need.sort(key=lambda c: (c in ',…', c))
    # 덮을 칸: 가나·한자(SJIS 0x829F~) 중 글꼴 있는 코드 — 남길 것: 기호·숫자·로마자·ー 등(0x829F 미만)과 번역에 남은 글자
    keep = set(c for t in final.values() for c in t if not ('가' <= c <= '힣' or c in ',…'))
    cand = []
    for i, gi in enumerate(tab):
        code = 0x8140 + i
        if gi >= 1054 or code < 0x829F:
            continue
        try:
            ch = bytes([code >> 8, code & 255]).decode('cp932')
        except UnicodeDecodeError:
            continue
        if ch in keep or ch == 'ー':
            continue
        cand.append(code)
    used_gi = collections.Counter(tab[c - 0x8140] for c in cand)
    cand = [c for c in cand if used_gi[tab[c - 0x8140]] == 1]       # 글자 칸을 한 코드만 쓰는 것
    if len(need) > len(cand):
        sys.exit('⛔ 글자 칸 모자람 %d > %d' % (len(need), len(cand)))
    g, m = bdf.load(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri9.bdf')
    cmap = {}
    for ch, code in zip(need, cand):
        gi = tab[code - 0x8140]
        fnt[GLY0 + gi * GSZ:GLY0 + gi * GSZ + GSZ] = glyph(ch, g, m); cmap[ch] = code
    bad = collections.Counter()
    for n, pos, jp, ko in rows:
        t = final[n]; b = bytearray()
        for ch in t:
            if ch in cmap:
                b += struct.pack('>H', cmap[ch])
            else:
                try:
                    e = ch.encode('cp932')
                except UnicodeEncodeError:
                    bad[ch] += 1; continue
                if len(e) != 2 or tab[int.from_bytes(e, 'big') - 0x8140] >= 1054:
                    bad[ch] += 1; continue
                b += e
        off = idx[pos]
        e0 = d.find(b'\0', off)
        assert d[off:e0].decode('cp932') == jp, (n, pos)
        texts[off] = bytes(b)
    if bad:
        sys.exit('⛔ 글꼴에 없는 글자: %s' % dict(bad))
    new = extract.rebuild(d, texts)
    # 다시 읽기 검산: 모든 칸 → 기대 바이트
    top, tables, starts = extract.parse(new)
    assert len(tables) == len(extract.parse(d)[1])
    for (ti, L, sl), (ti0, L0, sl0) in zip(tables, extract.parse(d)[1]):
        for v, v0 in zip(sl, sl0):
            e = new.find(b'\0', v)
            assert new[v:e] == texts.get(v0, d[v0:d.find(b'\0', v0)]), (ti, hex(v0))
    end = STR_BASE + len(new)
    log('한글 %d자(+쉼표) · 덮을 수 있는 칸 %d · STRDAT %d → %d B · RAM 끝 0x%08X (한도 0x%08X) · 가장 긴 줄 %d칸' % (
        len(need) - (',' in need), len(cand), len(d), len(new), end, RAM_END, max(len(t) for t in final.values())))
    if end > RAM_END:
        sys.exit('⛔ RAM 넘침')
    return bytes(fnt), new, final, cmap


RUN0, RUN1 = 0x06038C32, 0x06048225        # 빈틈없이 붙은 압축 그림 묶음(06038C32 … 06047DEC 끝) — 다시 배치. 로고 06048225(256×142)는 제자리(속에 0x06050002 리터럴)
MOVE_IN = []                               # 커진 그림 옮겨 넣기(지금 없음 — 다시 보기는 «다시 볼까요?»로 원본 크기 안)


def patch_acdmain(d, log=print):
    """그림 글자 한글판(gfxkr) 넣기. 묶음 안 그림은 순서대로 다시 깔고 그림 주소 리터럴(그림마다 하나뿐)을 고친다."""
    import gfxkr, wcgfx
    B = 0x06010000
    m = bytearray(d)
    _, new = gfxkr.build_all(save=False)
    lst = [l.split('\t') for l in open(os.path.join(ROOT, 'work', 'gfx', 'list.tsv'), encoding='utf-8').read().split('\n')[1:] if l]
    info = {int(r[1], 16): (int(r[2]) // 8, int(r[3]), int(r[6])) for r in lst}

    def orig_bytes(a):
        w8, h, r4 = info[a]
        if r4 == 0:
            return d[a - B:a - B + w8 * 8 * h * 2]
        return d[a - B:a - B + (wcgfx.decode(d[a - B:], w8, h, 1)[1] + 7) // 8]

    def lit(a):
        hits = [k for k in range(0, len(d) - 3, 2) if struct.unpack_from('>I', d, k)[0] == a]
        assert len(hits) == 1, ('그림 주소 리터럴', hex(a), hits)
        return hits[0]
    moved = 0
    # 묶음 밖: 제자리(작거나 같아야)
    for a, (e, ol, w8, h) in new.items():
        if RUN0 <= a < RUN1 or a in MOVE_IN:
            continue
        o = orig_bytes(a)
        assert len(e) <= len(o), (hex(a), len(e), len(o))
        m[a - B:a - B + len(e)] = e
    # 묶음: 원래 순서대로 다시 깔기
    run = sorted(a for a in info if RUN0 <= a < RUN1)
    p = RUN0
    assert run[0] == RUN0
    for a in run + MOVE_IN:
        e = new[a][0] if a in new else orig_bytes(a)
        if a in run:
            assert a == RUN0 or True
        if p != a:
            k = lit(a); struct.pack_into('>I', m, k, p); moved += 1
        m[p - B:p - B + len(e)] = e
        p += len(e)
    assert p <= RUN1, ('묶음 넘침', hex(p), hex(RUN1))
    m[p - B:RUN1 - B] = bytes(RUN1 - p)
    # 검산: 고친 리터럴로 다시 풀면 한글판
    for a, (e, ol, w8, h) in new.items():
        if info[a][2] == 0:
            continue
        k = lit(a); na = struct.unpack_from('>I', m, k)[0]
        assert wcgfx.decode(bytes(m[na - B:]), w8, h, 1)[0] == wcgfx.decode(e, w8, h, 1)[0], hex(a)
    # 검산 2: 안 바꾼 그림(로고 등)도 전부 원본 그대로 풀림
    for a, (w8, h, r4) in info.items():
        if a in new or r4 == 0:
            continue
        hits = [k for k in range(0, len(d) - 3, 2) if struct.unpack_from('>I', d, k)[0] == a]
        k = hits[0]; assert len(set(struct.unpack_from('>I', m, q)[0] for q in hits)) == 1; na = struct.unpack_from('>I', m, k)[0]
        assert wcgfx.decode(bytes(m[na - B:]), w8, h, 1)[0] == wcgfx.decode(d[a - B:], w8, h, 1)[0], ('안 바꾼 그림 깨짐', hex(a))
    log('그림 글자 %d장 · 묶음 다시 배치(옮긴 그림 %d, 남는 %d B)' % (len(new), moved, RUN1 - p))
    return bytes(m)


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            h.update(c)
    return h.hexdigest()


def write_disc(n, fnt, txt, log=print):
    acd = patch_acdmain(disc.read(n, 'ACDMAIN.BIN'), log)
    import cgsh
    cg0 = disc.read(n, 'CGSH.BIN'); cg = cgsh.patch(cg0, log)
    assert len(cg) == len(cg0)
    import winmenu
    win, nwin, bad = winmenu.patch(disc.read(n, 'WINDAT.DAT'), txt, log)
    assert not bad, ('메뉴 상자 자리 넘침', bad)
    log('WINDAT 메뉴 폭 %d곳 넓힘' % nwin)
    src = disc.bin_path(n)
    if md5(src) != MD5[n]:
        sys.exit('⛔ 원본 md5 불일치 %d' % n)
    od = os.path.join(OUT, disc.DIRS[n]); os.makedirs(od, exist_ok=True)
    dst = os.path.join(od, disc.T1[n])
    shutil.copyfile(src, dst)
    fs = disc.files(n); tot = os.path.getsize(src) // 2352
    last = max(l + (s + 2047) // 2048 for nm, (l, s) in fs.items() if l < tot)
    nl = NEW_LBA[n]; ns = (len(txt) + 2047) // 2048
    assert nl >= last and nl + ns <= tot, (nl, last, ns, tot)
    touched = set()

    def put(fh, lba, data):
        for si in range((len(data) + 2047) // 2048):
            chunk = bytes(data[si * 2048:(si + 1) * 2048]).ljust(2048, b'\0') if si * 2048 + 2048 > len(data) else bytes(data[si * 2048:(si + 1) * 2048])
            fh.seek((lba + si) * 2352); sec = bytearray(fh.read(2352))
            if si * 2048 + 2048 > len(data):        # 마지막 섹터: 파일 뒤 원래 바이트 유지
                k = len(data) - si * 2048
                chunk = bytes(data[si * 2048:]) + bytes(sec[16 + k:16 + 2048])
            if sec[16:16 + 2048] != chunk:
                sec[16:16 + 2048] = chunk
                # 섹터 머리(동기·주소·모드) 없는 빈 섹터면 만들어 줌
                if sec[:12] != b'\x00' + b'\xff' * 10 + b'\x00':
                    sys.exit('⛔ 섹터 머리 없음 %d' % (lba + si))
                fh.seek((lba + si) * 2352); fh.write(recalc_sector(bytes(sec)))
            touched.add(lba + si)
    with open(dst, 'r+b') as fh:
        lba, sz = fs['KANJI.FNT']; assert sz == len(fnt)
        put(fh, lba, fnt)
        lba, sz = fs['ACDMAIN.BIN']; assert sz == len(acd)
        put(fh, lba, acd)
        lba, sz = fs['WINDAT.DAT']; assert sz == len(win)
        put(fh, lba, win)
        lba, sz = fs['CGSH.BIN']; assert sz == len(cg)
        put(fh, lba, cg)                                   # 탐색(3D) 모드 글꼴·대사(tools/cgsh.py)
        # 동영상 자막(tools/moviesub.py → work/kr/<이름>.CPK, 원본 크기 0 채움) — 그 디스크에 있는 것만 제자리
        movs = {}
        for nm in sorted(fs):
            mp = os.path.join(ROOT, 'work', 'kr', nm)
            if nm.endswith('.CPK') and os.path.exists(mp) and '--nomovie' not in sys.argv:
                mv = open(mp, 'rb').read(); lba, sz = fs[nm]
                assert len(mv) == sz, ('동영상 크기', nm, len(mv), sz)
                put(fh, lba, mv); movs[nm] = mv
        log('동영상 자막 %d편: %s' % (len(movs), ' '.join(sorted(movs))))
        put(fh, nl, txt)
        # 루트 디렉터리 기록 고침
        pvd = disc.rd(fh, 16, 2048)
        root, rs = struct.unpack_from('<I', pvd, 158)[0], struct.unpack_from('<I', pvd, 166)[0]
        dd = bytearray(disc.rd(fh, root, rs)); p = 0; hit = 0
        while p < len(dd):
            L = dd[p]
            if L == 0:
                p = (p // 2048 + 1) * 2048; continue
            if dd[p + 33:p + 33 + dd[p + 32]].split(b';')[0] == b'STRDAT.TXT':
                struct.pack_into('<I', dd, p + 2, nl); struct.pack_into('>I', dd, p + 6, nl)
                struct.pack_into('<I', dd, p + 10, len(txt)); struct.pack_into('>I', dd, p + 14, len(txt)); hit += 1
            p += L
        assert hit == 1
        put(fh, root, dd)
    # 검산: 새 디스크에서 다시 읽기 + 손댄 섹터 밖 바이트 원본과 같음
    old_bin = disc.bin_path
    disc.bin_path = lambda k: dst
    try:
        assert disc.read(n, 'STRDAT.TXT') == txt and disc.read(n, 'KANJI.FNT') == fnt and disc.read(n, 'ACDMAIN.BIN') == acd and disc.read(n, 'WINDAT.DAT') == win and disc.read(n, 'CGSH.BIN') == cg and all(disc.read(n, k) == v for k, v in movs.items())
        assert disc.files(n)['STRDAT.TXT'] == (nl, len(txt))
    finally:
        disc.bin_path = old_bin
    with open(src, 'rb') as a, open(dst, 'rb') as b:
        i = 0; bad = []
        while True:
            x = a.read(2352 * 512); y = b.read(2352 * 512)
            if not x:
                break
            if x != y:
                bad += [i + k for k in range(len(x) // 2352) if x[k * 2352:(k + 1) * 2352] != y[k * 2352:(k + 1) * 2352] and i + k not in touched]
            i += len(x) // 2352
        assert not bad, bad[:10]
    h = md5(dst)
    log('✅ 디스크 %s → %s md5 %s (STRDAT LBA %d·%d섹터)' % ('AB'[n], dst, h, nl, ns))
    return dst, h


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    fnt, txt, final, cmap = build_data()
    os.makedirs(os.path.join(ROOT, 'work', 'build'), exist_ok=True)
    with open(os.path.join(ROOT, 'work', 'build', 'final.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for n, t in final.items():
            f.write('%s\t%s\n' % (n, t))
    import winmenu
    for n in (0, 1):
        patch_acdmain(disc.read(n, 'ACDMAIN.BIN'))
        _, k, bad = winmenu.patch(disc.read(n, 'WINDAT.DAT'), txt)
        assert not bad, ('메뉴 상자 자리 넘침', bad)
        print('WINDAT 메뉴 폭 %d곳 넓힘' % k)
        import cgsh
        cgsh.patch(disc.read(n, 'CGSH.BIN'))
    if '--write' not in sys.argv:
        print('(검사만)'); return
    for n in (0, 1):
        write_disc(n, fnt, txt)


if __name__ == '__main__':
    main()
