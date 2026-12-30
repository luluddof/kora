"""INVENTER : un seul arbre de techniques, qui pousse selon ce que chaque peuple fait (2026-12-29).

Une technique est une CHAINE de gestes (gestes.py), de ce que le monde donne a ce dont les gens ont besoin. Chaque geste a des PLACES typees ; ce
qui les remplit est une FACON, et elle appartient au geste, pas a la technique : « chez nous, on laboure avec des boeufs ». Deux inventions donc,
et deux seulement : une chaine neuve (une FILIERE nait) ; une place remplie ou mieux remplie (une filiere CHANGE DE MOYEN).
Un peuple construit avec ce que ses mains savent deja (peine()) : ce qu'il fait beaucoup devient son style. Personne ne choisit dans une liste.

    s = Savoir()                       ce que sait un peuple
    quinzaine(s, contexte, rng, date)  deux semaines : pratiquer, repandre, inventer, copier, oublier ; rend les faits

Module de simulation : jamais pygame, aucun hasard hors du rng donne.
"""
from __future__ import annotations

import math
import zlib
from dataclasses import dataclass, field
from typing import NamedTuple

from src.kora.gestes import APRES, CONTRE, FOYERS, GESTES, JAMAIS, MATIERES, NU, PAS_AU_BOUT, PAS_POUR, PENCHANTS, SEULEMENT, SOURCES, TENUES, USAGES, Geste

LONG = 9  # gestes d'une chaine, au plus
MONTE, OUBLIE = 0.05, 0.010  # par quinzaine : la maitrise suit les mains (vite a la hausse, lentement a la baisse)
NEUVE = 0.03  # la part des mains qui essaient une chose neuve
MORTE = 0.012  # en dessous, elle n'est plus pratiquee
PENTE = 0.30  # combien vite la meilleure chaine se repand, par quinzaine et par niveau d'ecart
GAGNE = 0.12  # combien vite une facon gagne tout le metier, par quinzaine
PEINE = 0.45  # ce que coute un geste que personne ne fait...
MAINS = 6.0  # ...et combien de mains le rendent deux fois moins cher
SEUIL = 0.08  # ce qu'il faut gagner pour qu'on s'y mette
CURIEUX = 0.05  # la part des idees perdantes que l'on garde quand meme un temps : le jouet, l'ornement, le rite
PERTE = 0.7  # jusqu'a combien elles peuvent perdre
OUBLI_IDEE = 260  # quinzaines avant de reessayer la meme idee (dix ans, dans un petit metier ; UN_METIER : la part des mains au-dela de laquelle on y revient plus tot)
UN_METIER, PRESQUE, BIENTOT = 0.08, 0.25, 52  # refusee de peu (a tant pres), elle revient dans deux ans
APPRIS = 104  # quatre ans
REPOS = 130  # ce que l'on vient de laisser ne revient pas avant cinq ans (un champ engraisse, repris treize fois en 44 ans)
AIDE = 4.0  # une aide rend de moins en moins : sans cela les aides s'aident en rond et les nombres partent a l'infini (le critique, 2026-12-29)
# CE QUI DEVIENT POSSIBLE S'ESSAIE (le sixieme joueur neuf, 2026-12-29 : « j'ai suivi le conseil jusqu'a 100 %, et rien n'est venu »). Mesure : sur 304 gestes
# annonces et devenus possibles, 18 % etaient sus un an apres, 26 % trois ans apres. ESSAYE : la chance par quinzaine, dans un grand metier (trois mois) ;
# TENIR : ce qui a ete possible le reste, meme si l'on fait un peu moins bien ; REJUGE : quinzaines avant de juger de nouveau ; BOUTS : on regarde ce que l'on fait le plus.
ESSAYE, TENIR, REJUGE, BOUTS = 0.16, 0.90, 130, 10
ESSAIS = 8.0  # idees essayees par quinzaine, pour un peuple de 150
PROMET = 1.0  # a quel point on juge un geste neuf sur ce qu'il donnera (0 : sur le premier essai ; 1 : sur la main que ce metier aura)
PLEIN = 2.0  # la maitrise a partir de laquelle un geste donne toute sa grandeur
FOULE = 0.6  # un grand metier trouve plus que sa part (les idees se rencontrent) : part des mains x mains ** FOULE
REFAIRE = 0.05  # generations nouvelles par quinzaine, pour un peuple de 150 (une ou deux par an)
MUR = 1.6  # la maitrise qu'il faut aux deux gestes pour n'en faire qu'un
MURE, PLUS_MURE = 1.3, 0.30  # la maitrise qu'il faut pour refaire un geste, et ce qu'il en faut de plus a chaque generation
MIEUX, OUVRE = 0.13, 0.07  # ce qu'une generation ajoute a ce que le geste rend, et a la grandeur qu'il atteint
SOUDER = 0.030  # specialites neuves par quinzaine, pour un peuple de 150 (moins d'une par an)
SOUDE, HAUT, RARE = 0.55, 0.16, 0.8  # ce que vaut le tour de main, le cran de plus dans la grandeur atteinte, et le prix (des mains en plus)
MORCEAUX = 5  # gestes d'une specialite, au plus
SIMPLE = 0.80  # combien de mains il faut encore quand on l'a rendu plus simple a faire
COPIE = 4.0  # les choses que l'on voit faire chez un voisin en deux semaines, si l'on vivait avec lui
AN = 26  # quinzaines
COUTUME = 0.006  # par quinzaine : la coutume suit la vie que l'on mene (six ou sept ans)
VIRAGE = 0.1  # au-dela, un peuple change de vie, et laisse ce qui ne va plus avec (mue)
MUER, QUITTE = 2.5, 0.5  # ce qu'un peuple qui change de vie essaie en plus ; combien vite il quitte ce qui ne lui va plus
PASSE = 0.35  # ce qui passe de la qualite d'une chose a la suivante (de belles betes ne font pas une meilleure loi)
LOURD = 0.06  # ce que pese chaque geste d'une chaine : l'inutile s'en va
USURE = 0.75  # chaque geste de plus dans une chaine rapporte moins que le precedent
VIE = 2.0  # combien le genre de vie change ce que vaut un geste
STYLE = 1.0  # combien on essaie d'abord ce que beaucoup de mains font deja


# CE QUE L'ON CHERCHE EN REFAISANT UNE CHOSE : (le penchant de la vie qui y pousse, combien il y pousse).
TRAITS = {"puissant": (("guerre", 1.5),), "leger": (("mobile", 1.6),), "simple": (("foule", 0.8), ("echange", 1.2)), "precis": (("sacre", 1.0), ("mobile", -0.8), ("foule", 0.3))}


def _pese(h: float) -> float:
    """Le poids d'un bout tenu par h mains, quand on cherche quoi essayer."""
    return min(3.0, 0.3 + h / 10.0) * (1.0 + h / 10.0) ** STYLE


# UN GESTE DIFFICILE (le plus haut seuil qu'il veut) s'apprend lentement, et il faut du monde pour le tenir.
DUR = {l: max(0.0, max(x.veut.values(), default=0.0) - 1.0) for l, x in GESTES.items()}
MONDE = {l: 2.0 ** (d / 1.6) for l, d in DUR.items()}  # combien de fois plus de mains
HOTES = {**{g: x.places for g, x in GESTES.items()}, **{u: x.places for u, x in USAGES.items()}}
assert len(HOTES) == len(GESTES) + len(USAGES)
_REND = {**{g: x.sort for g, x in SOURCES.items()}, **{g: x.rend for g, x in GESTES.items()}}
_RANG = {g: i for i, g in enumerate(GESTES)}

# UNE SPECIALITE est un geste neuf, ne de deux gestes que l'on fait toujours l'un apres l'autre : son nom dit ses morceaux
# (« charbon+souffler »), donc tout le reste s'en deduit et rien n'est a sauver. GESTES reste la liste ecrite ; _G y ajoute ce qui nait.
_G: dict = dict(GESTES)
_MORCEAUX: dict = {}


def _forge(l: str) -> None:
    """Range une specialite dans les tables (toujours la meme pour le meme nom)."""
    m = tuple(l.split("+"))
    a, b = GESTES[m[0]], GESTES[m[-1]]
    _MORCEAUX[l] = m
    _G[l] = Geste(a.prend, b.rend, 0.0, {}, {}, {}, "", ", ".join(GESTES[x].dit for x in m))
    DUR[l] = max(DUR[x] for x in m) + RARE * (len(m) - 1)
    MONDE[l] = 2.0 ** (DUR[l] / 1.6)
    HOTES[l], _REND[l], _RANG[l] = {}, b.rend, _RANG[m[0]]


def existe(l: str) -> bool:
    if l not in _REND and "+" in l and all(x in GESTES for x in l.split("+")):
        _forge(l)
    return l in _REND


_PLAT: dict = {}


def plat(ch: tuple) -> tuple:
    """La chaine, geste par geste : les specialites ouvertes."""
    if not _MORCEAUX:
        return ch
    got = _PLAT.get(ch)
    if got is None:
        if len(_PLAT) > 40000:
            _PLAT.clear()
        got = _PLAT[ch] = tuple(x for l in ch for x in _MORCEAUX.get(l, (l,)))
    return got


def ordonne(ch: tuple) -> tuple:
    """Des gestes sur la MEME chose n'ont pas d'ordre qui compte (_suite) : toujours celui de GESTES, sinon le meme travail passe pour une invention."""
    out, i = [ch[0]], 1
    while i < len(ch):
        j = i + 1
        while j < len(ch) and _REND[ch[j]] == _REND[ch[i]]:
            j += 1
        k = i if _REND[ch[i - 1]] == _REND[ch[i]] else i + 1  # le premier fait naitre la chose : il reste devant
        out += list(ch[i:k]) + sorted(ch[k:j], key=_RANG.get)
        i = j
    return tuple(out)


def rend(ch: tuple) -> str:
    """Ce que donne une chaine (source, geste, geste...)."""
    return _REND[ch[-1]]


@dataclass
class Technique:
    """Une chaine, pour un usage : une filiere."""

    n: int
    usage: str
    chaine: tuple
    parent: int = 0
    ne: int = 0
    d_ou: str = "origine"  # geste, moins, naissance, source, ailleurs, copie
    quoi: str = ""  # le geste ou la source qui est neuf ici
    venu: str = ""  # l'usage d'ou vient l'idee ("" : du metier meme)
    part: float = NEUVE
    pic: float = 0.0
    gen: int = 1
    morte: int = 0
    jouet: bool = False  # gardee sans qu'elle serve encore
    effet: tuple = ()  # ((metier, %), ...) : ce qu'elle change quand tous s'y sont mis
    nom: str = ""  # SON NOM DE NAISSANCE, et sa phrase (arbre.nommer) : le passe ne change pas quand les betes ou les gens changent
    dit: str = ""
    ici: str = ""  # POURQUOI CHEZ EUX, le jour de sa naissance : « chevaux +mobile » (la matiere rare, le genre de vie)
    jadis: str = ""  # son nom de naissance, si sa matiere a manque depuis (arbre.renommer)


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
    fin: int = 0  # quand une autre l'a remplacee (elle est alors dans Savoir.passees)
    effet: tuple = ()
    nom: str = ""  # SON NOM DE NAISSANCE, et sa phrase (arbre.nommer) : le passe ne change pas quand les betes ou les gens changent
    dit: str = ""
    ici: str = ""  # POURQUOI CHEZ EUX, le jour de sa naissance : « chevaux +mobile » (la matiere rare, le genre de vie)
    laisse: str = ""  # POURQUOI ON L'A LAISSEE en changeant de vie : « +cultiver » (plus de champs), « -foule » (ce_qui_change, arbre.CHANGE)
    jadis: str = ""  # son nom de naissance, si sa matiere a manque depuis (arbre.renommer)
    allait: float = 0.0  # et combien elle allait a leur vie, ce jour-la (retrouvables)
    sur: int = 0  # n de la technique ou elle est nee : le passe ne change pas de branche (le septieme joueur neuf : « Prières devant le feu » en a change)


