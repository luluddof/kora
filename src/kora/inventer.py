"""INVENTER : un seul arbre de techniques, qui pousse selon ce que chaque peuple fait (2026-12-29).

Une technique est une CHAINE de gestes (gestes.py), de ce que le monde donne a ce dont les gens ont besoin. Chaque geste a des PLACES typees ; ce
qui les remplit est une FACON, et elle appartient au geste, pas a la technique : « chez nous, on laboure avec des boeufs ». Deux inventions donc,
et deux seulement : une chaine neuve (une FILIERE nait) ; une place remplie ou mieux remplie (une filiere CHANGE DE MOYEN).
Un peuple construit avec ce que ses mains savent deja (peine()) : ce qu'il fait beaucoup devient son style. Personne ne choisit dans une liste.

    s = Savoir()                       ce que sait un peuple
    mois(s, contexte, rng, date)       un mois : pratiquer, repandre, inventer, copier, oublier ; rend les faits du mois

Module de simulation : jamais pygame, aucun hasard hors du rng donne.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple

from .gestes import GESTES, GRANDEURS, MATIERES, SOURCES, USAGES

LONG = 9  # gestes d'une chaine, au plus
MONTE, OUBLIE = 0.05, 0.010  # par mois : la maitrise suit les mains (vite a la hausse, lentement a la baisse)
NEUVE = 0.03  # la part des mains qui essaient une chose neuve
MORTE = 0.012  # en dessous, elle n'est plus pratiquee
PENTE = 0.30  # combien vite la meilleure chaine se repand, par mois et par niveau d'ecart
GAGNE = 0.12  # combien vite une facon gagne tout le metier, par mois
PEINE = 0.75  # ce que coute un geste que personne ne fait...
MAINS = 6.0  # ...et combien de mains le rendent deux fois moins cher
SEUIL = 0.04  # ce qu'il faut gagner pour qu'on s'y mette
OUBLI_IDEE = 48  # mois avant de reessayer la meme idee

HOTES = {**{g: x.places for g, x in GESTES.items()}, **{u: x.places for u, x in USAGES.items()}}
assert len(HOTES) == len(GESTES) + len(USAGES)
_PRENNENT: dict = {}
for _g, _x in GESTES.items():
    for _p in _x.prend:
        _PRENNENT.setdefault(_p, []).append(_g)


def rend(ch: tuple) -> str:
    """Ce que donne une chaine (source, geste, geste...)."""
    return GESTES[ch[-1]].rend if len(ch) > 1 else SOURCES[ch[0]].sort


@dataclass
class Technique:
    """Une chaine, pour un usage : une filiere."""

    n: int
    usage: str
    chaine: tuple
    parent: int = 0
    ne: int = 0
    d_ou: str = "origine"  # geste, source, ailleurs, copie
    quoi: str = ""  # le geste ou la source qui est neuf ici
    venu: str = ""  # l'usage d'ou vient l'idee ("" : du metier meme)
    part: float = NEUVE
    pic: float = 0.0
    gen: int = 1
    morte: int = 0


@dataclass
class Facon:
    """Ce qui remplit une place d'un geste (ou d'un usage) : le moyen de production."""

    n: int
    hote: str
    sorte: str
    chaine: tuple
    avant: tuple = ()  # ce qu'elle remplace (() : la place etait vide)
    usage: str = ""  # le metier ou l'idee est venue
    ne: int = 0
    d_ou: str = "place"  # place, moyen, copie
    quoi: str = ""
    venu: str = ""
    part: float = NEUVE
    gen: int = 1


@dataclass
class Savoir:
    techniques: list = field(default_factory=list)
    facons: dict = field(default_factory=dict)  # {hote: {sorte: Facon}}
    maitrise: dict = field(default_factory=dict)  # {geste: 0 a 5}
    mains: dict = field(default_factory=dict)  # {geste: combien de gens le font}
    apport: dict = field(default_factory=dict)  # {geste: ce qu'il ajoute a une chaine, entre ces mains}
    appris: dict = field(default_factory=dict)  # {geste: l'usage ou il a ete appris}
    vues: dict = field(default_factory=dict)  # {idee: date} : essayee il y a peu
    suivant: int = 1


class Contexte(NamedTuple):
    """LA SITUATION d'un peuple : combien ils sont, ce qu'ils font, ce que donne leur terre, qui ils rencontrent."""

    gens: float
    direction: dict  # {usage: la part des mains}
    pays: frozenset  # bois, eau_vive, vent, rive, terre, gibier...
    matieres: dict  # {propriete: (valeur, nom)}
    voisins: tuple = ()  # ((Savoir, force du contact 0 a 1), ...)
    nature: dict = {}  # {geste: ce que la planete en fait, autour de 1}

    def bras(self, usage: str) -> float:
        return 0.5 * self.gens * self.direction.get(usage, 0.0)


# ----------------------------------------------------------------------------------------------------------------------
# LA NATURE REPOND
# ----------------------------------------------------------------------------------------------------------------------


def matieres_de(pays, valeurs=MATIERES) -> dict:
    """{propriete: (la meilleure valeur ici, la matiere)}."""
    out: dict = {}
    for nom, (props, ou) in valeurs.items():
        if ou and ou not in pays:
            continue
        for p, v in props.items():
            if v > out.get(p, (0.0, ""))[0]:
                out[p] = (v, nom)
    return out


def grandeurs(s: Savoir) -> dict:
    """Jusqu'ou ce peuple va, grandeur par grandeur : ce que donnent les gestes qu'il tient vraiment."""
    out = dict.fromkeys(GRANDEURS, 0.0)
    for l, m in s.maitrise.items():
        for g, v in GESTES[l].donne.items():
            v *= min(1.0, m / 2.0)
            if v > out[g]:
                out[g] = v
    return out


def sans(l: str, c: Contexte) -> str:
    """Ce que la terre refuse a ce geste ("" : rien)."""
    x = GESTES[l]
    if x.pays and x.pays not in c.pays:
        return "pays:" + x.pays
    if x.mat and x.mat not in c.matieres:
        return "matiere:" + x.mat
    return ""


def manque(l: str, c: Contexte, gr: dict) -> str:
    """Pourquoi ce geste est impossible ici ("" : il ne l'est pas)."""
    non = sans(l, c)
    if non:
        return non
    for g, v in GESTES[l].veut.items():
        if gr[g] < v:
            return "grandeur:" + g
    return ""


def peut(s: Savoir, c: Contexte, gr: dict, l: str) -> bool:
    """Un geste que l'on fait deja n'a plus de seuil ; la terre, elle, peut toujours dire non."""
    return not (sans(l, c) if s.maitrise.get(l, 0.0) > 0.3 else manque(l, c, gr))


def tient(s: Savoir, c: Contexte, gr: dict, ch: tuple) -> bool:
    p = SOURCES[ch[0]].pays
    return (not p or p in c.pays) and all(peut(s, c, gr, l) for l in ch[1:])


def _seul(s: Savoir, c: Contexte, l: str) -> float:
    """Ce qu'ajoute un geste, places vides (un debutant : 0,8)."""
    x = GESTES[l]
    q = 1.0 if not x.mat else c.matieres[x.mat][0] if x.mat in c.matieres else 0.0
    m = max(s.maitrise.get(l, 0.0), 0.8)
    return x.gain * c.nature.get(l, 1.0) * (0.35 + 0.65 * min(1.0, m / 3.0) + 0.08 * max(0.0, m - 3.0)) * (0.25 + 0.75 * q)


def niveau(s: Savoir, c: Contexte, ch: tuple) -> float:
    """Ce que donne une chaine entre ces mains, ici."""
    ap = s.apport
    return SOURCES[ch[0]].niveau + sum(ap[l] if l in ap else _seul(s, c, l) for l in ch[1:])


def aide(s: Savoir, c: Contexte, hote: str) -> float:
    """Ce que valent les places remplies d'un geste ou d'un usage."""
    places = HOTES[hote]
    v = 0.0
    for q, f in s.facons.get(hote, {}).items():
        n = niveau(s, c, f.chaine)
        if f.part < 1.0:
            n = f.part * n + (1.0 - f.part) * (niveau(s, c, f.avant) if f.avant else 0.0)
        v += places[q] * n
    return v


def peine(s: Savoir, gestes, h: float) -> float:
    """TENIR CES GESTES : presque rien s'ils sont deja dans les mains de tous, cher s'il faut les entretenir pour cela seul."""
    return sum(PEINE / (1.0 + max(h, s.mains.get(l, 0.0)) / MAINS) for l in gestes)


def valeur(s: Savoir, c: Contexte, usage: str, ch: tuple) -> float:
    """Ce que vaut une chaine pour un usage (l'aide de l'usage est la meme pour toutes : elle n'y est pas)."""
    return USAGES[usage].prend[rend(ch)] * niveau(s, c, ch) - peine(s, ch[1:], c.bras(usage))


# ----------------------------------------------------------------------------------------------------------------------
# UN MOIS
# ----------------------------------------------------------------------------------------------------------------------


def _n(s: Savoir) -> int:
    s.suivant += 1
    return s.suivant - 1


def _apprend(s: Savoir, ch: tuple, usage: str) -> None:
    for l in ch[1:]:
        if s.maitrise.get(l, 0.0) <= 0.0:
            s.maitrise[l] = 0.4
            s.appris.setdefault(l, usage)


ORIGINE = {
    "chasser": (("*main", "tailler", "lancer"), ("*main", "tailler")),
    "pecher": (("*main", "tailler"),),
    "cultiver": (("*sol", "semer"),),
    "elever": (("*gibier", "suivre"),),
    "garder": (("*feu", "secher"), ("*bras", "enfouir")),
    "vetir": (("*main", "ecorcher"), ("*main", "tresser")),
    "batir": (("*main", "ecorcher", "tente"), ("*bras", "pieux"), ("*bras", "fosse")),
    "porter": (("*bras", "trainer"), ("*gibier", "suivre")),
    "frapper": (("*main", "tailler", "lancer"), ("*main", "tailler")),
    "proteger": (("*voix", "jurer"),),
    "echanger": (("*voix", "jurer"),),
    "retenir": (("*voix", "reciter"),),
    "accorder": (("*voix", "jurer"),),
    "croire": (("*voix", "chanter"),),
}


def origine(s: Savoir, c: Contexte, date: int = 0) -> None:
    """Ce que sait un peuple au premier jour : presque rien, et selon sa terre."""
    for usage, suites in ORIGINE.items():
        for ch in suites:
            src = SOURCES[ch[0]].pays
            if src and src not in c.pays or any(sans(l, c) for l in ch[1:]):
                continue
            s.techniques.append(Technique(_n(s), usage, ch, ne=date, part=1.0, pic=1.0))
            _apprend(s, ch, usage)
            for l in ch[1:]:
                s.maitrise[l] = max(s.maitrise[l], 0.8)
            break


def pratiquer(s: Savoir, c: Contexte) -> None:
    """LES MAINS ENTRAINENT LES GESTES, et ce que personne ne fait se perd. Un metier fait travailler ceux qui le fournissent (les facons)."""
    mains: dict = {}
    for t in s.techniques:
        if not t.morte:
            h = c.bras(t.usage) * t.part
            for l in t.chaine[1:]:
                mains[l] = mains.get(l, 0.0) + h
    for hote, lot in s.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        for q, f in lot.items():
            for ch, p in ((f.chaine, f.part), (f.avant, 1.0 - f.part)):
                for l in ch[1:]:
                    mains[l] = mains.get(l, 0.0) + h * HOTES[hote][q] * p
    s.mains = {l: mains[l] for l in sorted(mains)}
    for l, x in list(s.maitrise.items()):
        but = min(5.0, math.log2(1.0 + mains.get(l, 0.0) / 3.0))
        s.maitrise[l] = x = x + (MONTE if but > x else OUBLIE) * (but - x)
        if x < 0.05:
            del s.maitrise[l]
            s.facons.pop(l, None)
    neuf = {l: _seul(s, c, l) + aide(s, c, l) for l in s.maitrise}
    s.apport = neuf


def mois(s: Savoir, c: Contexte, rng, date: int, elan: float = 1.0) -> list:
    """UN MOIS. Rend [(genre, Technique ou Facon)] : « nee », « reine » (la premiere de son metier), « facon », « perdue »."""
    faits: list = []
    pratiquer(s, c)
    gr = grandeurs(s)
    par: dict = {}
    for t in s.techniques:
        if not t.morte:
            par.setdefault(t.usage, []).append([t, valeur(s, c, t.usage, t.chaine) if tient(s, c, gr, t.chaine) else -1.0])
    # LA MEILLEURE SE REPAND, de main en main, dans les mains du metier.
    for lot in par.values():
        if len(lot) == 1:
            continue
        reine = max(lot, key=lambda x: x[0].part)[0]
        moyen = sum(t.part * v for t, v in lot)
        for t, v in lot:
            t.part *= math.exp(max(-1.0, min(1.0, PENTE * (v - moyen))))
        _norme(lot)
        for x in list(lot):
            t = x[0]
            t.pic = max(t.pic, t.part)
            if t.part < MORTE and len(lot) > 1:
                t.morte = date
                lot.remove(x)
                faits.append(("perdue", t))
        _norme(lot)
        neuve = max(lot, key=lambda x: x[0].part)[0]
        if neuve is not reine:
            faits.append(("reine", neuve))
    for hote, lot in s.facons.items():
        for q, f in list(lot.items()):
            if not tient(s, c, gr, f.chaine):  # la terre a change : on revient a ce que l'on faisait
                if f.avant and tient(s, c, gr, f.avant):
                    f.chaine, f.avant, f.part = f.avant, (), 1.0
                else:
                    del lot[q]
            elif f.part < 1.0:
                f.part += GAGNE * f.part * (1.0 - f.part) + 0.004
                if f.part > 0.97:
                    f.part, f.avant = 1.0, ()
    # INVENTER : plus il y a de mains a un metier, plus on y essaie.
    essais = elan * 2.0 * (c.gens / 150.0) ** 0.5
    n = int(essais) + (rng.random() < essais % 1.0)
    metiers = [(c.direction[u], u) for u in sorted(par) if c.direction.get(u, 0.0) > 0]
    bouts = None
    for _ in range(n):
        u = _tire(rng, metiers)
        t = _tire(rng, [(x.part, x) for x, _v in par[u]])
        if bouts is None:
            bouts = bouts_de(s, c)
        got = _idee(s, c, gr, rng, t, bouts, par[u], date)
        if got:
            faits.append(got)
    # LE VOISIN : on copie ce dont on sait deja faire presque tout.
    for autre, force in c.voisins:
        if rng.random() < 0.6 * force:
            got = _copie(s, autre, c, gr, rng, par, date)
            if got:
                faits.append(got)
    return faits


def _norme(lot: list) -> None:
    tot = sum(x[0].part for x in lot)
    for x in lot:
        x[0].part /= tot


# ----------------------------------------------------------------------------------------------------------------------
# INVENTER : changer une seule chose a ce que l'on fait
# ----------------------------------------------------------------------------------------------------------------------


def _tire(rng, poids: list):
    """[(poids, x), ...] -> x."""
    tot = sum(p for p, _x in poids)
    if tot <= 0:
        return None
    r = rng.random() * tot
    for p, x in poids:
        r -= p
        if r <= 0:
            return x
    return poids[-1][1]


def bouts_de(s: Savoir, c: Contexte) -> dict:
    """{sorte: {chaine: (mains, l'usage ou elle vit)}} : tout ce que ce peuple a sous la main (une chaine, et chacun de ses debuts)."""
    out: dict = {}

    def note(ch, h, u):
        for i in range(1, len(ch) + 1):
            b = ch[:i]
            d = out.setdefault(rend(b), {})
            if b not in d or d[b][0] < h:
                d[b] = (h, u)
    for t in s.techniques:
        if not t.morte:
            note(t.chaine, 0.3 + c.bras(t.usage) * t.part, t.usage)
    for hote, lot in s.facons.items():
        for q, f in lot.items():
            note(f.chaine, 0.3 + (s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)) * HOTES[hote][q] * f.part, f.usage)
    for g, src in SOURCES.items():
        if not src.pays or src.pays in c.pays:
            out.setdefault(src.sort, {}).setdefault((g,), (0.3, ""))
    return out


