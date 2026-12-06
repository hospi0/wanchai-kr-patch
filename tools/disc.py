# -*- coding: utf-8 -*-
"""완차이 디스크 A·B 트랙 1 읽기(ISO9660 루트만 — 하위 폴더 없음). files(n) → {이름:(lba,크기)}, read(n, 이름)"""
import os, struct
SRC = r'D:\hospi\My Documents\한글패치\SS\ss'
DIRS = ['WanChai Connection (Japan) (Disc A)', 'WanChai Connection (Japan) (Disc B) (3A 3C)']
T1 = ['WanChai Connection (Japan) (Disc A) (Track 1).bin', 'WanChai Connection (Japan) (Disc B) (3A, 3C) (Track 1).bin']


def bin_path(n):
    return os.path.join(SRC, DIRS[n], T1[n])


def rd(fh, lba, n):
    out = bytearray()
    for i in range((n + 2047) // 2048):
        fh.seek((lba + i) * 2352 + 16); out += fh.read(2048)
    return bytes(out[:n])


def files(n):
    with open(bin_path(n), 'rb') as fh:
        pvd = rd(fh, 16, 2048)
        root, rs = struct.unpack_from('<I', pvd, 158)[0], struct.unpack_from('<I', pvd, 166)[0]
        d = rd(fh, root, rs); p = 0; out = {}
        while p < len(d):
            L = d[p]
            if L == 0:
                p = (p // 2048 + 1) * 2048; continue
            nm = d[p + 33:p + 33 + d[p + 32]]
            if nm not in (bytes([0]), bytes([1])):
                out[nm.decode('ascii', 'replace').split(';')[0]] = (struct.unpack_from('<I', d, p + 2)[0], struct.unpack_from('<I', d, p + 10)[0])
            p += L
    return out


def read(n, name):
    fs = files(n)
    with open(bin_path(n), 'rb') as fh:
        return rd(fh, *fs[name])
