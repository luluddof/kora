"""LE PASSE D'UNE VIEILLE PARTIE : on rejoue l'histoire des techniques de ses peuples (arbre.py), en quelques secondes, au chargement.

Le joueur neuf (2026-12-29) a ouvert une partie de 44 ans : toute son histoire tenait en un point au bord de l'arbre, « aujourd'hui », et
ses seize voisins n'avaient a eux tous que deux arbres. Un peuple a pourtant un passe : le jeu sait quand il est ne, de qui, ce qu'il sait,
ou il vit et ce qu'il fait. On rejoue donc sa vie, a grands pas, du premier jour a aujourd'hui :
  - il part du premier jour, ou de l'arbre de son peuple d'origine le jour ou il s'en est separe (Tribe.founded, Tribe.origin) ;
  - ses gens passent de quarante a ce qu'ils sont, et de la vie d'un peuple ordinaire a la leur ;
  - ce qu'il savait deja (Tribe.knowledge) lui vient en route, dans l'ordre des ages ;
  - et comme dans une vraie partie, le reste s'invente (inventer.quinzaine).
LES NOMBRES DU JEU NE BOUGENT PAS le jour du chargement (Savoir.acquis) : ouvrir sa partie ne la change pas.

Les peuples que le joueur connait sont racontes tout de suite (raconter) ; les autres, un par semaine (semaine_steps)."""

from __future__ import annotations

import random

from src.kora import arbre, diplo, tech
from src.kora import inventer as iv
from src.kora.gamestate import humans
from src.kora.gestes import USAGES

PAS_JOUEUR, PAS_CONNU, PAS_LOIN = 110, 60, 40  # en combien de pas on rejoue toute la vie d'un peuple
ELAN = 2.5  # on y essaie plus de choses a chaque pas : il y a dix fois plus de semaines que de pas
AU_DEBUT = 40.0  # gens, au premier jour


def _debut() -> dict:
    """Ce que faisait tout le monde, au commencement : la vie d'un peuple ordinaire, sans champs ni marche."""
    d = {u: x * (0.3 if u in ("cultiver", "echanger", "batir") else 1.0) for u, x in arbre.ORDINAIRE.items()}
    somme = sum(d.values())
    return {u: d[u] / somme for u in USAGES}


def _date(annee: int) -> int:
    return max(0, annee - 1) * arbre.AN


def _un(state, tribe, pas: int, depart=None, enfants=()):
    """La vie d'UN peuple, un pas a la fois (un generateur) ; rend (son Savoir, {enfant: le Savoir de ce peuple quand il est parti})."""
    fin = arbre.date_de(state)
    ne = min(_date(tribe.founded), fin - 1) if depart is not None else 0
    n = max(6, round(pas * (fin - ne) / max(1, fin)))
    vers = arbre.direction_de(state, tribe)
    c0 = arbre.contexte(state, tribe, vers)
    s = iv.copie(depart) if depart is not None else iv.Savoir()
    s.acquis = {}
    d0 = dict(s.direction) if depart is not None else _debut()
    g0 = 0.5 * c0.gens if depart is not None else min(AU_DEBUT, c0.gens)
    if depart is None:
        iv.origine(s, c0._replace(gens=g0, direction=d0, vie=iv.vie_de(d0, g0)), 0)
    deja = set(s.semes)
    a_venir = sorted((k for k in tribe.knowledge if k in tech.TECHS and k not in deja), key=lambda k: (tech.TECHS[k].tier, k))
    restent = sorted(enfants, key=lambda t: (t.founded, t.id))
    laisses: dict = {}
    graine = state.research.get("seed", 1)
    for k in range(n):
        t = (k + 1) / n
        date = max(1, ne + round((fin - ne) * t))
        while restent and _date(restent[0].founded) <= date:
            laisses[restent.pop(0).id] = iv.copie(s)
        d = {u: (1.0 - t) * d0.get(u, 0.0) + t * vers[u] for u in USAGES}
        gens = g0 + (c0.gens - g0) * t
        c = c0._replace(gens=gens, direction=d, vie=iv.vie_de(d, gens))
        # Ce que ce peuple sait lui vient en route, du plus ancien au plus neuf ; le dernier, un peu avant aujourd'hui.
        while a_venir and (len(a_venir) - 1) / max(1, len(tribe.knowledge)) >= 0.95 - t:
            avant = s.suivant
            arbre.semer(s, c, a_venir.pop(0), date)
            for x in s.techniques:
                if x.n >= avant and x.d_ou == "recu":
                    x.d_ou = "geste"  # il l'a trouve lui-meme
        iv.quinzaine(s, c, random.Random(f"{graine}:{tribe.id}:{date}"), date, ELAN * arbre.ALLURE)
        s.direction = d
        if k % 26 == 25:
            iv.elague(s)
        yield
    for enfant in restent:
        laisses[enfant.id] = iv.copie(s)
    s.semes = sorted(k for k in tribe.knowledge if k in tech.TECHS)
    c = c0._replace(vie=iv.vie_de(vers, c0.gens))
    s.direction, s.avant = vers, dict(vers)
    arbre.nommer(s, c)
    s.rend = {u: iv.force(s, c, u) for u in USAGES}
    yield
    # Ce que change chaque invention, dit dans l'arbre : ce qui sert encore ; et ce qui a servi, pour l'arbre du joueur.
    for x in _inventions(s, tout=pas >= PAS_JOUEUR):
        x.effet = iv.change(s, c, x)
        yield
    return s, laisses