@dataclass
class Generation:
    """LE MEME GESTE, REFAIT MEILLEUR : bien connu, tenu par assez de mains, il change de generation (l'arc, puis l'arc plus puissant)."""

    n: int
    geste: str
    gen: int  # la 2e, la 3e...
    trait: str  # ce que l'on a cherche a gagner (TRAITS) : la vie que l'on mene en decide
    usage: str  # le metier qui l'a refait
    ne: int
    sur: int = 0  # le n de la technique ou de la facon ou il se voit le plus
    d_ou: str = "mains"  # mains, copie
    effet: tuple = ()


@dataclass
class Specialite:
    """UN GESTE NEUF, ne pendant la partie : des gens ne font plus que cela (inventer._souder)."""

    n: int
    geste: str  # « charbon+souffler »
    usage: str
    ne: int
    sur: int = 0
    d_ou: str = "mains"
    effet: tuple = ()


@dataclass
class Savoir:
    techniques: list = field(default_factory=list)
    facons: dict = field(default_factory=dict)  # {hote: {sorte: Facon}}
    maitrise: dict = field(default_factory=dict)  # {geste: 0 a 5}
    mains: dict = field(default_factory=dict)  # {geste: combien de gens le font}
    apport: dict = field(default_factory=dict)  # {geste: ce qu'il ajoute a une chaine, entre ces mains}
    appris: dict = field(default_factory=dict)  # {geste: l'usage ou il a ete appris}
    vues: dict = field(default_factory=dict)  # {idee (son nombre): date} : essayee il y a peu
    suivant: int = 1
    passees: list = field(default_factory=list)  # les facons remplacees (l'arbre les montre encore)
    # Ce que le jeu y range (arbre.py) : ce que font les gens, ce qu'ils faisaient il y a un an, ce que rend chaque metier.
    direction: dict = field(default_factory=dict)
    avant: dict = field(default_factory=dict)
    rend: dict = field(default_factory=dict)
    hier: dict = field(default_factory=dict)  # au debut de l'annee : {"rend", "pays", "vie", "gens", "maitrise", "reines"} : ce qui a monte, baisse, et pourquoi (arbre_lu)
    acquis: dict = field(default_factory=dict)  # {metier: ce qu'il avait deja, dans une partie d'avant l'arbre}
    refaits: dict = field(default_factory=dict)  # {geste: [Generation, ...]}
    specialites: dict = field(default_factory=dict)  # {geste neuf: Specialite}, dans l'ordre ou elles sont nees
    coutume: dict = field(default_factory=dict)  # {penchant: -1 a 1} : la vie que l'on mene depuis des annees
    semes: list = field(default_factory=list)  # les savoirs recus d'ailleurs, deja mis dans les mains
    ouverts: tuple = ()  # ((ancien savoir, la date ou ses mains l'ont ouvert), ...) : les douze derniers
    vise: tuple = ()  # (le metier que le chef encourage, combien de savoirs avait ce peuple ce jour-la, les gestes de chaque jour depuis) : arbre._tenir_la_barre
    voulu: dict = field(default_factory=dict)  # {metier: combien d'annees le chef l'a encourage ; elles s'effacent comme elles sont venues} (arbre.TENU)
    prets: dict = field(default_factory=dict)  # {geste que personne ne fait encore: la date ou il est devenu possible}
    juges: dict = field(default_factory=dict)  # {geste: la date ou on l'a essaye, sans suite}
    tenus: list = field(default_factory=list)  # les anciens savoirs dont les mains ont deja tenu tous les gestes (arbre.marquer) : cela ne se defait pas


class Contexte(NamedTuple):
    """LA SITUATION d'un peuple : combien ils sont, ce qu'ils font, ce que donne leur terre, qui ils rencontrent."""

    gens: float
    direction: dict  # {usage: la part des mains}
    pays: frozenset  # bois, eau_vive, vent, rive, terre, gibier...
    matieres: dict  # {propriete: (valeur, nom)}
    voisins: tuple = ()  # ((Savoir, force du contact 0 a 1), ...)
    vie: dict = {}  # le genre de vie, {penchant: -1 a 1} (vie_de)
    nature: dict = {}  # {geste: ce que la planete en fait, autour de 1}
    contre: dict = {}  # {usage: {sorte: fois}} : ce que valent mes armes contre SES defenses, mes defenses contre SES armes (en_face)
    habitude: dict = {}  # la vie que l'on mene depuis des annees (Savoir.coutume) ; vide : la meme (sied)
    ici: frozenset = frozenset()  # ce que donne la terre ou ils sont CE MOIS-CI (loin_d_ici) ; vide : comme pays

    def bras(self, usage: str) -> float:
        return 0.5 * self.gens * self.direction.get(usage, 0.0)


# ----------------------------------------------------------------------------------------------------------------------
# LA NATURE REPOND
# ----------------------------------------------------------------------------------------------------------------------


TENU = 0.5  # la maitrise a partir de laquelle on tient assez de betes pour en tirer la laine


def matieres_de(pays, s=None) -> dict:
    """{propriete: (la meilleure valeur ici, la matiere)}. s : ce que ce peuple sait (la laine vient des betes que l'on garde : TENUES)."""
    out: dict = {}
    for nom, (props, ou) in MATIERES.items():
        if ou and ou not in pays or s is not None and nom in TENUES and max(s.maitrise.get(l, 0.0) for l in TENUES[nom]) < TENU:
            continue
        for p, v in props.items():
            if v > out.get(p, (0.0, ""))[0]:
                out[p] = (v, nom)
    return out


# CE QUI FAIT CHAQUE PENCHANT : la part des efforts, metier par metier (vie_de), et donc ce qui le change (ce_qui_change).
FAIT_LA_VIE = {
    "mobile": {"elever": 1.0, "chasser": 0.7, "cultiver": -1.0, "batir": -0.5, "garder": -0.5}, "guerre": {"frapper": 1.0, "proteger": 1.0},
    "echange": {"echanger": 1.0, "porter": 0.7}, "sacre": {"croire": 1.0, "retenir": 0.7, "accorder": 0.4}, "eau": {"pecher": 1.0},
}


def ce_qui_change(penchant: str, monte: bool, direction: dict, avant: dict) -> str:
    """« +cultiver » : le metier qui a le plus fait bouger ce penchant, dans ce sens ("" : aucun). « Ils marchent moins », dit d'un peuple qui vient
    d'envoyer cent personnes au loin (le dixieme joueur neuf, 2026-12-30) : ce n'est pas la marche qui compte, c'est ce a quoi l'on s'applique ; et cela,
    le joueur le voit a gauche de l'ecran."""
    lot = [((x if monte else -x) * (direction.get(u, 0.0) - avant.get(u, 0.0)), u) for u, x in FAIT_LA_VIE.get(penchant, {}).items()]
    x, u = max(lot, default=(0.0, ""))
    return ("+" if direction.get(u, 0.0) > avant.get(u, 0.0) else "-") + u if x > 0.002 else ""


def vie_de(direction: dict, gens: float) -> dict:
    """LE GENRE DE VIE d'apres ce que font les gens : des penchants, de -1 a 1 (0 : comme tout le monde) ; « eau » va de 0 a 1.
    Les milieux et les largeurs sont ceux des peuples de deux vraies parties (ans 6 a 21, 2026-12-29)."""
    d = {u: direction.get(u, 0.0) for u in USAGES}

    def p(x, moyen, large):
        return math.tanh((x - moyen) / large)
    f = {k: sum(x * d[u] for u, x in lot.items()) for k, lot in FAIT_LA_VIE.items()}
    return {
        "mobile": p(f["mobile"], 0.05, 0.14),
        "guerre": p(f["guerre"], 0.08, 0.08),
        "echange": p(f["echange"], 0.08, 0.08),
        "sacre": p(f["sacre"], 0.13, 0.07),
        "foule": p(math.log10(max(1.0, gens) / 300.0), 0.0, 0.7),
        "eau": max(0.0, p(f["eau"], 0.10, 0.10)),  # quinze ans de peche ne donnaient aucune invention de la mer (le cinquieme joueur neuf, 2026-12-29)
    }


_MOYEN: dict = {}
_DERNIERE: tuple = ({}, {})  # la derniere vie demandee, et sa table : un peuple pose mille fois la meme question


def convient(l: str, vie: dict) -> float:
    """Ce que vaut ce geste pour la vie que l'on mene (1 : ni plus ni moins). La vie dit CE QUI vaut la peine, pas COMBIEN on produit : on
    divise par la moyenne de tous les gestes pour cette vie (sans quoi la vie sur place rend meilleur en tout)."""
    global _DERNIERE
    if vie is _DERNIERE[0]:
        return _DERNIERE[1][l]
    cle = tuple(vie.values())
    v = _MOYEN.get(cle)
    if v is None:
        if len(_MOYEN) > 300:
            _MOYEN.clear()
        v = {g: _brut(g, vie) for g in GESTES}
        m = sum(v.values()) / len(v)
        v = _MOYEN[cle] = {g: x / m for g, x in v.items()}
    _DERNIERE = (vie, v)
    return v[l]


_SIED: tuple = ({}, {}, {})


def sied(l: str, c: Contexte) -> float:
    """CE QUE RAPPORTE CE GESTE A CES GENS : la vie d'aujourd'hui, ou celle dont ils ont l'habitude, la meilleure des deux. On n'oublie pas comment
    secher la viande le jour ou l'on plante sa hutte : un peuple qui fondait son village perdait d'un coup 15 a 45 % de TOUS ses metiers, et les
    reserves qu'il encourageait passaient de +8 a +3 semaines (le quatrieme joueur neuf, 2026-12-29). L'habitude suit la vie en six ou sept ans."""
    global _SIED
    if c.vie is not _SIED[0] or c.habitude is not _SIED[1]:
        a, b = ({g: convient(g, v) for g in GESTES} for v in (c.vie, c.habitude or c.vie))
        _SIED = (c.vie, c.habitude, {g: max(x, b[g]) for g, x in a.items()})
    return _SIED[2][l]


def _brut(l: str, vie: dict) -> float:
    x = PENCHANTS.get(l)
    return max(0.15, 1.0 + VIE * sum(k * vie.get(p, 0.0) for p, k in x.items())) if x else 1.0


_DONNE: dict = {}


def _donne(l: str) -> dict:
    """Jusqu'ou mene un geste. Une specialite va un cran plus loin que ses morceaux : c'est ce qui ouvre la suite."""
    if l not in _MORCEAUX:
        return GESTES[l].donne
    got = _DONNE.get(l)
    if got is None:
        m = _MORCEAUX[l]
        got = _DONNE[l] = {}
        for x in m:
            for g, v in GESTES[x].donne.items():
                got[g] = max(got.get(g, 0.0), v * (1.0 + HAUT * (len(m) - 1)))
    return got


def grandeurs(s: Savoir) -> dict:
    """Jusqu'ou ce peuple va, grandeur par grandeur : ce que donnent les gestes qu'il tient vraiment."""
    out = dict(NU)
    for l, m in s.maitrise.items():
        k = 1.0 + OUVRE * sum(1.6 if x.trait == "precis" else 1.0 for x in s.refaits[l]) if l in s.refaits else 1.0
        for g, v in _donne(l).items():
            v *= k * min(1.0, m / PLEIN)
            if v > out[g]:
                out[g] = v
    return out


def sans(l: str, c: Contexte) -> str:
    """Ce que la terre refuse a ce geste ("" : rien)."""
    if l in _MORCEAUX:
        return next((n for n in (sans(x, c) for x in _MORCEAUX[l]) if n), "")
    x = GESTES[l]
    if x.pays and x.pays not in c.pays:
        return "pays:" + x.pays
    if x.mat and x.mat not in c.matieres:
        return "matiere:" + x.mat
    return ""


def loin_d_ici(l: str, c: Contexte) -> str:
    """CE QUE L'ON N'A JAMAIS FAIT S'ESSAIE LA OU L'ON EST. « La voile, 100 %, tout est prêt », en pleine steppe, onze semaines apres la riviere : la terre se
    souvient un an de ce que l'on y a vu (l'eau), et la steppe apportait le vent (le douzieme joueur neuf, 2026-12-30). "" : rien ne s'y oppose."""
    x = GESTES[l]
    p = "rive" if x.rend == "nage" else x.pays
    # Un bateau sans eau, jamais, meme quand la terre l'a oubliee : « Son idée fait son chemin : le balancier », apres un an de savane (le meme).
    return "pays:" + p if c.ici and p not in c.ici and (p in c.pays or p == "rive") else ""


