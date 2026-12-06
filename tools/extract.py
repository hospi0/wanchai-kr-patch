# -*- coding: utf-8 -*-
r"""완차이 커넥션 번역 TSV 추출 (2026-12-06) — STRDAT.TXT (디스크 A·B 같은 파일)
  구조: 머리 u32[41] = 표 위치(0 = 없음; 0~5 메뉴·장소·물건 등, 16~40 인물별 대사) → 표 = u32 문자열 위치 목록(표 끝 = 첫 문자열 시작)
        문자열 = SJIS 평문 + 00. 줄바꿈 코드 없음(대사 상자 25칸 자동 줄바꿈). 00 뒤 1바이트(00 채움 또는 01~03 값)는 짝수 정렬 자리 — 빌더는 «00 바로 뒤» 그대로 둠.
  같은 위치를 여러 칸이 가리키면 TSV 한 줄(위치 열에 대표 칸).
  그림 글자(システムコンフィグレーション·事件ファイル·AかCで決定… 창 제목 등)는 STRDAT 밖 — TSV 제외.
  출력: my files/tsv/wanchai_NNN.tsv (18KB 단위) + work/extract/index.json
  왕복 검산: 파싱한 영역 목록으로 다시 조립 → 원본과 바이트 일치.
  python tools/extract.py
"""
import json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import disc

SPLIT = 18 * 1024
TOPN = 41


def parse(d):
    top = [struct.unpack_from('>I', d, 4 * i)[0] for i in range(TOPN)]
    tables = []   # (top 번호, 위치, [문자열 위치])
    for ti, L in enumerate(top):
        if not L:
            continue
        p = L; lim = len(d); sl = []
        while p < lim:
            v = struct.unpack_from('>I', d, p)[0]
            if not (0 < v < len(d)):
                break
            lim = min(lim, v); sl.append(v); p += 4
        assert p == min(sl), (ti, hex(p))
        tables.append((ti, L, sl))
    starts = sorted(set(v for _, _, sl in tables for v in sl))
    return top, tables, starts


def regions(d, top, tables, starts):
    """파일을 영역으로: ('head'), ('tab', ti), ('str', 위치) — 각 영역 원본 바이트 범위"""
    marks = sorted([(0, 'head', None)] + [(L, 'tab', ti) for ti, L, _ in tables] + [(s, 'str', s) for s in starts])
    out = []
    for i, (o, kind, key) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(d)
        out.append((o, end, kind, key))
    return out


def rebuild(d, texts):
    """texts: {문자열 위치: SJIS 바이트(00 없이)} — 원본 배치 유지, 길이 바뀌면 뒤를 밀고 표·머리 다시 씀"""
    top, tables, starts = parse(d)
    regs = regions(d, top, tables, starts)
    out = bytearray(); newpos = {}; tabpos = {}
    for o, end, kind, key in regs:
        if kind == 'head':
            out += d[o:end]; continue
        # 원본 정렬 유지: 표는 o%4, 문자열은 o%2
        mod = 4 if kind == 'tab' else 2
        while len(out) % mod != o % mod:
            out += b'\0'
        if kind == 'tab':
            tabpos[key] = len(out); out += d[o:end]
        else:
            newpos[o] = len(out)
            e = d.find(b'\0', o)
            body = texts.get(o, d[o:e])
            out += body + d[e:end]     # 00 + 뒤 바이트 그대로
    for ti, L, sl in tables:
        struct.pack_into('>I', out, 4 * ti, tabpos[ti])
        for k, v in enumerate(sl):
            struct.pack_into('>I', out, tabpos[ti] + 4 * k, newpos[v])
    return bytes(out)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    d = disc.read(0, 'STRDAT.TXT'); assert d == disc.read(1, 'STRDAT.TXT')
    top, tables, starts = parse(d)
    assert rebuild(d, {}) == d, '왕복 실패'
    first = {}
    for ti, L, sl in tables:
        for k, v in enumerate(sl):
            first.setdefault(v, (ti, k))
    rows = []; idx = []
    for s in starts:
        e = d.find(b'\0', s); t = d[s:e].decode('cp932')
        if not t:
            continue
        ti, k = first[s]
        refs = sum(1 for _, _, sl in tables for v in sl if v == s)
        pos = '%02d:%03d@%X' % (ti, k, s) + ('(x%d)' % refs if refs > 1 else '')
        rows.append((pos, t)); idx.append({'pos': pos, 'off': s, 'table': ti, 'slot': k, 'refs': refs})
    od = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):
        if f.startswith('wanchai_') and f.endswith('.tsv'):
            os.remove(os.path.join(od, f))
    head = '번호\t위치\tJP\tKO\n'; files = []; cur = head
    for i, (pos, t) in enumerate(rows, 1):
        line = '%05d\t%s\t%s\t\n' % (i, pos, t)
        if len((cur + line).encode('utf-8')) > SPLIT and cur != head:
            files.append(cur); cur = head
        cur += line
    files.append(cur)
    for i, c in enumerate(files, 1):
        open(os.path.join(od, 'wanchai_%03d.tsv' % i), 'w', encoding='utf-8', newline='\n').write(c)
    os.makedirs(os.path.join(ROOT, 'work', 'extract'), exist_ok=True)
    json.dump(idx, open(os.path.join(ROOT, 'work', 'extract', 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    chars = sum(len(t) for _, t in rows); uniq = set(c for _, t in rows for c in t)
    print('표 %d · 칸 %d · 문자열 %d(빈 것 뺌) · 글자 %d · 서로 다른 글자 %d → 파일 %d개 · 왕복 일치' % (
        len(tables), sum(len(sl) for *_, sl in tables), len(rows), chars, len(uniq), len(files)))


if __name__ == '__main__':
    main()
