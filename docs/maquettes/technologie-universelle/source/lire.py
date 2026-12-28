"""Lire l'histoire d'un peuple, ligne par ligne : lire.py graine genre peuple [fin] [tout]"""
import sys
from moteur import Monde
from texte import dire, cause, nombre, maj


def lignes(w, n, tout=False):
    """(année, ce qui arrive, pourquoi) ; les savoirs retrouvés ensemble se disent ensemble."""
    L = []
    for ev in w.evts:
        if ev["p"] != n or ev["genre"] == "bloc" or (ev["genre"] == "usage" and not tout):
            continue
        if ev["genre"] == "reprise" and L and L[-1][3] == "reprise" and ev["an"] - L[-1][0] < 60:
            L[-1][4].append(ev["e"])
            continue
        L.append([ev["an"], dire(w, ev), cause(w, ev), ev["genre"], [ev["e"]] if ev["genre"] == "reprise" else None])
    for x in L:
        if x[4] and len(x[4]) > 1:
            x[1] = "On retrouve " + ", ".join(w.effets[e]["nom"] for e in x[4][:5]) + (f" et {len(x[4]) - 5} autres savoirs" if len(x[4]) > 6 else "")
            x[2] = x[2][-1:]
    return L


if __name__ == "__main__":
    g, genre, n = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    fin = int(sys.argv[4]) if len(sys.argv) > 4 else 16000
    w = Monde(g, genre, fin=fin).vivre()
    p = w.peuples[n]
    print(p.nom, "monde", g, genre, "né en", p.ne)
    for an, quoi, pourquoi, _, _ in lignes(w, n, "tout" in sys.argv):
        print(f"{an:6} {quoi} — {' ; '.join(pourquoi)}")
