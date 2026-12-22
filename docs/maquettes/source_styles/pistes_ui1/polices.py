"""Une copie des polices du jeu dont les CHIFFRES sont droits et de meme largeur
(la police d'origine les fait danser : 200 se lit « zoo »). On suit la table GSUB
(lnum puis tnum) et on refait la table cmap ; rien d'autre ne change."""
import struct, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent
SRC = Path("./data/fonts")
def refaire(nom):
    d = (SRC / nom).read_bytes(); u16 = lambda o: struct.unpack_from(">H", d, o)[0]; u32 = lambda o: struct.unpack_from(">I", d, o)[0]; s16 = lambda o: struct.unpack_from(">h", d, o)[0]
    n = u16(4); T = {d[12 + i * 16:16 + i * 16].decode(): (u32(20 + i * 16), u32(24 + i * 16)) for i in range(n)}
    c = T["cmap"][0]; M = {}
    for i in range(u16(c + 2)):
        o = c + u32(c + 8 + i * 8); f = u16(o)
        if f == 4 and not M:
            seg = u16(o + 6) // 2; e = o + 14; st = e + seg * 2 + 2; de = st + seg * 2; ro = de + seg * 2
            for k in range(seg):
                a, b, dl, r = u16(st + 2 * k), u16(e + 2 * k), s16(de + 2 * k), u16(ro + 2 * k)
                for ch in range(a, b + 1):
                    if ch == 0xFFFF: continue
                    g = (ch + dl) & 0xFFFF if r == 0 else (lambda q: (q + dl) & 0xFFFF if q else 0)(u16(ro + 2 * k + r + 2 * (ch - a)))
                    if g: M[ch] = g
    G = T["GSUB"][0]; fl = G + u16(G + 6); ll = G + u16(G + 8)
    def subst(tag):
        out = {}
        for i in range(u16(fl)):
            if d[fl + 2 + i * 6:fl + 6 + i * 6].decode() != tag: continue
            fo = fl + u16(fl + 6 + i * 6)
            for j in range(u16(fo + 2)):
                lo = ll + u16(ll + 2 + 2 * u16(fo + 4 + 2 * j)); ty = u16(lo)
                for k in range(u16(lo + 4)):
                    so = lo + u16(lo + 6 + 2 * k); t = ty
                    if t == 7: t = u16(so + 2); so = so + u32(so + 4)
                    if t != 1: continue
                    co = so + u16(so + 2); cov = []
                    if u16(co) == 1: cov = [u16(co + 4 + 2 * q) for q in range(u16(co + 2))]
                    else:
                        for q in range(u16(co + 2)): cov += range(u16(co + 4 + 6 * q), u16(co + 6 + 6 * q) + 1)
                    for q, g in enumerate(cov): out.setdefault(g, (g + s16(so + 4)) & 0xFFFF if u16(so) == 1 else u16(so + 6 + 2 * q))
        return out
    L, N = subst("lnum"), subst("tnum"); dig = {}
    for ch in range(48, 58):
        g = L.get(M[ch], M[ch]); dig[ch] = N.get(g, g)
    print(nom, len(L), len(N), {chr(k): (M[k], v) for k, v in dig.items()})
    M.update(dig); K = sorted(M); grp = b"".join(struct.pack(">III", k, k, M[k]) for k in K)
    sub = struct.pack(">HHIII", 12, 0, 16 + len(grp), 0, len(K)) + grp
    cm = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 10, 12) + sub
    out = bytearray(d); out += b"\0" * (-len(out) % 4); at = len(out); out += cm
    for i in range(n):
        if out[12 + i * 16:16 + i * 16] == b"cmap": struct.pack_into(">II", out, 20 + i * 16, at, len(cm))
    (ICI / "polices" / nom).write_bytes(out)
for p in ("AlegreyaSans-Regular", "AlegreyaSans-Medium", "AlegreyaSans-Bold", "AlegreyaSans-ExtraBold"): refaire(p + ".ttf")