def manque(l: str, c: Contexte, gr: dict, marge: float = 1.0) -> str:
    """Pourquoi ce geste est impossible ici ("" : il ne l'est pas)."""
    non = sans(l, c)
    if non:
        return non
    for m in _MORCEAUX.get(l, (l,)):
        for g, v in GESTES[m].veut.items():
            if gr[g] < marge * v:
                return "grandeur:" + g
    return ""


_DROIT: dict = {}


def droit(ch: tuple) -> bool:
    """Cette suite a-t-elle un sens ? (gestes.APRES)"""
    got = _DROIT.get(ch)
    if got is None:
        if len(_DROIT) > 40000:
            _DROIT.clear()
        cle, ch = ch, plat(ch)
        got = _DROIT[cle] = len(set(ch)) == len(ch) and all((l not in APRES or any(x in APRES[l] for x in ch[:i])) and (l not in JAMAIS or not any(x in JAMAIS[l] for x in ch[:i])) for i, l in enumerate(ch))
    return got


def peut(s: Savoir, c: Contexte, gr: dict, l: str) -> bool:
    """Un geste que l'on fait deja n'a plus de seuil ; la terre, elle, peut toujours dire non."""
    if l not in _MORCEAUX and s.maitrise.get(l, 0.0) <= 0.05 and loin_d_ici(l, c):
        return False
    return not (sans(l, c) if s.maitrise.get(l, 0.0) > 0.3 else manque(l, c, gr, TENIR if s.prets.get(l, 0) > 0 else 1.0))


def tient(s: Savoir, c: Contexte, gr: dict, ch: tuple) -> bool:
    p = SOURCES[ch[0]].pays
    return (not p or p in c.pays) and all(peut(s, c, gr, l) for l in ch[1:])


def _refait(lot: list, vie: dict) -> float:
    """Ce que valent ses generations. Une chose legere vaut plus pour qui bouge, une chose puissante pour qui se bat."""
    v = 1.0
    for x in lot:
        v += MIEUX * (1.6 if x.trait == "puissant" else 1.0 + 0.8 * vie.get("mobile", 0.0) if x.trait == "leger" else 0.8)
    return v


def monde(s: Savoir, l: str) -> float:
    """Combien de fois plus de mains il faut a ce geste (le refaire plus simple en demande moins)."""
    return MONDE[l] * SIMPLE ** sum(x.trait == "simple" for x in s.refaits[l]) if l in s.refaits else MONDE[l]


def _seul(s: Savoir, c: Contexte, l: str, h: float = 0.0) -> float:
    """Ce qu'ajoute un geste, places vides. Un geste neuf : la main d'un debutant (0,8), ou celle que h mains promettent d'avoir."""
    if l in _MORCEAUX:  # le tour de main de ceux qui ne font plus que cela
        n = len(_MORCEAUX[l])
        m = max(s.maitrise.get(l, 0.0), 0.8, PROMET * min(3.0, math.log2(1.0 + h / (3.0 * MONDE[l]))))
        return SOUDE * (n - 1) * sum(sied(x, c) for x in _MORCEAUX[l]) / n * (0.35 + 0.65 * min(1.0, m / 3.0) + 0.08 * max(0.0, m - 3.0))
    x = GESTES[l]
    q = 1.0 if not x.mat else c.matieres[x.mat][0] if x.mat in c.matieres else 0.0
    m = max(s.maitrise.get(l, 0.0), 0.8, PROMET * min(3.0, math.log2(1.0 + h / (3.0 * monde(s, l)))))
    k = _refait(s.refaits[l], c.vie) if l in s.refaits else 1.0
    return k * x.gain * c.nature.get(l, 1.0) * sied(l, c) * (0.35 + 0.65 * min(1.0, m / 3.0) + 0.08 * max(0.0, m - 3.0)) * (0.25 + 0.75 * q)


def niveau(s: Savoir, c: Contexte, ch: tuple, h: float = 0.0) -> float:
    """Ce que donne une chaine entre ces mains, ici."""
    ap = s.apport
    v, sorte, lot = SOURCES[ch[0]].niveau, SOURCES[ch[0]].sort, []
    for l in ch[1:]:
        for g in _MORCEAUX.get(l, (l,)):
            x = ap[g] if g in ap else _seul(s, c, g, h)
            if _REND[g] != sorte:
                v, sorte, lot = 1.0 + PASSE * (v + _suite(lot) - 1.0), _REND[g], [x]
            else:
                lot.append(x)
        if l in _MORCEAUX:
            v += ap[l] if l in ap else _seul(s, c, l, h)
    return v + _suite(lot)


def _suite(lot: list) -> float:
    """Des gestes sur la meme chose : le meilleur compte en entier, les autres de moins en moins."""
    if len(lot) < 2:
        return lot[0] if lot else 0.0
    v, k = 0.0, 1.0
    for x in sorted(lot, reverse=True):
        v += k * x
        k *= USURE
    return v


def aide(s: Savoir, c: Contexte, hote: str) -> float:
    """Ce que valent les places remplies d'un geste ou d'un usage."""
    places = HOTES[hote]
    v = 0.0
    for q, f in s.facons.get(hote, {}).items():
        n = niveau(s, c, f.chaine)
        if f.part < 1.0:
            n = f.part * n + (1.0 - f.part) * (niveau(s, c, f.avant) if f.avant else 0.0)
        v += places[q] * AIDE * math.log(1.0 + n / AIDE)
    return v


def _porte(s: Savoir, c: Contexte, l: str) -> float:
    """CE QU'AJOUTE UN GESTE, avec ses aides. Un geste qui ne va pas a la vie que l'on mene tire peu de ses aides : sans cela, un peuple de guerriers
    gardait le conseil des anciens pour ses beaux comptes (2026-12-29)."""
    return _seul(s, c, l) + aide(s, c, l) * (1.0 if l in _MORCEAUX else min(1.0, sied(l, c)))


def peine(s: Savoir, gestes, h: float) -> float:
    """TENIR CES GESTES : presque rien s'ils sont deja dans les mains de tous, cher s'il faut les entretenir pour cela seul."""
    return sum(LOURD + PEINE / (1.0 + max(h, s.mains.get(l, 0.0)) / (MAINS * monde(s, l))) for l in gestes)


def valeur(s: Savoir, c: Contexte, usage: str, ch: tuple) -> float:
    """Ce que vaut une chaine pour un usage (l'aide de l'usage est la meme pour toutes : elle n'y est pas)."""
    q = rend(ch)
    return USAGES[usage].prend[q] * (c.contre[usage].get(q, 1.0) if usage in c.contre else 1.0) * niveau(s, c, ch, c.bras(usage)) - peine(s, ch[1:], c.bras(usage))


def en_face(autre: Savoir) -> dict:
    """Contexte.contre, face a ce peuple-la : son arme et sa defense principales decident de ce que valent les notres."""
    out = {}
    for u, chez_lui in (("frapper", "proteger"), ("proteger", "frapper")):
        t = reine(autre, chez_lui)
        if t is not None and rend(t.chaine) in CONTRE[u]:
            out[u] = CONTRE[u][rend(t.chaine)]
    return out


# ----------------------------------------------------------------------------------------------------------------------
# DEUX SEMAINES
# ----------------------------------------------------------------------------------------------------------------------


# CE QUI N'EST PLUS DANS LA CHOSE : la pirogue est nee du radeau, elle n'a plus de troncs a lier (« Radeau lié à la corde tressée », 65 % de pecheurs en
# pirogue : le septieme joueur neuf, 2026-12-29).
_DEPASSE = {"radeau": {"coque"}, "coracle": {"coque", "border"}}


def pieces(ch: tuple) -> list:
    """Les gestes d'une chaine que l'on peut encore aider : ce qui reste dans la chose faite."""
    p = plat(ch)[1:]
    # Ce que l'on faisait avant le geste depasse ne servait qu'a lui (« Pirogue : on prépare une peau, on la tend, on creuse une coque » : le huitieme joueur).
    k = max((i + 1 for i, l in enumerate(p) if l in _DEPASSE and _DEPASSE[l] & set(p)), default=0)
    return p[k:]


def _n(s: Savoir) -> int:
    s.suivant += 1
    return s.suivant - 1


def _apprend(s: Savoir, ch: tuple, usage: str) -> None:
    for x in ch[1:]:
        for l in (x, *_MORCEAUX.get(x, ())):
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


def gestes_du_metier(s: Savoir, usage: str) -> set:
    """Ce que font les mains de ce metier, et de ceux qui le fournissent."""
    lot = [t.chaine for t in s.techniques if t.usage == usage and not t.morte] + [f.chaine for h in s.facons.values() for f in h.values() if f.usage == usage]
    return {l for ch in lot for l in plat(ch)[1:]}


def a_qui(s: Savoir, c: Contexte, l: str) -> list:
    """OU CE GESTE NAITRAIT CHEZ EUX, le plus probable d'abord : [(poids, metier)]. Le meme tirage que _idee : un metier trouve en proportion de ses
    efforts, sur sa chaine ou sur une place d'un de ses gestes. Le conseil disait « encourager la chasse » pour le four, le moulin et la charpente
    (le quatrieme joueur neuf, 2026-12-29)."""
    x = GESTES[l]
    bouts = bouts_de(s, c)
    chaines = [b + (l,) for q in x.prend for b in bouts.get(q, {}) if l not in plat(b)]
    if not chaines:
        return []
    out = {}
    for t in s.techniques:
        if t.morte or not (mains := c.direction.get(t.usage, 0.0) * t.part):
            continue
        us, w = USAGES[t.usage], 0.0
        if x.rend in us.prend and any(_va(t.usage, ch) for ch in chaines):
            w += 0.9 * us.prend[x.rend] / sum(us.prend.values())
        siens = [(1.5, t.usage)] + [(1.0, g) for g in plat(t.chaine)[1:]]
        for k, hote in siens:
            p = HOTES[hote].get(x.rend, 0.0)
            if p and any(hote not in plat(ch) and _sert(hote, x.rend, ch) for ch in chaines):
                w += 0.3 * k / sum(e for e, _h in siens) * p / sum(HOTES[hote].values())
        if w:
            out[t.usage] = out.get(t.usage, 0.0) + mains * w
    return sorted(((v, u) for u, v in out.items()), key=lambda e: (-e[0], e[1]))


def pour_atteindre(s: Savoir, grandeur: str, v: float) -> dict:
    """{geste que l'on fait deja: la maitrise qu'il faudrait pour aller jusque-la} : mieux faire, sans rien inventer (grandeurs)."""
    out = {}
    for l in s.maitrise:
        k = 1.0 + OUVRE * sum(1.6 if x.trait == "precis" else 1.0 for x in s.refaits[l]) if l in s.refaits else 1.0
        plein = k * _donne(l).get(grandeur, 0.0)
        if plein >= v:
            out[l] = PLEIN * v / plein
    return out


def mains_de(s: Savoir, c: Contexte) -> dict:
    """{geste: combien de gens le font}. Un metier fait travailler ceux qui le fournissent (les facons)."""
    mains: dict = {}
    for t in s.techniques:
        if not t.morte:
            h = c.bras(t.usage) * t.part
            for x in t.chaine[1:]:
                for l in (x, *_MORCEAUX.get(x, ())):
                    mains[l] = mains.get(l, 0.0) + h
    for hote, lot in s.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        for q, f in lot.items():
            for ch, p in ((f.chaine, f.part), (f.avant, 1.0 - f.part)):
                for x in ch[1:]:
                    for l in (x, *_MORCEAUX.get(x, ())):
                        mains[l] = mains.get(l, 0.0) + h * HOTES[hote][q] * p
    return mains


def tiendra(s: Savoir, l: str, mains: dict) -> float:
    """La maitrise ou menent tant de mains, a la longue."""
    return min(5.0, math.log2(1.0 + mains.get(l, 0.0) / (3.0 * monde(s, l))))


