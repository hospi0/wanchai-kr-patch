# -*- coding: utf-8 -*-
r"""완차이 번역 TSV 전수 검사 (2026-12-06) — my files/번역/wanchai_*.tsv ↔ my files/tsv(원문)
  결과: work/review/qa_<항목>.tsv + 요약 출력.
  항목: 정렬 · 빈번역 · 글꼴밖(반각→전각 바꾼 뒤에도 글꼴에 없는 글자) · 부호뒤공백 · 남은원문 · 괄호한자 · 토큰(「」『』 개수) ·
        이름(01 표 인물 이름이 들어간 줄에 한글 이름이 그대로 있는지) · 폭(메뉴 표 00~05 칸 수가 원문·창 한계 넘침) · 말투(인물 표별 존댓말/반말 섞임)
  python tools/qa.py
"""
import collections, csv, glob, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
SRC = os.path.join(ROOT, 'my files', 'tsv'); TR = os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'review')
JPCH = re.compile(r'[ぁ-ゟァ-ヺ一-鿿々〆]')
PUNCT = ',.!?:;)]\'"~、。，．！？：；）」』…・·'
PSPACE = re.compile('[' + re.escape(PUNCT) + '] +(?=\\S)')
# 반각 → 빌더가 바꿀 전각(글꼴에 있는 것만)
HALF = {c: chr(ord(c) + 0xFEE0) for c in '!?&#-0123456789ABCEFGMNOSTWX'}
HALF.update({'.': '．', '·': '・', ' ': '　'})
# 창 한계(받은 스샷 실측, 12-06): 04 질문 목록 6칸 · 02 물건 목록 7칸 · 03 명령 메뉴 7칸(システム設定 6칸이 꽉 차지 않음 — 추정)
LIMIT = {'02': 7, '03': 7, '04': 6}


def load(d):
    R = collections.OrderedDict()
    for p in sorted(glob.glob(os.path.join(d, 'wanchai_*.tsv'))):
        for i, r in enumerate(csv.reader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE), 1):
            if r[0] == '번호':
                continue
            r = (r + [''] * 4)[:4]
            R[r[0]] = dict(f=os.path.basename(p), ln=i, pos=r[1], jp=r[2], ko=r[3])
    return R


