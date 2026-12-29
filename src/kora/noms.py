"""PROVISOIRE (remplace par la branche essai/universel-noms)."""
from src.kora import inventer as iv


def technique(t, s=None, matieres=None):
    return iv.dit_chaine(t.chaine)[-30:]


def facon(f, matieres=None):
    return f"{f.hote} : {iv.dit_chaine(f.chaine)[-20:]}"


def effet(x):
    return iv.dit(x)[:90]


def geste(l):
    from src.kora.gestes import GESTES
    return GESTES[l].dit


def grandeur(g):
    return g


def distingue(lot, s=None, matieres=None):
    return [technique(t, s, matieres) + f" {t.n}" for t in lot]