def pratiquer(s: Savoir, c: Contexte) -> None:
    """LES MAINS ENTRAINENT LES GESTES, et ce que personne ne fait se perd."""
    mains = mains_de(s, c)
    s.mains = {l: mains[l] for l in sorted(mains)}
    # Ce que le chef encourage ne se perd pas, le temps que les mains arrivent (le joueur neuf : « j'encourage, et la barre baisse »).
    gardes = gestes_du_metier(s, s.vise[0]) if s.vise else ()
    for l, x in list(s.maitrise.items()):
        but = tiendra(s, l, mains)
        but = max(but, x) if l in gardes else but
        s.maitrise[l] = x = x + (MONTE / (1.0 + DUR[l]) if but > x else OUBLIE) * (but - x)
        if x < 0.05:
            del s.maitrise[l]
            s.facons.pop(l, None)
            s.refaits.pop(l, None)  # ce que l'on ne fait plus se perd, ses generations avec
            if s.specialites.pop(l, None):
                _defait(s, l)
    neuf = {l: _porte(s, c, l) for l in s.maitrise}
    s.apport = neuf


def mue(s: Savoir, c: Contexte) -> float:
    """COMBIEN CE PEUPLE CHANGE DE VIE en ce moment (0 : il vit comme avant ; 1 : tout a change)."""
    return min(1.5, sum(abs(x - s.coutume.get(p, x)) for p, x in c.vie.items() if p != "foule") / 2.0)


def _ne_va_plus(ch: tuple, vie: dict, avant: dict) -> str:
    """CE QUI A CHANGE DANS LEUR VIE, et qui n'allait qu'a cette chose : « -mobile ». (« Vos gens s'en passent », de la cavalerie d'un peuple devenu
    paysan : ce n'etait pas une raison, dit le neuvieme joueur neuf, 2026-12-29.)"""
    lot = [(k * (vie.get(p, 0.0) - avant.get(p, 0.0)), p) for l in plat(ch)[1:] for p, k in PENCHANTS.get(l, {}).items()]
    x, p = min(lot, default=(0.0, ""))
    return ("+" if vie[p] > avant.get(p, 0.0) else "-") + p if x < 0.0 else ""


def _quitter(s: Savoir, c: Contexte, rng, date: int, m: float) -> None:
    """CHANGER DE VIE, C'EST AUSSI LAISSER : ce qui allait avec l'ancienne vie et qui va mal avec la nouvelle n'est plus entretenu."""
    if rng.random() >= QUITTE * m:
        return
    x = _tire(rng, menacees(s, c, date))
    if x:
        f = s.facons[x[0]].pop(x[1])
        p = _ne_va_plus(f.chaine, c.vie, {**c.vie, **s.coutume})
        f.fin, f.laisse = date, p and ce_qui_change(p[1:], p[0] == "+", c.direction, s.avant) or p or "?"
        f.allait = sum(convient(l, c.vie) for l in plat(f.chaine)[1:])
        s.passees.append(f)
        _repose(s, (*x, f.chaine), date)


def menacees(s: Savoir, c: Contexte, date: int) -> list:
    """CE QUI NE VA PLUS AVEC LEUR VIE, et qu'ils laisseront si elle continue ainsi : [(combien, (hote, sorte))]. L'ecran en previent (le dixieme joueur
    neuf, 2026-12-30 : « un avertissement avant l'abandon »).
    Pas ce qui vient de naitre (« Chasse à cheval : douze semaines de vie »), ni ce a quoi la vie REVIENT : ils laissaient leurs chants de bergers, faute
    de troupeaux, l'annee meme ou ils y retournaient, et l'ecran disait les deux."""
    avant, hier = {**c.vie, **s.coutume}, s.hier.get("vie", {})
    revient = {p for p, x in c.vie.items() if (x - hier.get(p, x)) * (x - avant[p]) < 0.0 and abs(x - hier.get(p, x)) > 0.02}
    # Et ce que le chef encourage y ramene : « plus de troupeaux : ils ont laissé la réserve en bois », quatre semaines apres le retour aux reserves (le onzieme joueur neuf).
    if s.vise:
        revient |= {p for p, fait in FAIT_LA_VIE.items() if fait.get(s.vise[0], 0.0) * (c.vie.get(p, 0.0) - avant.get(p, 0.0)) < 0.0}
    lot = []
    for hote, fs in s.facons.items():
        for q, f in fs.items():
            if date - f.ne < AN or hote in GESTES and GESTES[hote].exige == q:  # une place qui ne reste pas vide : on y met autre chose (_moyen)
                continue
            perd = sum(max(0.0, 1.0 - convient(l, c.vie) / convient(l, avant)) for l in plat(f.chaine)[1:]) - 0.25
            if perd > 0.0 and _ne_va_plus(f.chaine, c.vie, avant)[1:] not in revient:
                lot.append((perd, (hote, q)))
    return lot


REVIENT = 0.05  # de combien une chose laissee doit aller mieux avec leur vie que le jour ou ils l'ont laissee, pour qu'ils y reviennent


def retrouvables(s: Savoir, c: Contexte, date: int) -> list:
    """CE QU'ILS REPRENDRAIENT EN VIVANT AINSI : [(combien elle leur va mieux qu'avant, la chose laissee)], la plus utile d'abord. « Après un an de
    troupeaux, les nombres reviennent, la chasse à cheval et la cavalerie, non » (le onzieme joueur neuf, 2026-12-30) : changer de vie faisait laisser,
    et revenir a sa vie d'avant ne rendait rien. Une demi-annee au moins apres l'avoir laissee ; huit ans apres, on ne sait plus (REPRISE)."""
    avant, lot = {**c.vie, **s.coutume}, {}
    for f in s.passees:
        if f.laisse and AN // 2 <= date - f.fin < REPRISE and f.sorte not in s.facons.get(f.hote, {}) and (f.hote in USAGES or s.maitrise.get(f.hote, 0.0) > 0.1):
            gestes = plat(f.chaine)[1:]
            if all(s.maitrise.get(l, 0.0) > 0.1 for l in gestes):
                lot[f.hote, f.sorte] = f, gestes  # la derniere que l'on a eue la
    bien = {k: sum(convient(l, c.vie) for l in g) for k, (_f, g) in lot.items()}
    # MIEUX QUE LE JOUR OU ILS L'ONT LAISSEE, et non que leurs habitudes : un an de troupeaux, puis le retour aux reserves, et rien ne revenait (le onzieme
    # joueur neuf, 2026-12-30) ; en un an, les habitudes n'avaient pas bouge, et la vie retrouvee n'allait « pas mieux » qu'elles.
    mieux = {k: bien[k] - (f.allait or sum(convient(l, avant) for l in g)) for k, (f, g) in lot.items()}
    return sorted(((mieux[k], f) for k, (f, _g) in lot.items() if mieux[k] > REVIENT), key=lambda e: (-(e[1].effet[0][1] if e[1].effet else 0), -e[0], e[1].n))


def _retrouve(s: Savoir, c: Contexte, gr: dict, date: int) -> list:
    """LA VIE D'AVANT REVIENT, et ce qui allait avec elle. Une chose par saison ; elle garde son nom, et l'arbre montre le temps ou on l'avait laissee."""
    if date % 6:
        return []
    f = next((f for _x, f in retrouvables(s, c, date) if tient(s, c, gr, f.chaine)), None)
    if f is None:
        return []
    x = Facon(_n(s), f.hote, f.sorte, f.chaine, (), f.usage, date, "reprise", f.quoi, "", 0.5, f.gen, 0, f.effet, f.nom, f.dit, f.ici, "", f.sur)
    s.facons.setdefault(f.hote, {})[f.sorte] = x
    return [("retrouvee", x)]


def demande(ch: tuple, avec: Contexte, sans_elle: Contexte) -> bool:
    """Cette chaine demande-t-elle ce que l'un de ces deux mondes n'a plus ?"""
    p = SOURCES[ch[0]].pays
    return bool(p) and p in avec.pays and p not in sans_elle.pays or any(sans(l, sans_elle) and not sans(l, avec) for l in plat(ch)[1:])


REPRISE = 208  # quinzaines : apres huit ans, on ne sait plus refaire ce que la terre avait ote


def _reprend(s: Savoir, c: Contexte, gr: dict, par: dict, date: int) -> list:
    """LA MATIERE EST REVENUE : on reprend ce que l'on savait faire, on ne le reinvente pas. (Le huitieme joueur neuf, 2026-12-29 : un an dans une terre
    sans bois, et la pirogue de quatre ans d'efforts etait perdue pour de bon ; le bois revenu, plus rien ne la ramenait.)"""
    neuf = c.pays - set(s.hier.get("pays", c.pays))
    if not neuf:
        return []
    avant = c._replace(pays=c.pays - neuf)
    avant = avant._replace(matieres=matieres_de(avant.pays, s))

    def revient(ch, fin) -> bool:
        return 0 < fin and 0 < date - fin < REPRISE and demande(ch, c, avant) and all(s.maitrise.get(l, 0.0) > 0.1 for l in plat(ch)[1:]) and tient(s, c, gr, ch)
    out: list = []
    for f in list(s.passees):
        ici = s.facons.get(f.hote, {}).get(f.sorte)
        if f.fin and revient(f.chaine, f.fin) and (f.hote in USAGES or s.maitrise.get(f.hote, 0.0) > 0.1) and (ici is None or ici.part >= 1.0 and niveau(s, c, f.chaine) > niveau(s, c, ici.chaine)):
            s.passees.remove(f)
            if ici is not None:
                ici.fin = date
                s.passees.append(ici)
            f.fin, f.part, f.avant, f.laisse = 0, 1.0, (), ""
            s.facons.setdefault(f.hote, {})[f.sorte] = f
            out.append(("reprise", f))
    for t in s.techniques:
        lot = par.get(t.usage)
        if t.morte and lot and t.pic >= 0.02 and revient(t.chaine, t.morte) and not any(_meme(x.chaine, t.chaine) for x, _v in lot):
            v = valeur(s, c, t.usage, t.chaine)
            if v > sum(x.part * w for x, w in lot):
                t.morte, t.part = 0, 0.15
                lot.append([t, v])
                _norme(lot)
                out.append(("reprise", t))
    return out