def _change(s: Savoir, c: Contexte, gr: dict, rng, ch: tuple, accepte, bouts: dict) -> tuple | None:
    """UNE CHAINE CHANGEE SUR UN POINT : (la chaine, d'ou, quoi, venu). accepte : les sortes que l'endroit prend."""
    choix = []
    flux = [rend(ch[: i + 1]) for i in range(len(ch))]
    faits = set(ch)
    if len(ch) <= LONG:
        for i, f in enumerate(flux):
            suite = ch[i + 1:]
            for l in _PRENNENT.get(f, ()):
                if l in faits or not peut(s, c, gr, l) or GESTES[l].exige and GESTES[l].exige not in bouts:
                    continue
                r = GESTES[l].rend
                p = 0.5 + min(1.0, s.mains.get(l, 0.0) / 10.0)
                if suite and r in GESTES[suite[0]].prend:
                    choix.append((p, (ch[: i + 1] + (l,) + suite, "geste", l, "")))
                elif r in accepte:
                    choix.append((p, (ch[: i + 1] + (l,), "geste", l, "")))
    # CE QUI LA POUSSE : un autre debut qui rend la meme chose (la bete au lieu du bras).
    for i in range(1, len(ch)):
        for q in GESTES[ch[i]].prend:
            for b, (h, u) in bouts.get(q, {}).items():
                if b != ch[:i] and len(b) + len(ch) - i <= LONG + 1 and not set(b) & set(ch[i:]):
                    choix.append((0.12 * min(3.0, 0.3 + h / 10.0), (b + ch[i:], "source", b[-1], u)))
    # LA CHAINE ENTIERE vient d'un autre metier.
    for q in accepte:
        for b, (h, u) in bouts.get(q, {}).items():
            if b != ch and len(b) > 1:
                choix.append((0.15 * min(3.0, 0.3 + h / 10.0), (b, "ailleurs", b[-1], u)))
    return _tire(rng, choix)