def font_chars():
    import disc
    f = disc.read(0, 'KANJI.FNT'); n = 10528
    tab = struct.unpack_from('>%dH' % n, f, 0); have = set()
    for i, v in enumerate(tab):
        if v < 1054:
            s = 0x8140 + i
            try:
                have.add(bytes([s >> 8, s & 255]).decode('cp932'))
            except UnicodeDecodeError:
                pass
    return have


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    S = load(SRC); T = load(TR)
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, 'qa_*.tsv')):
        os.remove(f)
    issues = collections.defaultdict(list)

    def add(kind, r, msg):
        issues[kind].append((r['f'], r['ln'], r['num'], r['pos'], msg, r['jp'], r['ko']))
    rows = []
    for num, s in S.items():
        t = T.get(num)
        r = dict(s, num=num)
        if not t:
            r['ko'] = ''; add('정렬', r, '번역 파일에 없는 줄'); continue
        r.update(f=t['f'], ln=t['ln'], ko=t['ko'])
        if t['pos'] != s['pos'] or t['jp'] != s['jp']:
            add('정렬', r, '위치·원문 불일치: %s / %s' % (t['pos'], t['jp'][:20]))
        rows.append(r)
    for num in T:
        if num not in S:
            add('정렬', dict(T[num], num=num), '원문에 없는 번호')
    have = font_chars()
    # 이름 표(01) — 가타카나+성 한자 인물만
    names = [(r['jp'], r['ko']) for r in rows if r['pos'].startswith('01:') and re.search(r'[ァ-ヺー]', r['jp'])]
    names.sort(key=lambda x: -len(x[0]))
    for r in rows:
        jp, ko = r['jp'], r['ko']
        if not ko.strip():
            add('빈번역', r, ''); continue
        conv = ''.join(HALF.get(c, c) for c in ko)
        bad = sorted(set(c for c in conv if not ('가' <= c <= '힣') and c not in have))
        if bad:
            add('글꼴밖', r, ' '.join('%r×%d' % (c, conv.count(c)) for c in bad))
        for m in PSPACE.finditer(ko):
            add('부호뒤공백', r, repr(ko[max(0, m.start() - 6):m.end() + 4]))
        if JPCH.search(ko):
            add('남은원문', r, ''.join(JPCH.findall(ko)))
        if re.search(r'[（(][一-鿿]+[）)]', ko):
            add('괄호한자', r, '')
        for a in '「」『』':
            if jp.count(a) != ko.count(a):
                add('토큰', r, '%s 원문 %d / 번역 %d' % (a, jp.count(a), ko.count(a)))
        left = jp
        for nj, nk in names:
            if nj in left:
                left = left.replace(nj, '')
                if nk not in ko:
                    add('이름', r, '%s → «%s» 없음' % (nj, nk))
        t = r['pos'][:2]
        if t in ('00', '01', '02', '03', '04', '05') and len(jp) <= 16:
            lim = LIMIT.get(t, len(jp))
            if len(ko) > max(lim, len(jp)) or (t in LIMIT and len(ko) > lim):
                add('폭', r, '번역 %d칸 · 원문 %d칸 · 창 한계 %s' % (len(ko), len(jp), LIMIT.get(t, '?')))
    # 말투: 인물 대사 표(16~40)별 문장 끝
    hon = re.compile(r'(니다|니까|세요|에요|예요|해요|어요|아요|지요|죠|군요|네요|나요|가요|래요|데요|까요|어요|요)[.?!…]*$')
    ban = re.compile(r'(다|어|아|야|지|냐|니|군|네|걸|게|래|자|라|나|까|해|와|줘|봐|돼|거든)[.?!…]*$')
    by = collections.defaultdict(lambda: [0, 0, []])
    for r in rows:
        t = int(r['pos'][:2])
        if t < 16:
            continue
        for sent in re.split(r'(?<=[.?!…])\s+', r['ko']):
            s = sent.strip().rstrip('」』')
            if not s:
                continue
            if hon.search(s):
                by[t][0] += 1
            elif ban.search(s):
                by[t][1] += 1; by[t][2].append((r, s))
    for t, (h, b, lst) in sorted(by.items()):
        if h and b and min(h, b) / (h + b) > 0.0:
            minor = lst if b < h else []
            for r, s in minor:
                add('말투', r, '표 %d 존댓말 %d / 반말 %d — 반말 문장: %s' % (t, h, b, s[-30:]))
    # 출력
    total_jp = sum(len(r['jp'].encode('cp932')) for r in rows)
    total_ko = sum(2 * len(r['ko']) for r in rows)
    print('번역 %d줄 / 원문 %d줄 · 한글 음절 %d종 · 글자 바이트 원문 %d → 번역 %d(전각 2바이트 기준)' % (
        len(rows), len(S), len(set(c for r in rows for c in r['ko'] if '가' <= c <= '힣')), total_jp, total_ko))
    for k in ('정렬', '빈번역', '글꼴밖', '부호뒤공백', '남은원문', '괄호한자', '토큰', '이름', '폭', '말투'):
        L = issues.get(k, [])
        print('  %-6s %d' % (k, len(L)))
        if L:
            with open(os.path.join(OUT, 'qa_%s.tsv' % k), 'w', encoding='utf-8', newline='\n') as f:
                f.write('파일\t줄\t번호\t위치\t내용\tJP\tKO\n')
                for x in L:
                    f.write('\t'.join(str(v) for v in x) + '\n')
    print('인물 표 말투(존댓말/반말):', ' '.join('%d:%d/%d' % (t, h, b) for t, (h, b, _) in sorted(by.items())))


if __name__ == '__main__':
    main()