def quinzaine(s: Savoir, c: Contexte, rng, date: int, elan: float = 1.0) -> list:
    """DEUX SEMAINES. Rend [(genre, Technique ou Facon)] : « nee », « reine » (la premiere de son metier), « facon », « perdue »."""
    faits: list = []
    pratiquer(s, c)
    gr = grandeurs(s)
    par: dict = {}
    for t in s.techniques:
        if not t.morte:
            par.setdefault(t.usage, []).append([t, valeur(s, c, t.usage, t.chaine) if tient(s, c, gr, t.chaine) else -1.0])
    faits += _reprend(s, c, gr, par, date)
    partages: list = []
    # LA MEILLEURE SE REPAND, de main en main, dans les mains du metier.
    for lot in par.values():
        if len(lot) == 1:
            continue
        reine = max(lot, key=lambda x: x[0].part)[0]
        moyen = sum(t.part * v for t, v in lot)
        for t, v in lot:
            t.part *= math.exp(max(-1.0, min(1.0, PENTE * (v - moyen))))
            # CE QUE L'ON VIENT D'ENSEIGNER A TOUS NE SE PERD PAS EN UN AN : « son idée fait son chemin : le filet avance », et le filet mourait
            # l'annee d'apres (le troisieme joueur neuf, 2026-12-29). Quelques-uns s'y tiennent le temps que les mains le tiennent.
            if t.d_ou == "recu" and date - t.ne < APPRIS and v >= 0.0:
                t.part = max(t.part, 0.15)
        _norme(lot)
        for x in list(lot):
            t = x[0]
            t.pic = max(t.pic, t.part)
            if t.part < MORTE and len(lot) > 1:
                t.morte = date
                _repose(s, (t.usage, "", t.chaine), date)
                lot.remove(x)
                faits.append(("perdue", t))
        _norme(lot)
        neuve = max(lot, key=lambda x: x[0].part)[0]
        if neuve is not reine:
            faits.append(("reine", neuve))
            partages.append((reine.chaine, neuve.chaine))
    for hote, lot in s.facons.items():
        for q, f in list(lot.items()):
            if not tient(s, c, gr, f.chaine):  # la terre a change : on revient a ce que l'on faisait
                f.fin = date
                s.passees.append(lot.pop(q))
                if f.avant and tient(s, c, gr, f.avant):
                    lot[q] = Facon(_n(s), hote, q, f.avant, (), f.usage, date, "retour", f.avant[-1], "", 1.0, f.gen)
            elif f.part < 1.0:
                f.part += GAGNE * f.part * (1.0 - f.part) + 0.004
                if f.part > 0.97:
                    if f.avant:
                        partages.append((f.avant, f.chaine))
                    f.part, f.avant = 1.0, ()
    for a, b in partages:
        _partage(s, a, b)
    # CHANGER DE VIE : on laisse ce qui ne va plus, et on essaie beaucoup plus de choses neuves.
    m = mue(s, c)
    if m > VIRAGE:
        _quitter(s, c, rng, date, m)
    faits += _retrouve(s, c, gr, date)
    for q, x in c.vie.items():
        s.coutume[q] = s.coutume.get(q, x) + COUTUME * (x - s.coutume.get(q, x))
    # INVENTER : plus il y a de mains a un metier, plus on y essaie.
    essais = elan * ESSAIS * (1.0 + MUER * m) * (min(c.gens, 2400.0) / 150.0) ** 0.5
    n = int(essais) + (rng.random() < essais % 1.0)
    metiers = [(c.direction[u] * (1.0 + c.bras(u)) ** FOULE, u) for u in sorted(par) if c.direction.get(u, 0.0) > 0]
    etabli = None
    for _ in range(n):
        u = _tire(rng, metiers)
        t = _tire(rng, [(x.part, x) for x, _v in par[u]])
        etabli = etabli or Etabli(s, c, gr)
        got = _idee(s, c, gr, rng, t, etabli, par[u], date)
        if got:
            faits.append(got)
    for hote in [h for h, lot in s.facons.items() if not lot]:  # une place videe garderait son rang ici, et le perdrait dans une partie rechargee
        del s.facons[hote]
    # CE QUI DEVIENT POSSIBLE S'ESSAIE.
    etabli = etabli or Etabli(s, c, gr)
    for l in _devenus_possibles(s, c, gr, etabli, date):
        if rng.random() < elan * ESSAYE:
            got = _essaie(s, c, gr, rng, l, etabli, par, date)
            if got:
                faits.append(got)
    # REFAIRE : un geste bien connu passe a la generation suivante.
    if rng.random() < elan * REFAIRE * (min(c.gens, 5000.0) / 150.0) ** 0.6:
        got = _refaire(s, c, rng, par, date)
        if got:
            faits.append(got)
    # UNE SPECIALITE NAIT : deux gestes que beaucoup font toujours l'un apres l'autre n'en font plus qu'un.
    if rng.random() < elan * SOUDER * (min(c.gens, 5000.0) / 150.0) ** 0.6:
        got = _souder(s, c, rng, par, date)
        if got:
            faits.append(got)
    # LE VOISIN : on copie ce dont on sait deja faire presque tout.
    for autre, force in c.voisins:
        vus = COPIE * force  # ce que l'on a l'occasion de voir faire en deux semaines
        for _ in range(int(vus) + (rng.random() < vus % 1.0)):
            etabli = etabli or Etabli(s, c, gr)
            got = _copie(s, autre, c, gr, rng, par, date, etabli)
            if got:
                faits.append(got)
    return faits


def _ou(s: Savoir, par: dict, c: Contexte, l: str) -> tuple:
    """Ou ce geste sert le plus : (le n de la technique ou de la facon, le metier)."""
    lot = [(c.bras(u) * t.part, t.n, u) for u, ts in par.items() for t, _v in ts if l in t.chaine or l in plat(t.chaine)]
    for hote, fs in s.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        lot += [(h * HOTES[hote][q] * f.part, f.n, f.usage) for q, f in fs.items() if l in f.chaine or l in plat(f.chaine)]
    return max(lot)[1:] if lot else (0, "")


def _refaire(s: Savoir, c: Contexte, rng, par: dict, date: int, l: str = "", trait: str = "", d_ou: str = "mains"):
    """UNE GENERATION DE PLUS d'un geste que beaucoup de mains tiennent bien. Ce que l'on cherche a y gagner vient de la vie que l'on mene."""
    if not l:
        lot = [((m - MURE - PLUS_MURE * len(s.refaits.get(g, ()))) * (1.0 + s.mains.get(g, 0.0)) ** 0.5, g) for g, m in s.maitrise.items() if g not in _MORCEAUX]
        l = _tire(rng, [x for x in lot if x[0] > 0])
        if l is None:
            return None
    n, usage = _ou(s, par, c, l)
    if not n:
        return None
    if not trait:
        trait = _tire(rng, [(max(0.1, 1.0 + sum(k * c.vie.get(p, 0.0) for p, k in x)), t) for t, x in TRAITS.items()])
    deja = s.refaits.setdefault(l, [])
    x = Generation(_n(s), l, len(deja) + 2, trait, usage, date, n, d_ou)
    s.refaits[l] = deja + [x]
    if l in s.apport:
        s.apport[l] = _porte(s, c, l)
    return "refait", x


def _souder(s: Savoir, c: Contexte, rng, par: dict, date: int):
    """UN GESTE NEUF, que personne n'a ecrit : ces gens ne font plus que cela. Il gagne un tour de main, il va un cran plus loin, il libere de la
    place dans la chaine ; mais il demande plus de mains. Deux peuples ne soudent pas les memes bouts : c'est ici qu'ils s'ecartent pour de bon."""
    poids: dict = {}

    def note(ch, h):
        for a, b in zip(ch[1:], ch[2:]):
            poids[(a, b)] = poids.get((a, b), 0.0) + h
    for u, ts in par.items():
        for t, _v in ts:
            note(t.chaine, c.bras(u) * t.part)
    for hote, fs in s.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        for q, f in fs.items():
            note(f.chaine, h * HOTES[hote][q] * f.part)
    lot = []
    for (a, b), h in poids.items():
        l = a + "+" + b
        if l in s.specialites or l.count("+") >= MORCEAUX or min(s.maitrise.get(a, 0.0), s.maitrise.get(b, 0.0)) < MUR or not existe(l) or h < 4.0 * MONDE[l]:
            continue
        lot.append((h / MONDE[l] * (convient(a.split("+")[-1], c.vie) + convient(b.split("+")[-1], c.vie)), l))
    l = _tire(rng, lot)
    if l is None:
        return None
    return "specialite", _specialise(s, c, l, date)


def _specialise(s: Savoir, c: Contexte, l: str, date: int, d_ou: str = "mains") -> Specialite:
    s.maitrise[l] = max(0.8, s.maitrise.get(l, 0.0))
    m = _MORCEAUX[l]
    for k in range(1, len(m)):  # partout ou ces gestes se suivent, on fait maintenant comme eux
        avant, apres = "+".join(m[:k]), "+".join(m[k:])

        def change(ch):
            for i in range(1, len(ch) - 1):
                if ch[i] == avant and ch[i + 1] == apres:
                    return ch[:i] + (l,) + ch[i + 2:]
            return ch
        for t in s.techniques:
            if not t.morte:
                t.chaine = change(t.chaine)
        for fs in s.facons.values():
            for f in fs.values():
                f.chaine = change(f.chaine)
    s.apport[l] = _seul(s, c, l)
    n, usage = _ou(s, {u: [(t, 0.0) for t in s.techniques if t.usage == u and not t.morte] for u in USAGES}, c, l)
    x = Specialite(_n(s), l, usage, date, n, d_ou)
    s.specialites[l] = x
    return x


def _defait(s: Savoir, l: str) -> None:
    """Une specialite perdue : il reste ses gestes, faits l'un apres l'autre par tout le monde."""
    m = _MORCEAUX[l]
    for x in [t for t in s.techniques if not t.morte] + [f for fs in s.facons.values() for f in fs.values()]:
        x.chaine = tuple(g for k in x.chaine for g in (m if k == l else (k,)))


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
            d = out.setdefault(_REND[ch[i - 1]], {})
            x = d.get(b)
            if x is None or x[0] < h:
                d[b] = (h, u)
    for t in s.techniques:
        if not t.morte:
            note(t.chaine, 0.3 + c.bras(t.usage) * t.part, t.usage)
    for hote, lot in s.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        for q, f in lot.items():
            note(f.chaine, 0.3 + h * HOTES[hote][q] * f.part, f.usage)
    for g, src in SOURCES.items():
        if not src.pays or src.pays in c.pays:
            out.setdefault(src.sort, {}).setdefault((g,), (0.3, ""))
    # On ne repart pas de ce qui est depasse : « Courants appris en radeau, l'an 11 », chez des pecheurs en pirogue depuis l'an 1 (le septieme joueur neuf).
    for d in out.values():
        for b in [b for b in d if b[-1] in _DEPASSE]:
            if any(not _DEPASSE[b[-1]].isdisjoint(plat(x)) for x in d):
                del d[b]
    return out


class Etabli:
    """L'ETABLI : ce que ce peuple a sous la main et les gestes qu'il peut faire (calcule une fois, lu par toutes les idees)."""

    def __init__(self, s: Savoir, c: Contexte, gr: dict):
        self.mue = mue(s, c)
        self.bouts = bouts_de(s, c)
        self.pese = {q: [(_pese(h), (b, u)) for b, (h, u) in d.items()] for q, d in self.bouts.items()}
        self.ok = {l: 0.5 + min(1.0, s.mains.get(l, 0.0) / 10.0) for l, x in [*GESTES.items(), *((l, _G[l]) for l in s.specialites)] if peut(s, c, gr, l) and (not x.exige or x.exige in self.bouts)}
        self.prennent: dict = {}  # {sorte: les gestes possibles qui la travaillent}, dans un ordre qui ne depend que de ce peuple
        self.rendent: dict = {}
        for l in self.ok:
            self.rendent.setdefault(_REND[l], []).append(l)
            for q in _G[l].prend:
                self.prennent.setdefault(q, []).append(l)
        self.gen = {l: len(x) for l, x in s.refaits.items()}  # une chose refaite plusieurs fois appelle ses derivees
        self._nes: dict = {}

    def naissances(self, q: str) -> list:
        """UNE FILIERE NAIT D'UN BOUT D'AILLEURS : un geste de plus sur ce qu'un autre metier tient deja (les betes que l'on garde, attelees)."""
        out = self._nes.get(q)
        if out is None:
            out = self._nes[q] = []
            for l in self.rendent.get(q, ()):
                lot = [(w, (b + (l,), "naissance", l, u)) for p in _G[l].prend for w, (b, u) in self.pese.get(p, ()) if l not in b and len(b) <= LONG and droit(b + (l,))]
                tot = sum(w for w, _x in lot)
                out += [(w / tot, x) for w, x in lot]
        return out


# Quelle sorte d'idee vient : ajouter un geste, en remplacer un, changer ce qui pousse, prendre a un autre metier, faire naitre.
_GENRES = [(0.28, "plus"), (0.10, "moins"), (0.16, "place"), (0.16, "source"), (0.12, "ailleurs"), (0.22, "nait")]