def _inventions(s, tout: bool) -> list:
    lot = [t for t in s.techniques if tout or not t.morte] + [f for h in s.facons.values() for f in h.values()] + (s.passees if tout else [])
    return [x for x in lot + [g for r in s.refaits.values() for g in r] + list(s.specialites.values()) if x.ne > 0]


def _comme_avant(s, valeurs: dict) -> None:
    """Le meme nombre pour chaque metier que la veille du recit : ce que le passe rejoue y met en plus ou en moins est rendu (acquis)."""
    for u in USAGES:
        x = arbre.progres(s, u)
        if x < 1.0 and abs(valeurs[u] - x) > 0.005:
            s.acquis[u] = round((min(1.0, valeurs[u]) - x) / (1.0 - x), 4)


def _raconte(state, tribe, pas: int, depart=None, enfants=()):
    veille = {u: arbre.progres(tribe.savoir, u) for u in USAGES}
    s, laisses = yield from _un(state, tribe, pas, depart, enfants)
    _comme_avant(s, veille)
    tribe.savoir = s
    tech.invalidate()
    return laisses


def raconter(state, say=None) -> None:
    """Au chargement d'une partie d'avant l'arbre : le passe des peuples du joueur, de ceux qu'il connait, et de leurs peuples d'origine."""
    if state.clock.year < 3:
        return
    vivants = {t.id: t for t in state.tribes.values() if t.savoir is not None and arbre.gens_de(state, t.id)}
    voulus = set()
    for h in humans(state):
        for t in [h, *diplo.contacts_of(state, h)]:
            while t in vivants and t not in voulus:
                voulus.add(t)
                t = state.tribes[t].origin
    ordre = sorted((vivants[t] for t in voulus), key=lambda t: (t.founded, t.id))
    partis: dict = {}
    for k, tribe in enumerate(ordre):
        if say is not None:
            say(f"On se souvient de {state.clock.year} ans d'histoire...", 0.6 + 0.3 * k / len(ordre))
        enfants = [t for t in ordre if t.origin == tribe.id and t.id != tribe.id]
        recit = _raconte(state, tribe, PAS_JOUEUR if tribe.id in humans(state) else PAS_CONNU, partis.get(tribe.id), enfants)
        while True:
            try:
                next(recit)
            except StopIteration as fini:
                partis.update(fini.value)
                break
    state.research["a_raconter"] = sorted(set(vivants) - voulus)


def semaine_steps(state):
    """Les peuples que personne ne connait encore : un par semaine, par petits morceaux."""
    restent = state.research.get("a_raconter")
    if not restent:
        return
    tid, *suite = restent
    state.research["a_raconter"] = suite
    tribe = state.tribes.get(tid)
    if tribe is not None and tribe.savoir is not None and arbre.gens_de(state, tid):
        yield from _raconte(state, tribe, PAS_LOIN)