def _idee(s, c, gr, rng, t: Technique, bouts, lot, date):
    """Une idee vient a quelqu'un qui fait t : sur la chaine, sur une place d'un de ses gestes, ou sur ce qui la remplit deja."""
    if rng.random() < 0.45:
        got = _change(s, c, gr, rng, t.chaine, USAGES[t.usage].prend, bouts)
        return got and _filiere(s, c, gr, t, got, lot, date)
    # Une place, au hasard des gestes de cette chaine, en descendant parfois chez ceux qui la fournissent.
    hote, h = _tire(rng, [(1.5, (t.usage, c.bras(t.usage)))] + [(1.0, (l, s.mains.get(l, 0.0))) for l in t.chaine[1:]])
    for _ in range(3):
        places = HOTES[hote]
        pleines = s.facons.get(hote, {})
        if not pleines or rng.random() < 0.6:
            break
        q = _tire(rng, [(places[x], x) for x in sorted(pleines)])
        gestes = pleines[q].chaine[1:]
        if not gestes:
            break
        hote = gestes[int(rng.random() * len(gestes))]
        h = s.mains.get(hote, 0.0)
    places = HOTES[hote]
    if not places:
        return None
    q = _tire(rng, [(p, x) for x, p in places.items()])
    f = s.facons.get(hote, {}).get(q)
    got = _change(s, c, gr, rng, f.chaine, (q,), bouts) if f and rng.random() < 0.6 else None
    if got is None:
        b = _tire(rng, [(min(3.0, 0.3 + x / 10.0), (b, u)) for b, (x, u) in bouts.get(q, {}).items() if not f or b != f.chaine])
        if b is None:
            return None
        got = (b[0], "ailleurs", b[0][-1], b[1])
    return _moyen(s, c, gr, t, hote, h, q, f, got, date)


