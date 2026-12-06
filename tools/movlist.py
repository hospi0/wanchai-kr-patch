# -*- coding: utf-8 -*-
"""두 디스크 FILM(.CPK) 목록 — 버전·코덱·해상도·소리·길이·키 프레임 → work/movies.tsv (펑키 헤드 movlist 에서, disc.py 판)"""
import os, struct, sys
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import disc, filmcpk
rows = []
seen = {}
for n in (0, 1):
    for fn, (lba, sz) in sorted(disc.files(n).items(), key=lambda x: x[1][0]):
        if not fn.endswith('.CPK'):
            continue
        d = disc.read(n, fn)
        f = filmcpk.read(d)
        fd = f['head'][16:48]
        four = fd[8:12].decode('latin1'); H, W = struct.unpack_from('>II', fd, 12)
        ch, bits, rate = fd[21], fd[22], struct.unpack_from('>H', fd, 24)[0]
        v = [e for e in f['stab'] if e[2] != 0xFFFFFFFF]; a = [e for e in f['stab'] if e[2] == 0xFFFFFFFF]
        key = sum(1 for e in v if not e[2] & 0x80000000)
        t = ((v[-1][2] & 0x7FFFFFFF) + v[-1][3]) / f['base'] if v else 0
        nstr = struct.unpack_from('>H', f['chunks'][v[0][0] and 0 or [i for i, e in enumerate(f['stab']) if e[2] != 0xFFFFFFFF][0]], 8)[0] if v else 0
        same = seen.get(d)
        seen.setdefault(d, '%s:%s' % ('AB'[n], fn))
        rows.append(('AB'[n], fn, sz, d[8:12].decode(), four, W, H, len(v), key, '%.1f' % t, '%.1f' % (len(v) / t if t else 0),
                     '%d Hz %dch %dbit' % (rate, ch, bits) if a else '-', same or ''))
with open(os.path.join(ROOT, 'work', 'movies.tsv'), 'w', encoding='utf-8', newline='\n') as fo:
    fo.write('디스크\t파일\t크기\t판\t코덱\t너비\t높이\t프레임\t키\t초\tfps\t소리\t같은 파일\n')
    for r in rows:
        fo.write('\t'.join(map(str, r)) + '\n')
for r in rows:
    print('\t'.join(map(str, r)))