def _change(rng, ch: tuple, accepte, e: Etabli) -> tuple | None:
    """UNE CHAINE CHANGEE SUR UN POINT : (la chaine, d'ou, quoi, venu). accepte : les sortes que l'endroit prend."""
    genre = _tire(rng, _GENRES)
    choix = []
    if genre in ("plus", "place"):
        if genre == "plus" and len(ch) > LONG:
            return None
        for i in range(len(ch)):  # apres le i-eme ; « place » : le suivant s'en va
            j = i + 1 if genre == "plus" else i + 2
            if j > len(ch):
                break
            suite = ch[j:]
            veut = _G[suite[0]].prend if suite else accepte
            for l in e.prennent.get(_REND[ch[i]], ()):
                if _REND[l] in veut and l not in ch and droit(ch[: i + 1] + (l,) + suite):
                    choix.append((e.ok[l] * (1.0 + 0.5 * e.gen.get(ch[i], 0)), (ch[: i + 1] + (l,) + suite, "geste", l, "")))
    elif genre == "moins":
        # UN GESTE DE MOINS : l'inutile s'en va.
        for i in range(1, len(ch)):
            x = ch[:i] + ch[i + 1:]
            if (_REND[ch[i - 1]] in _G[ch[i + 1]].prend if i + 1 < len(ch) else _REND[ch[i - 1]] in accepte) and droit(x):
                choix.append((1.0, (x, "moins", ch[i], "")))
    elif genre == "source":
        # CE QUI LA POUSSE : un autre debut qui rend la meme chose (la bete au lieu du bras).
        for i in range(1, len(ch)):
            for q in _G[ch[i]].prend:
                for w, (b, u) in e.pese.get(q, ()):
                    if b != ch[:i] and len(b) + len(ch) - i <= LONG + 1 and not set(b).intersection(ch[i:]) and droit(b + ch[i:]):
                        choix.append((w, (b + ch[i:], "source", b[-1], u)))
    elif genre == "ailleurs":
        choix = [(w, (b, "ailleurs", b[-1], u)) for q in accepte for w, (b, u) in e.pese.get(q, ()) if b != ch and len(b) > 1]
    else:
        choix = [x for q in accepte for x in e.naissances(q) if x[1][0] != ch]
    return _tire(rng, choix)


def _idee(s, c, gr, rng, t: Technique, e: Etabli, lot, date):
    """Une idee vient a quelqu'un qui fait t : sur la chaine, sur une place d'un de ses gestes, ou sur ce qui la remplit deja."""
    if rng.random() < 0.45:
        got = _change(rng, t.chaine, USAGES[t.usage].prend, e)
        return got and _filiere(s, c, gr, rng, t, got, lot, date, e)
    # Une place, au hasard des gestes de cette chaine, en descendant parfois chez ceux qui la fournissent.
    hote, h = _tire(rng, [(1.5, (t.usage, c.bras(t.usage)))] + [(1.0, (l, s.mains.get(l, 0.0))) for l in pieces(t.chaine)])
    for _ in range(3):
        places = HOTES[hote]
        pleines = s.facons.get(hote, {})
        if not pleines or rng.random() < 0.6:
            break
        q = _tire(rng, [(places[x], x) for x in sorted(pleines)])
        gestes = plat(pleines[q].chaine)[1:]
        if not gestes:
            break
        hote = gestes[int(rng.random() * len(gestes))]
        h = s.mains.get(hote, 0.0)
    places = HOTES[hote]
    if not places:
        return None
    q = _tire(rng, [(p, x) for x, p in places.items()])
    f = s.facons.get(hote, {}).get(q)
    if f:
        got = _change(rng, f.chaine, (q,), e)
    elif rng.random() < 0.5:
        got = _tire(rng, [(w, (b, "ailleurs", b[-1], u)) for w, (b, u) in e.pese.get(q, ())])
    else:
        got = _tire(rng, e.naissances(q))
    return got and _moyen(s, c, gr, t, hote, h, q, f, got, date, e)


VIEUX = 6


def pour_lui(lot: list, usage: str):
    """Parmi les places ou un geste servirait (ou_sert), celle de ce metier-la, si elle vaut presque la meilleure (None : aucune)."""
    return next((x for x in lot if x.usage == usage and x.gain >= 0.5 * lot[0].gain), None)


def _devenus_possibles(s: Savoir, c, gr, e: Etabli, date: int) -> list:
    """Les gestes que personne ne fait encore, possibles depuis peu, et que l'on n'a pas encore juges. (Le premier jour, tout l'est deja : rien de neuf.)
    CE QUI ETAIT POSSIBLE DEPUIS TOUJOURS attend que son metier soit encourage : le grenier servait, rien ne manquait, et des annees de flamme sur les
    reserves ne le faisaient essayer a personne (2026-12-29). On en regarde quelques-uns par quinzaine (VIEUX) : tous en trois mois, sans quoi une autre idee prenait la place avant."""
    neufs = [l for l in e.ok if l in GESTES and s.maitrise.get(l, 0.0) <= 0.05]
    deja = 0 if not s.prets else date
    s.prets = {l: s.prets.get(l, deja) for l in neufs}
    s.juges = {l: d for l, d in s.juges.items() if date - d < REJUGE and s.maitrise.get(l, 0.0) <= 0.05}
    vieux = sorted(l for l, d in s.prets.items() if d == 0 and l not in s.juges) if s.vise else []
    for l in dict.fromkeys(vieux[(VIEUX * date + k) % len(vieux)] for k in range(VIEUX)) if vieux else ():
        if pour_lui(ou_sert(s, c, l, e.bouts, gr), s.vise[0]):
            s.prets[l] = date
    return [l for l, d in s.prets.items() if d > 0 and l not in s.juges]


class Place(NamedTuple):
    """Ou un geste servirait, et ce que l'on y gagnerait."""

    gain: float
    usage: str
    hote: str  # "" : une nouvelle facon de faire ce metier
    sorte: str
    chaine: tuple
    venu: str
    t: object  # la facon de faire d'ou l'on part


def ou_sert(s: Savoir, c: Contexte, l: str, bouts: dict | None = None, gr: dict | None = None) -> list:
    """OU CE GESTE SERVIRAIT CHEZ EUX, le mieux d'abord, jugee par la regle meme (_filiere, _moyen) : sur ce qu'ils font le plus, et dans leurs metiers.
    Rien ne dit ici s'il est deja possible : c'est aussi ce que « Ce qui approche » promet (arbre_lu)."""
    x, out = GESTES[l], []
    bouts = bouts_de(s, c) if bouts is None else bouts
    chaines = []
    for q in x.prend:
        lot = sorted(((h, b, u) for b, (h, u) in bouts.get(q, {}).items() if l not in plat(b) and len(b) <= LONG), key=lambda e: (-e[0], e[1]))[:BOUTS]
        chaines += [(ordonne(b + (l,)), u) for _h, b, u in lot if droit(b + (l,))]
    if not chaines:
        return []
    # Les places qu'il ne peut pas laisser vides comptent (le grenier sans son grain ne valait rien, et personne ne le voyait venir).
    gr, aides = gr or grandeurs(s), {}
    for ch, _u in chaines:
        aides[ch] = _exige(s, c, gr, ch, bouts)
    chaines = [e for e in chaines if aides[e[0]] is not None]
    plus = {ch: sum(HOTES[g][q] * niveau(s, c, b) for g, q, b in aides[ch]) for ch, _u in chaines}
    for u in USAGES:
        part = c.direction.get(u, 0.0)
        siennes = [t for t in s.techniques if t.usage == u and not t.morte]
        if part <= 0.0 or not siennes:
            continue
        t = max(siennes, key=lambda t: (t.part, -t.n))
        poids = part ** 0.5
        if x.rend in USAGES[u].prend:
            mieux = max(valeur(s, c, u, y.chaine) for y in siennes)
            k = USAGES[u].prend[x.rend] * (c.contre[u].get(x.rend, 1.0) if u in c.contre else 1.0)
            out += [Place(poids * g, u, "", x.rend, ch, venu, t) for ch, venu in chaines if _va(u, ch) and (g := valeur(s, c, u, ch) + k * plus[ch] - mieux) > SEUIL]
        for hote in (u, *pieces(t.chaine)):
            p = HOTES[hote].get(x.rend, 0.0)
            f = s.facons.get(hote, {}).get(x.rend)
            if not p or f and f.part < 1.0:
                continue
            h = p * (c.bras(u) if hote == u else s.mains.get(hote, 0.0))
            mieux = p * niveau(s, c, f.chaine) - peine(s, f.chaine[1:], h) if f else 0.0
            for ch, venu in chaines:
                if hote not in plat(ch) and _sert(hote, x.rend, ch) and (g := p * (niveau(s, c, ch, h) + plus[ch]) - peine(s, ch[1:], h) - mieux) > SEUIL:
                    out.append(Place(poids * g, u, hote, x.rend, ch, venu, t))
    return sorted(out, key=lambda e: (-e.gain, e.usage, e.hote, e.chaine))


def ce_serait(s: Savoir, c: Contexte, l: str, p: Place, date: int, bouts: dict, gr: dict, d_ou: str = "naissance") -> tuple:
    """L'INVENTION QUE CE GESTE SERAIT, a cette place (ou_sert), et ce qu'elle changerait : posee sur une copie, comptee comme les vraies (change).
    (la copie, l'invention, ce qu'elle change)"""
    z = copie(s)
    ex = _exige(z, c, gr, p.chaine, bouts) or []
    f = z.facons.get(p.hote, {}).get(p.sorte) if p.hote else None
    if p.hote:
        x = Facon(_n(z), p.hote, p.sorte, ordonne(p.chaine), f.chaine if f else (), p.usage, date, d_ou, l)
        z.facons.setdefault(p.hote, {})[p.sorte] = x
    else:
        x = Technique(_n(z), p.usage, p.chaine, p.t.n, date, d_ou, l)
        z.techniques.append(x)
    _pose(z, ex, p.usage, date)
    _apprend(z, p.chaine, p.usage)
    return z, x, change(z, c, x)


def _essaie(s, c, gr, rng, l: str, e: Etabli, par: dict, date: int):
    """QUELQU'UN L'ESSAIE, la ou cela servirait le plus ; plus tot dans un grand metier. S'il n'y gagne rien, c'est juge (Savoir.juges)."""
    lot = ou_sert(s, c, l, e.bouts, gr)
    # CE QUE LE CHEF ENCOURAGE S'ESSAIE D'ABORD, meme si peu de gens y travaillent encore : « L'arc : tout est prêt, encourager les défenses, quelques mois »,
    # et rien apres quarante-six semaines de flamme (le onzieme joueur neuf, 2026-12-30) : un metier de 2 % attendait quatre fois plus.
    sien = pour_lui(lot, s.vise[0]) if s.vise else None
    if sien:
        lot = [sien, *(x for x in lot if x is not sien)]
    if lot and rng.random() > c.direction.get(lot[0].usage, 0.0) / UN_METIER and not sien:
        return None  # pas encore : peu de gens y travaillent
    for x in lot[:4]:
        got = (x.chaine, "naissance", l, x.venu)
        fait = _moyen(s, c, gr, x.t, x.hote, s.mains.get(x.hote, 0.0) if x.hote in GESTES else c.bras(x.usage), x.sorte, s.facons.get(x.hote, {}).get(x.sorte), got, date, e) if x.hote else (
            _filiere(s, c, gr, rng, x.t, got, par[x.usage], date, e) if x.usage in par else None)
        if fait:
            return fait
    s.juges[l] = date
    return None


def _partage(s: Savoir, vieux: tuple, neuf: tuple) -> None:
    """CE QUE L'ON FAIT MIEUX ICI SE FAIT MIEUX PARTOUT : le meme debut change d'un coup dans toutes les chaines qui s'en servent."""
    a, b = vieux, neuf
    while len(a) > 2 and len(b) > 2 and a[-1] == b[-1]:
        a, b = a[:-1], b[:-1]
    if a == b or len(a) < 2 or len(b) < 2 or _REND[a[-1]] != _REND[b[-1]]:
        return
    n = len(a)

    def change(ch, hote=""):
        if ch[:n] != a or ch[:len(b)] == b:
            return None
        x = b + ch[n:]
        if plat(x)[-1] != plat(ch)[-1]:  # une fronde ne devient pas un crochet : ce serait une AUTRE invention, a l'ancienne date (le joueur neuf)
            return None
        return ordonne(x) if len(x) <= LONG + 1 and len(set(x)) == len(x) and hote not in plat(x) and droit(x) else None
    par: dict = {}
    for t in s.techniques:
        if not t.morte:
            par.setdefault(t.usage, set()).add(plat(t.chaine))
    for t in s.techniques:
        x = None if t.morte else change(t.chaine)
        if x and (plat(x) == plat(t.chaine) or plat(x) not in par[t.usage]) and _va(t.usage, x):
            par[t.usage].add(plat(x))
            t.chaine = x  # elle change de pieces, elle garde son nom : c'est celui de sa naissance (le joueur neuf : « le passe se reecrit »)
    for hote, lot in s.facons.items():
        for f in lot.values():
            x = change(f.chaine, hote)
            if x and _sert(hote, f.sorte, x):
                f.chaine = x