def _vue(s: Savoir, cle: tuple, date: int) -> bool:
    if date - s.vues.get(cle, -9999) < OUBLI_IDEE:
        return True
    s.vues[cle] = date
    if len(s.vues) > 500:
        for k in sorted(s.vues, key=s.vues.get)[:250]:
            del s.vues[k]
    return False


def _exige(s, c, gr, ch: tuple, usage: str, date: int) -> list | None:
    """Les places que cette chaine ne peut pas laisser vides, avec ce qu'on y met (None : on n'a rien)."""
    out = []
    bouts = None
    for l in ch[1:]:
        q = GESTES[l].exige
        if q and q not in s.facons.get(l, {}):
            bouts = bouts or bouts_de(s, c)
            lot = [b for b in bouts.get(q, {}) if l not in b and tient(s, c, gr, b)]
            if not lot:
                return None
            out.append((l, q, max(lot, key=lambda b: (niveau(s, c, b), b))))
    return out


def _filiere(s, c, gr, t: Technique, got: tuple, lot: list, date: int):
    """UNE FILIERE NAIT, si elle rend plus que ce qu'ils font, ici, entre leurs mains."""
    ch, d_ou, quoi, venu = got
    if any(x.chaine == ch for x, _v in lot) or _vue(s, (t.usage, "", ch), date) or not tient(s, c, gr, ch):
        return None
    ex = _exige(s, c, gr, ch, t.usage, date)
    if ex is None:
        return None
    p = USAGES[t.usage].prend[rend(ch)]
    v = valeur(s, c, t.usage, ch) + p * sum(HOTES[l][q] * niveau(s, c, b) for l, q, b in ex)
    if v <= max(v for _x, v in lot) + SEUIL:
        return None
    x = Technique(_n(s), t.usage, ch, t.n, date, d_ou, quoi, venu if venu != t.usage else "", gen=t.gen + 1 if rend(ch) == rend(t.chaine) else 1)
    _pose(s, ex, t.usage, date)
    s.techniques.append(x)
    _apprend(s, ch, t.usage)
    lot.append([x, v])
    return "nee", x