_RIEN: frozenset = frozenset()


def curiosite(c: Contexte) -> float:
    """NOURRIR L'INUTILE : plus on est nombreux, plus on echange, plus on prie, plus on garde ce qui ne sert pas encore."""
    return CURIEUX * (min(c.gens, 5000.0) / 300.0) ** 0.5 * max(0.2, 1.0 + 0.6 * c.vie.get("sacre", 0.0) + 0.4 * c.vie.get("echange", 0.0))


def _garde(c: Contexte, rng, v: float, mieux: float, d_ou: str) -> str:
    """« oui » : cela rend plus ; « jouet » : cela ne rend pas encore, on le garde quand meme ; « » : non."""
    if v > mieux + (0.02 if d_ou == "moins" else SEUIL):
        return "oui"
    return "jouet" if d_ou != "moins" and v > mieux - PERTE and rng.random() < curiosite(c) else ""


def _patience(c: Contexte, usage: str, e: Etabli) -> float:
    """Combien de quinzaines une idee refusee attend : qui change de vie juge tout de nouveau, et un grand metier reprend plus tot ses vieilles idees."""
    return OUBLI_IDEE / (1.0 + 8.0 * e.mue + max(0.0, c.direction.get(usage, 0.0) / UN_METIER - 1.0))


def _vue(s: Savoir, cle: tuple, date: int, patience: float) -> bool:
    """DEJA ESSAYEE, il n'y a pas longtemps ?"""
    return date - s.vues.get(zlib.crc32(repr(cle).encode()), -9999) < patience


def _retient(s: Savoir, cle: tuple, date: int) -> None:
    """On l'a essayee, et jugee. (Une idee que l'on ne peut pas encore essayer ne compte pas : le bateau de planches attendait dix ans de plus parce
    qu'on y avait pense un an trop tot, 2026-12-29.)"""
    s.vues[zlib.crc32(repr(cle).encode())] = date
    if len(s.vues) > 500:
        for k in sorted(s.vues, key=lambda k: (s.vues[k], k))[:250]:
            del s.vues[k]


def _repose(s: Savoir, cle: tuple, date: int) -> None:
    s.vues[zlib.crc32(repr(cle).encode())] = date + REPOS


def _exige(s, c, gr, ch: tuple, bouts: dict) -> list | None:
    """Les places que cette chaine ne peut pas laisser vides, avec ce qu'on y met (None : on n'a rien)."""
    out = []
    for l in plat(ch)[1:]:
        q = GESTES[l].exige
        if q and q not in s.facons.get(l, {}):
            lot = [b for b in bouts.get(q, {}) if l not in b and _sert(l, q, b) and tient(s, c, gr, b)]
            if not lot:
                return None
            out.append((l, q, max(lot, key=lambda b: (niveau(s, c, b), b))))
    return out


def _meme(a: tuple, b: tuple) -> bool:
    """La meme chose, a un geste pres (« Peche en pirogue a balancier » au-dessus de « Pirogue de peche a balancier » : le sixieme joueur neuf)."""
    x, y = plat(a), plat(b)
    return x[-1] == y[-1] and len(set(x) ^ set(y)) <= 1


def _filiere(s, c, gr, rng, t: Technique, got: tuple, lot: list, date: int, e: Etabli):
    """UNE FILIERE NAIT, si elle rend plus que ce qu'ils font, ici, entre leurs mains."""
    ch, d_ou, quoi, venu = got
    attend = _patience(c, t.usage, e)
    ch = ordonne(ch)
    if not _va(t.usage, ch):
        return None
    if (x := next((x for x, _v in lot if plat(x.chaine) == plat(ch)), None)) is not None:
        # La meme chose par un autre chemin : une seule branche (« Javelot de chasse à crochet », deux fois : le onzieme joueur neuf). Ses gestes, soudes : on les prend.
        if len(ch) < len(x.chaine) and tient(s, c, gr, ch):
            x.chaine = ch
        return None
    if any(_meme(f.chaine, ch) for f in s.facons.get(t.usage, {}).values()) or _vue(s, (t.usage, "", ch), date, attend) or not tient(s, c, gr, ch):
        return None
    ex = _exige(s, c, gr, ch, e.bouts)
    if ex is None:
        return None
    _retient(s, (t.usage, "", ch), date)
    p = USAGES[t.usage].prend[rend(ch)] * (c.contre[t.usage].get(rend(ch), 1.0) if t.usage in c.contre else 1.0)
    v = valeur(s, c, t.usage, ch) + p * sum(HOTES[l][q] * niveau(s, c, b) for l, q, b in ex)
    mieux = max(v for _x, v in lot)
    garde = _garde(c, rng, v, mieux, d_ou)
    if not garde:
        if v > mieux - PRESQUE:
            _retient(s, (t.usage, "", ch), date - max(0, int(attend) - BIENTOT))
        return None
    x = Technique(_n(s), t.usage, ch, t.n, date, d_ou, quoi, venu if venu != t.usage else "", gen=t.gen + 1 if rend(ch) == rend(t.chaine) else 1, jouet=garde == "jouet")
    _pose(s, ex, t.usage, date)
    s.techniques.append(x)
    _apprend(s, ch, t.usage)
    if d_ou == "moins" and dict(change(s, c, x)).get(t.usage, 0) < 0:  # retirer un geste qui comptait : personne ne suit (un couteau que l'on ne polit plus)
        s.techniques.remove(x)
        return None
    lot.append([x, v])
    return "nee", x


def _pose(s: Savoir, ex: list, usage: str, date: int) -> None:
    for l, q, b in ex:
        s.facons.setdefault(l, {})[q] = Facon(_n(s), l, q, b, (), usage, date, "exige", b[-1], "", 1.0)
        _apprend(s, b, usage)


def _va(usage: str, ch: tuple) -> bool:
    """Cette chaine peut-elle etre une facon de faire ce metier, pour quelqu'un qui lit la ligne ?"""
    p = set(plat(ch))
    return not p & PAS_POUR.get(usage, _RIEN) and ((usage, rend(ch)) not in SEULEMENT or bool(p & SEULEMENT[usage, rend(ch)]))


def _sert(hote: str, q: str, ch: tuple) -> bool:
    """Cette chose peut-elle servir a cela, pour quelqu'un qui lit la ligne ?"""
    l = plat(ch)
    p = set(l)
    if ch == ("*bras",) or ch == ("*feu",) and hote in FOYERS:  # la force des bras n'est jamais une invention (2026-12-29)
        return False
    if "feux" in l[:-1]:  # la fumee parle de loin et s'en va : on ne la compte pas, on ne l'ecrit pas
        return False
    if l[-1] in PAS_AU_BOUT.get((hote, q), _RIEN) or p & PAS_POUR.get(hote, _RIEN) or p & PAS_POUR.get((hote, q), _RIEN):
        return False
    return (hote, q) not in SEULEMENT or bool(p & SEULEMENT[hote, q])


def _moyen(s, c, gr, t: Technique, hote: str, h: float, q: str, f: Facon | None, got: tuple, date: int, e: Etabli):
    """UN METIER CHANGE DE MOYEN : cette place, mieux remplie."""
    ch, d_ou, quoi, venu = got
    attend = _patience(c, t.usage, e)
    ch = ordonne(ch)
    if f and f.chaine == ch or f and f.part < 1.0 or hote in USAGES and any(_meme(x.chaine, ch) for x in s.techniques if x.usage == hote and not x.morte) or hote in plat(ch) or not _sert(hote, q, ch) or _vue(s, (hote, q, ch), date, attend) or not tient(s, c, gr, ch):
        return None
    ex = _exige(s, c, gr, ch, e.bouts)
    if ex is None or any(hote in plat(b) for _l, _q, b in ex):
        return None
    _retient(s, (hote, q, ch), date)
    p = HOTES[hote][q]
    v = p * (niveau(s, c, ch, h * p) + sum(HOTES[l][x] * niveau(s, c, b) for l, x, b in ex)) - peine(s, ch[1:], h * p)
    mieux = p * niveau(s, c, f.chaine) - peine(s, f.chaine[1:], h * p) if f else 0.0
    if v <= mieux + (0.02 if d_ou == "moins" else SEUIL):
        if v > mieux - PRESQUE:
            _retient(s, (hote, q, ch), date - max(0, int(attend) - BIENTOT))
        return None
    _pose(s, ex, t.usage, date)
    x = Facon(_n(s), hote, q, ch, f.chaine if f else (), t.usage, date, d_ou if f else "place", quoi, venu if venu != t.usage else "", gen=f.gen + 1 if f else 1, sur=t.n)
    if f:
        f.fin = date
        s.passees.append(f)
    s.facons.setdefault(hote, {})[q] = x
    _apprend(s, ch, t.usage)
    return "facon", x


def _copie(s, autre: Savoir, c, gr, rng, par, date, e: Etabli):
    """On ne copie que ce dont on fait deja tout, sauf un geste ; et dans un metier que l'on a."""
    if rng.random() < 0.3:  # ce qu'il fait comme nous, mais mieux
        lot = [(1.0 + s.mains.get(l, 0.0), l) for l, x in autre.refaits.items() if s.maitrise.get(l, 0.0) > 0.8 and len(x) > len(s.refaits.get(l, ()))]
        l = _tire(rng, lot)
        return _refaire(s, c, rng, par, date, l, autre.refaits[l][len(s.refaits.get(l, ()))].trait, "copie") if l else None
    if rng.random() < 0.15:  # une specialite de chez eux, dont on fait deja tous les gestes
        lot = [(1.0 + s.mains.get(_MORCEAUX[l][0], 0.0), l) for l in autre.specialites if l not in s.specialites and all(s.maitrise.get(x, 0.0) > 1.0 for x in _MORCEAUX[l]) and s.mains.get(_MORCEAUX[l][0], 0.0) > 3.0 * MONDE[l]]
        l = _tire(rng, lot)
        got = _specialise(s, c, l, date, "copie") if l else None
        if got and not got.sur:  # personne ici ne fait ces gestes l'un apres l'autre
            del s.specialites[l], s.maitrise[l], s.apport[l]
            return None
        return got and ("specialite", got)
    choix = []
    a_moi = {t.chaine for t in s.techniques if not t.morte}
    for t in autre.techniques:
        if not t.morte and t.part > 0.1 and t.usage in par and t.chaine not in a_moi:
            choix.append((t.part * c.direction.get(t.usage, 0.0), ("", t.usage, "", t.chaine)))
    for hote, lot in autre.facons.items():
        h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
        if h > 0.5:
            for q, f in lot.items():
                mien = s.facons.get(hote, {}).get(q)
                if f.part > 0.3 and f.usage in par and (mien is None or mien.chaine != f.chaine):
                    choix.append((0.3 * min(1.0, h / max(1.0, 0.5 * c.gens)), (f.usage, hote, q, f.chaine)))
    got = _tire(rng, choix)
    if got is None:
        return None
    usage, hote, q, ch = got
    neufs = [l for l in plat(ch)[1:] if s.maitrise.get(l, 0.0) <= 0.3]
    ch = tuple(g for l in ch for g in ((l,) if l in s.specialites else _MORCEAUX.get(l, (l,))))  # leurs specialites s'apprennent a part
    if len(neufs) > 1 or neufs and sans(neufs[0], c):
        return None
    if neufs:  # on l'a vue marcher : le seuil est presque passe
        gr = {g: max(v, min(GESTES[neufs[0]].veut.get(g, 0.0), v + 0.8)) for g, v in gr.items()}
    quoi = neufs[0] if neufs else ch[-1]
    if not q:
        t = max(par[hote], key=lambda x: x[0].part)[0]
        return _filiere(s, c, gr, rng, t, (ch, "copie", quoi, ""), par[hote], date, e)
    t = max(par[usage], key=lambda x: x[0].part)[0]
    h = s.mains.get(hote, 0.0) if hote in GESTES else c.bras(hote)
    got = _moyen(s, c, gr, t, hote, h, q, s.facons.get(hote, {}).get(q), (ch, "copie", quoi, ""), date, e)
    if got:
        got[1].d_ou = "copie"
    return got