def _pose(s: Savoir, ex: list, usage: str, date: int) -> None:
    for l, q, b in ex:
        s.facons.setdefault(l, {})[q] = Facon(_n(s), l, q, b, (), usage, date, "exige", b[-1], "", 1.0)
        _apprend(s, b, usage)


def _moyen(s, c, gr, t: Technique, hote: str, h: float, q: str, f: Facon | None, got: tuple, date: int):
    """UN METIER CHANGE DE MOYEN : cette place, mieux remplie."""
    ch, d_ou, quoi, venu = got
    if f and f.part < 1.0 or hote in ch or _vue(s, (hote, q, ch), date) or not tient(s, c, gr, ch):
        return None
    ex = _exige(s, c, gr, ch, t.usage, date)
    if ex is None or any(hote in b for _l, _q, b in ex):
        return None
    p = HOTES[hote][q]
    v = p * (niveau(s, c, ch) + sum(HOTES[l][x] * niveau(s, c, b) for l, x, b in ex)) - peine(s, ch[1:], h * p)
    if v <= (p * niveau(s, c, f.chaine) - peine(s, f.chaine[1:], h * p) if f else 0.0) + SEUIL:
        return None
    _pose(s, ex, t.usage, date)
    x = Facon(_n(s), hote, q, ch, f.chaine if f else (), t.usage, date, d_ou if f else "place", quoi, venu if venu != t.usage else "", gen=f.gen + 1 if f else 1)
    s.facons.setdefault(hote, {})[q] = x
    _apprend(s, ch, t.usage)
    return "facon", x


def _copie(s, autre: Savoir, c, gr, rng, par, date):
    """On ne copie que ce dont on fait deja tout, sauf un geste ; et dans un metier que l'on a."""
    choix = []
    for t in autre.techniques:
        if not t.morte and t.part > 0.1 and t.usage in par:
            choix.append((t.part * c.direction.get(t.usage, 0.0), ("", t.usage, "", t.chaine)))
    for hote, lot in autre.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        if h > 0.5:
            for q, f in lot.items():
                if f.part > 0.3 and f.usage in par:
                    choix.append((0.3 * min(1.0, h / max(1.0, 0.5 * c.gens)), (f.usage, hote, q, f.chaine)))
    got = _tire(rng, choix)
    if got is None:
        return None
    usage, hote, q, ch = got
    neufs = [l for l in ch[1:] if s.maitrise.get(l, 0.0) <= 0.3]
    if len(neufs) > 1 or neufs and sans(neufs[0], c):
        return None
    if neufs:  # on l'a vue marcher : le seuil est presque passe
        gr = {g: max(v, min(GESTES[neufs[0]].veut.get(g, 0.0), v + 0.8)) for g, v in gr.items()}
    quoi = neufs[0] if neufs else ch[-1]
    if not q:
        t = max(par[hote], key=lambda x: x[0].part)[0]
        return _filiere(s, c, gr, t, (ch, "copie", quoi, ""), par[hote], date)
    t = max(par[usage], key=lambda x: x[0].part)[0]
    h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
    got = _moyen(s, c, gr, t, hote, h, q, s.facons.get(hote, {}).get(q), (ch, "copie", quoi, ""), date)
    if got:
        got[1].d_ou = "copie"
    return got