# ----------------------------------------------------------------------------------------------------------------------
# GARDER : copier, sauver, relire (Tribe.savoir ; un Savoir pose dans une partie ne se modifie plus : on en fait un autre)
# ----------------------------------------------------------------------------------------------------------------------

VIEILLES = 90  # ce que l'on garde des techniques et des facons abandonnees


def _double(x):
    """copy.copy, cinq fois plus vite (un peuple en copie 150 toutes les deux semaines)."""
    y = object.__new__(type(x))
    y.__dict__.update(x.__dict__)
    return y


def copie(s: Savoir) -> Savoir:
    out = _double(s)
    out.techniques = [_double(t) for t in s.techniques]
    out.facons = {h: {q: _double(f) for q, f in lot.items()} for h, lot in s.facons.items()}
    for nom in ("maitrise", "mains", "apport", "appris", "vues", "direction", "avant", "rend", "hier", "acquis", "coutume", "voulu", "prets", "juges"):
        setattr(out, nom, dict(getattr(s, nom)))
    out.passees, out.semes, out.tenus = list(s.passees), list(s.semes), list(s.tenus)
    out.specialites = dict(s.specialites)
    out.refaits = dict(s.refaits)  # ses listes ne se modifient jamais en place (_refaire en fait une autre)
    return out


def elague(s: Savoir) -> None:
    """Les vieilles choses abandonnees s'oublient, les plus petites d'abord."""
    mortes = [t for t in s.techniques if t.morte]
    if len(mortes) > VIEILLES:
        parti = {t.n for t in sorted(mortes, key=lambda t: (t.pic, t.n))[: len(mortes) - VIEILLES]}
        s.techniques = [t for t in s.techniques if t.n not in parti]
    s.passees = s.passees[-VIEILLES:]


# Une invention se sauve en rang, sans repeter ses mots ; la sauvegarde dit UNE fois l'ordre de ces mots (« champs ») : une version qui en ajoute ou en
# retire un relit les vieilles parties. (2026-12-29 : un champ retire, et tout l'arbre du monde disparaissait sans un mot.)
def _tous(cls, *noms) -> tuple:
    """TOUS les champs, dans cet ordre, et a la suite ceux que l'on aurait oublies (2026-12-30 : une partie rouverte ne savait plus pourquoi on avait
    laisse une chose, Facon.laisse manquait ici)."""
    return (*noms, *(k for k in cls.__dataclass_fields__ if k not in noms))


_T = _tous(Technique, "n", "usage", "chaine", "parent", "ne", "d_ou", "quoi", "venu", "part", "pic", "gen", "morte", "jouet", "effet", "nom", "dit", "ici")
_F = _tous(Facon, "n", "hote", "sorte", "chaine", "avant", "usage", "ne", "d_ou", "quoi", "venu", "part", "gen", "fin", "effet", "nom", "dit", "ici", "sur")
_R = _tous(Generation, "n", "geste", "gen", "trait", "usage", "ne", "sur", "d_ou", "effet")
_S = _tous(Specialite, "n", "geste", "usage", "ne", "sur", "d_ou", "effet")
_D = ("maitrise", "mains", "apport", "appris", "direction", "avant", "rend", "hier", "acquis", "coutume", "voulu", "prets", "juges")


def _rang(x, noms) -> list:
    return [[list(e) for e in v] if k == "effet" else " ".join(v) if isinstance(v, tuple) else v for k, v in ((k, getattr(x, k)) for k in noms)]


def _fiche(cls, noms, rang):
    d = {k: v for k, v in zip(noms, rang) if k in cls.__dataclass_fields__}
    for k in ("chaine", "avant"):
        if k in d:
            d[k] = tuple(d[k].split())
    d["effet"] = tuple((u, v) for u, v in d.get("effet", ()))
    return cls(**d)


def en_json(s: Savoir | None) -> dict | None:
    if s is None:
        return None
    out = {k: dict(getattr(s, k)) for k in _D}
    out["champs"] = [" ".join(x) for x in (_T, _F, _R, _S)]
    out.update(suivant=s.suivant, semes=list(s.semes), tenus=list(s.tenus), vise=list(s.vise), ouverts=[list(x) for x in s.ouverts], vues=[[k, v] for k, v in s.vues.items()], techniques=[_rang(t, _T) for t in s.techniques],
               facons=[_rang(f, _F) for lot in s.facons.values() for f in lot.values()], passees=[_rang(f, _F) for f in s.passees],
               specialites=[_rang(x, _S) for x in s.specialites.values()], refaits=[_rang(x, _R) for lot in s.refaits.values() for x in lot])
    return out


def _connue(x) -> bool:
    return all(existe(g) for g in x.chaine + getattr(x, "avant", ()))


def de_json(d: dict | None) -> Savoir | None:
    if not isinstance(d, dict):
        return None
    s = Savoir(**{k: dict(d.get(k, {})) for k in _D})
    t_, f_, r_, s_ = (tuple(x.split()) for x in d.get("champs") or (" ".join(x) for x in (_T, _F, _R, _S)))
    s.maitrise = {l: x for l, x in s.maitrise.items() if existe(l)}
    s.mains = {l: x for l, x in s.mains.items() if existe(l)}
    s.apport = {l: x for l, x in s.apport.items() if existe(l)}
    s.prets, s.juges = ({l: x for l, x in d.items() if l in GESTES} for d in (s.prets, s.juges))
    s.suivant, s.semes, s.vues = int(d.get("suivant", 1)), list(d.get("semes", [])), {int(k): int(v) for k, v in d.get("vues", [])}
    s.tenus, s.vise = list(d.get("tenus", [])), tuple(tuple(x) if isinstance(x, list) else x for x in d.get("vise", ()))[:3]
    s.ouverts = tuple(tuple(x) for x in d.get("ouverts", ()))
    s.techniques = [t for t in (_fiche(Technique, t_, x) for x in d.get("techniques", [])) if _connue(t)]
    s.passees = [f for f in (_fiche(Facon, f_, x) for x in d.get("passees", [])) if _connue(f)]
    s.specialites = {x.geste: x for x in (_fiche(Specialite, s_, x) for x in d.get("specialites", [])) if existe(x.geste)}
    for x in (_fiche(Generation, r_, x) for x in d.get("refaits", [])):
        if x.geste in GESTES:
            s.refaits.setdefault(x.geste, []).append(x)
    for f in (_fiche(Facon, f_, x) for x in d.get("facons", [])):
        if _connue(f) and f.sorte in HOTES.get(f.hote, {}):
            s.facons.setdefault(f.hote, {})[f.sorte] = f
    return s


# ----------------------------------------------------------------------------------------------------------------------
# LIRE
# ----------------------------------------------------------------------------------------------------------------------


def reine(s: Savoir, usage: str) -> Technique | None:
    lot = [t for t in s.techniques if t.usage == usage and not t.morte]
    return max(lot, key=lambda t: t.part) if lot else None


def force_si(s: Savoir, c: Contexte, usage: str, maitrise: dict | None = None) -> float:
    """Ce que rendrait ce metier dans CETTE situation (ou avec ces mains-la) : de quoi dire pourquoi un nombre a bouge (arbre_lu.tendance)."""
    z = copie(s)
    if maitrise is not None:
        z.maitrise = {l: maitrise.get(l, x) for l, x in z.maitrise.items()}
    for _ in range(2):
        z.apport = {l: _porte(z, c, l) for l in z.maitrise}
    return force(z, c, usage)


def force(s: Savoir, c: Contexte, usage: str) -> float:
    """CE QU'UN METIER REND, en tout : ses chaines selon leur part, et ce qui l'aide."""
    return sum(t.part * USAGES[usage].prend[rend(t.chaine)] * niveau(s, c, t.chaine) for t in s.techniques if t.usage == usage and not t.morte) + aide(s, c, usage)


def _touches(s: Savoir, gestes: set) -> set:
    """Les gestes dont une aide est faite de ceux-la."""
    return {h for h, lot in s.facons.items() if h in s.maitrise and any(gestes.intersection(ch) or gestes.intersection(plat(ch)) for f in lot.values() for ch in (f.chaine, f.avant))}


def change(s: Savoir, c: Contexte, x) -> tuple:
    """CE QUE CHANGE UNE INVENTION quand tous s'y sont mis, metier par metier : ((usage, %), ...), le plus grand d'abord (trois au plus).
    On ne refait que les comptes qu'elle touche (son geste, ceux qu'il aide, leurs metiers) : tout refaire prenait la moitie du temps de l'arbre."""
    seul = {x.geste} if isinstance(x, (Generation, Specialite)) else {x.hote} & s.maitrise.keys() if isinstance(x, Facon) else set()
    par_aide = _touches(s, seul) if seul else set()
    bouge = seul | par_aide

    def rend_tout(avec: bool) -> dict:
        if isinstance(x, Specialite):
            z = copie(s)
        else:  # ne copier que ce que l'on va changer : c'etait le plus long
            z = _double(s)
            z.apport, z.refaits = dict(s.apport), dict(s.refaits)
            if isinstance(x, Technique):
                z.techniques = [_double(t) if t.usage == x.usage else t for t in s.techniques]
            elif isinstance(x, Facon) and x.hote in s.facons:
                z.facons = {**s.facons, x.hote: {q: _double(f) for q, f in s.facons[x.hote].items()}}
        if isinstance(x, Generation):
            if not avec:
                z.refaits[x.geste] = [y for y in z.refaits.get(x.geste, []) if y.n != x.n]
        elif isinstance(x, Specialite):
            if not avec:
                z.specialites.pop(x.geste, None), z.maitrise.pop(x.geste, None), z.apport.pop(x.geste, None)
                _defait(z, x.geste)
        elif isinstance(x, Technique):
            lot = [t for t in z.techniques if t.usage == x.usage and not t.morte]
            tot = sum(t.part for t in lot if t.n != x.n)
            for t in lot:
                t.part = (1.0 if avec else 0.0) if t.n == x.n else 0.0 if avec else t.part / tot if tot else 0.0
        else:
            f = z.facons.get(x.hote, {}).get(x.sorte)
            if f is None or f.n != x.n:
                return {}
            if avec:
                f.part = 1.0
            elif f.avant:
                f.chaine, f.avant, f.part = f.avant, (), 1.0
            else:
                del z.facons[x.hote][x.sorte]
        for lot in (seul, bouge):
            z.apport.update({l: _porte(z, c, l) for l in sorted(lot) if l in z.maitrise})
        return {u: force(z, c, u) for u in metiers}
    metiers = [u for u in USAGES if c.direction.get(u, 0.0) > 0 and (
        u == x.usage or isinstance(x, Facon) and x.hote == u
        or any(not t.morte and t.usage == u and (bouge.intersection(t.chaine) or bouge.intersection(plat(t.chaine))) for t in s.techniques)
        or any(bouge.intersection(ch) or bouge.intersection(plat(ch)) for f in s.facons.get(u, {}).values() for ch in (f.chaine, f.avant)))]
    a, b = rend_tout(False), rend_tout(True)
    lot = [(u, round(100.0 * (b[u] / a[u] - 1.0))) for u in b if a.get(u, 0.0) > 0]
    return tuple(sorted((e for e in lot if abs(e[1]) >= 1), key=lambda e: (-abs(e[1]), e[0]))[:3])


def dit_chaine(ch: tuple) -> str:
    return " > ".join([SOURCES[ch[0]].dit] + [GESTES[l].dit for l in plat(ch)[1:]])


def dit(x) -> str:
    if isinstance(x, Technique):
        return dit_chaine(x.chaine)
    return f"{x.hote} [{x.sorte}] : {dit_chaine(x.chaine)}" + (f"   (avant : {dit_chaine(x.avant)})" if x.avant else "")


def empreinte(s: Savoir) -> dict:
    """{(usage ou geste, geste ou source): part} : ce que ce peuple est, technique par technique."""
    out: dict = {}
    for t in s.techniques:
        if not t.morte:
            for g in plat(t.chaine):
                out[(t.usage, g)] = out.get((t.usage, g), 0.0) + t.part
    for hote, lot in s.facons.items():
        for q, f in lot.items():
            for g in plat(f.chaine):
                out[(hote, g)] = max(out.get((hote, g), 0.0), 0.5 * f.part)
    return out