# ----------------------------------------------------------------------------------------------------------------------
# LIRE
# ----------------------------------------------------------------------------------------------------------------------


def reine(s: Savoir, usage: str) -> Technique | None:
    lot = [t for t in s.techniques if t.usage == usage and not t.morte]
    return max(lot, key=lambda t: t.part) if lot else None


def force(s: Savoir, c: Contexte, usage: str) -> float:
    """CE QU'UN METIER REND, en tout : ses chaines selon leur part, et ce qui l'aide."""
    return sum(t.part * USAGES[usage].prend[rend(t.chaine)] * niveau(s, c, t.chaine) for t in s.techniques if t.usage == usage and not t.morte) + aide(s, c, usage)


def dit_chaine(ch: tuple) -> str:
    return " > ".join([SOURCES[ch[0]].dit] + [GESTES[l].dit for l in ch[1:]])


def dit(x) -> str:
    if isinstance(x, Technique):
        return dit_chaine(x.chaine)
    return f"{x.hote} [{x.sorte}] : {dit_chaine(x.chaine)}" + (f"   (avant : {dit_chaine(x.avant)})" if x.avant else "")


def empreinte(s: Savoir) -> dict:
    """{(usage ou geste, geste ou source): part} : ce que ce peuple est, technique par technique."""
    out: dict = {}
    for t in s.techniques:
        if not t.morte:
            for g in t.chaine:
                out[(t.usage, g)] = out.get((t.usage, g), 0.0) + t.part
    for hote, lot in s.facons.items():
        for q, f in lot.items():
            for g in f.chaine:
                out[(hote, g)] = max(out.get((hote, g), 0.0), 0.5 * f.part)
    return out
