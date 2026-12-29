"""L'ARBRE QUI POUSSE, LU : ce que l'ecran Savoirs montre d'un peuple (arbre.py fait, ici on ne fait que lire).

    v = lire(state, tribe_id)      tout ce qu'il faut pour dessiner ; garde tant que l'arbre du peuple n'a pas change (rapide a rappeler)
    detail(state, tribe_id, n)     la fiche d'une invention
Rien ici ne change la partie. N'importe pas pygame.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.kora import arbre, diplo, noms, tech
from src.kora import inventer as iv
from src.kora.gestes import GESTES, MATIERES, SOURCES, USAGES, VIES


@dataclass
class Metier:
    """Une rangee de l'arbre : un metier (un usage), et sa place dans la vie du peuple."""

    id: str
    nom: str  # « Les champs »
    part: float  # la part des mains, 0 a 1 : la DIRECTION que prend ce peuple
    avant: float  # la meme il y a un an
    pourquoi: list  # ce qui y pousse, le plus fort d'abord : ["vos champs", ...]
    progres: float  # 0 au premier jour, 1 : tres avance (il peut le depasser)
    effet: str  # ce que cela change dans le jeu : « récoltes +38 % » ("" : rien encore)
    encourage: bool
    fait: str  # la facon de faire principale aujourd'hui (son nom)
    usage: float  # la part du metier qui fait ainsi, 0 a 1
    noeuds: list = field(default_factory=list)  # les n de ses inventions, de la plus vieille a la plus neuve


@dataclass
class Noeud:
    """Une invention : une case de l'arbre."""

    n: int
    genre: str  # « filiere » : une nouvelle facon de faire un metier ; « moyen » : un metier change de moyen
    metier: str
    nom: str
    dit: str  # une phrase : ce que les gens font autrement
    an: int  # l'annee ou elle est nee (0 : ils le savaient au premier jour)
    etat: str  # « reine » (la principale du metier), « vive », « essai » (elle debute, ou un jouet), « abandonnee »
    part: float  # combien de ceux dont c'est le metier s'en servent
    gen: int  # la combientieme de sa lignee
    parent: int  # n de l'invention qu'elle ameliore ou remplace (0 : aucune)
    vient: int  # n de l'invention d'un AUTRE metier dont elle se sert (0 : aucune) : le croisement
    copie: bool  # apprise d'un voisin
    effet: list  # [(nom du metier, %)] : ce qu'elle change quand tous s'y sont mis
    refaits: list = field(default_factory=list)  # ses GENERATIONS : [Refait, ...], la plus vieille d'abord


@dataclass
class Refait:
    """Un geste de cette invention, bien connu, refait meilleur : une encoche sur sa branche. trait « maitres » : un GESTE NEUF est ne (des gens
    ne font plus que cela), il compte plus qu'une generation : gen vaut 0."""

    n: int
    an: int
    gen: int  # la 2e, la 3e...
    nom: str  # « L'arc plus fort, 3e génération »
    dit: str
    trait: str  # puissant, leger, simple, precis, maitres
    copie: bool
    effet: list  # [(nom du metier, %)]


@dataclass
class Vue:
    metiers: list  # tous les metiers, dans l'ordre fixe des rangees
    noeuds: dict  # {n: Noeud}
    essais: int  # les inventions essayees sans suite, que l'on ne dessine pas
    de: int  # la premiere annee a montrer
    a: int  # l'annee en cours
    vie: list  # [(« la vie en marche », -1 a 1)] : le genre de vie, qui change ce que vaut chaque geste


PIC = 0.25  # une technique que moins de gens que cela ont suivie est un essai sans suite
_GARDE: dict = {}


def _garde(state, tribe, cle, fait):
    k = (tribe.id, cle)
    hit = _GARDE.get(k)
    if hit is not None and hit[0] is tribe.savoir and hit[1] == tribe.encourage:
        return hit[2]
    if len(_GARDE) > 400:
        _GARDE.clear()
    out = fait()
    _GARDE[k] = (tribe.savoir, tribe.encourage, out)
    return out


def lire(state, tribe_id: int) -> Vue | None:
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return None
    return _garde(state, tribe, "vue", lambda: _lire(state, tribe))


# Ce que chaque metier change dans le jeu, en mots : (le nombre de arbre.PLEINS, comment le dire).
_MOTS = {
    "chasser": ("home_food", "vivres de la chasse"), "pecher": ("water_food", "vivres de la pêche"), "cultiver": ("field_yield", "récoltes"), "elever": ("village_food", "vivres des troupeaux"),
    "garder": ("stock_weeks", "semaines de réserve"), "vetir": ("winter_famine", "morts de faim l'hiver"), "batir": ("village_growth", "naissances au village"), "porter": ("move", "temps de marche"),
    "frapper": ("combat", "force au combat"), "proteger": ("home_defense", "défense chez vous"), "echanger": ("trade_price", "prix de vos ventes"), "retenir": ("chief_reach", "portée des ordres du chef"),
    "accorder": ("loyalty", "attachement des clans"), "croire": ("winter_prestige", "prestige par an"),
}


def _effet_jeu(usage: str, x: float) -> str:
    nombre, mot = _MOTS[usage]
    plein = arbre.PLEINS[nombre]
    if usage == "chasser":
        plein = sorted(arbre.PLEINS["food"].values())[len(arbre.PLEINS["food"]) // 2]
        v = round(100 * (plein ** x - 1))
    elif usage == "porter":
        v = -round(100 * min(1.0, x) * 0.35)
    elif usage == "pecher":
        v = round(100 * plein * x)
    elif nombre in tech._MULT:
        v = round(100 * (plein ** x - 1))
    else:
        v = round(plein * x)
        return f"{mot} {v:+d}" if v else ""
    return f"{mot} {v:+d} %".replace("+", "+").replace("-", "−") if v else ""


def _source(items: list, x) -> int:
    """D'ou vient ce qu'elle emprunte : l'invention d'un autre metier dont la chaine commence la sienne."""
    ch = iv.plat(x.chaine)
    for k in range(len(ch), 1, -1):
        lot = [i for i in items if i.n != x.n and i.ne <= x.ne and i.usage != x.usage and iv.plat(i.chaine)[:k] == ch[:k]]
        if lot:
            return max(lot, key=lambda i: (i.usage == x.venu, -len(i.chaine), i.ne)).n
    return 0


def _lire(state, tribe) -> Vue:
    s = tribe.savoir
    c = arbre.contexte(state, tribe)
    pousse: dict = {}
    for u, v, mot in arbre.situation(state, tribe):
        pousse.setdefault(u, {})
        pousse[u][mot] = pousse[u].get(mot, 0.0) + v
    facons = [f for lot in s.facons.values() for f in lot.values()]
    items = s.techniques + s.passees + facons
    debut = min((x.ne for x in items if x.ne > 0), default=0)
    metiers, noeuds, caches = [], {}, 0
    for u, us in USAGES.items():
        lot = [t for t in s.techniques if t.usage == u]
        reine = iv.reine(s, u)
        montre = [t for t in lot if t.pic >= PIC or not t.morte and t.part >= 0.1 or t.ne >= arbre.date_de(state) - arbre.AN and not t.morte]
        caches += len(lot) - len(montre)
        noms_ici = noms.distingue(montre, s, c.matieres)
        ids = []
        for t, nom in zip(montre, noms_ici):
            etat = "abandonnee" if t.morte else "reine" if t is reine else "vive" if t.part >= PIC else "essai"
            noeuds[t.n] = Noeud(t.n, "filiere", u, nom, noms.effet(t, c.matieres), arbre.an_de(state, t.ne) if t.ne > 0 else 0, etat, t.part if not t.morte else 0.0, t.gen, t.parent, 0 if t.ne <= 0 else _source(items, t),
                                t.d_ou == "copie", [(USAGES[a].nom, b) for a, b in t.effet])
            ids.append(t.n)
        for f in [f for f in s.passees + facons if f.usage == u]:
            if not f.effet and f.d_ou != "exige":
                caches += 1
                continue
            avant = next((g.n for g in s.passees if g.hote == f.hote and g.sorte == f.sorte and g.chaine == f.avant), 0) if f.avant else 0
            etat = "abandonnee" if f.fin else "essai" if f.part < PIC else "vive"
            noeuds[f.n] = Noeud(f.n, "moyen", u, noms.facon(f, c.matieres), noms.effet(f, c.matieres), arbre.an_de(state, f.ne) if f.ne > 0 else 0, etat, 0.0 if f.fin else f.part, f.gen, avant or _porte(s, f), _source(items, f),
                                f.d_ou == "copie", [(USAGES[a].nom, b) for a, b in f.effet])
            ids.append(f.n)
        ids.sort(key=lambda n: (noeuds[n].an, n))
        x = arbre.progres(s, u)
        nom = noeuds[reine.n].nom if reine is not None and reine.n in noeuds else ""
        metiers.append(Metier(u, us.nom, s.direction.get(u, 0.0), s.avant.get(u, 0.0), [m for m, _v in sorted(pousse.get(u, {}).items(), key=lambda e: (-e[1], e[0]))], x, _effet_jeu(u, x),
                              tribe.encourage == u, nom, reine.part if reine is not None else 0.0, ids))
    for nd in noeuds.values():
        nd.parent = nd.parent if nd.parent in noeuds else _ancetre(s, nd.parent, noeuds)
        nd.vient = nd.vient if nd.vient in noeuds and nd.vient != nd.parent else 0
    for x in s.specialites.values():
        n = x.sur if x.sur in noeuds else _ancetre(s, x.sur, noeuds)
        if n:
            noeuds[n].refaits.append(Refait(x.n, arbre.an_de(state, x.ne), 0, noms.specialite(x), noms.effet(x, c.matieres), "maitres", x.d_ou == "copie", [(USAGES[a].nom, b) for a, b in x.effet]))
    for x in sorted((x for lot in s.refaits.values() for x in lot), key=lambda x: x.n):
        n = x.sur if x.sur in noeuds else _ancetre(s, x.sur, noeuds)
        if n:
            noeuds[n].refaits.append(Refait(x.n, arbre.an_de(state, x.ne), x.gen, noms.generation(x), noms.effet(x, c.matieres), x.trait, x.d_ou == "copie", [(USAGES[a].nom, b) for a, b in x.effet]))
    for nd in noeuds.values():
        nd.refaits.sort(key=lambda x: x.n)
    return Vue(metiers, noeuds, caches, arbre.an_de(state, debut) if debut else state.clock.year, state.clock.year, [(VIES[k], round(v, 2)) for k, v in c.vie.items()])


def _porte(s, f) -> int:
    """La technique qui se sert du geste que cette facon aide."""
    lot = [t for t in s.techniques if t.usage == f.usage and t.ne <= f.ne and (f.hote in iv.plat(t.chaine) or f.hote == t.usage)]
    return max(lot, key=lambda t: (t.part, t.ne)).n if lot else 0


def _ancetre(s, n: int, noeuds: dict) -> int:
    par = {t.n: t.parent for t in s.techniques}
    vus = set()
    while n and n not in noeuds and n not in vus:
        vus.add(n)
        n = par.get(n, 0)
    return n if n in noeuds else 0


@dataclass
class Fiche:
    noeud: Noeud
    chaine: list  # les etapes, en mots : ["les bêtes sauvages", "on suit les troupeaux", ...]
    aides: list  # [(l'etape, ce qui l'aide)] : les moyens de ces gestes aujourd'hui
    raison: str  # pourquoi ce peuple-la l'a trouvee
    sert: list  # les n des inventions qui se servent d'elle
    chez: list  # les noms des peuples connus qui font pareil


def detail(state, tribe_id: int, n: int) -> Fiche | None:
    tribe = state.tribes.get(tribe_id)
    vue = lire(state, tribe_id)
    if vue is None or n not in vue.noeuds:
        return None
    return _garde(state, tribe, ("fiche", n), lambda: _detail(state, tribe, vue, n))


_NEE = {
    "geste": "On a ajouté un geste à ce que l'on faisait déjà", "moins": "On a retiré un geste qui ne servait plus", "naissance": "On a pris ce qu'un autre métier avait sous la main, et on a fait un geste de plus",
    "source": "On a changé ce qui fait la force ou la matière du travail", "ailleurs": "On a pris telle quelle l'idée d'un autre métier", "place": "Il manquait quelque chose à ce geste : on l'a trouvé",
    "copie": "On l'a vue faire chez un voisin", "origine": "Votre peuple le savait déjà au premier jour", "recu": "D'autres vous l'ont apporté", "exige": "Sans elle, une autre invention n'était pas possible",
}


def _detail(state, tribe, vue: Vue, n: int) -> Fiche:
    s, nd = tribe.savoir, vue.noeuds[n]
    x = next(i for i in s.techniques + s.passees + [f for lot in s.facons.values() for f in lot.values()] if i.n == n)
    aides = [(noms.geste(l), noms.facon(f)) for l in iv.plat(x.chaine)[1:] for f in s.facons.get(l, {}).values()]
    raison = _NEE.get(x.d_ou, "")
    if x.venu and x.venu in USAGES and x.venu != x.usage:
        raison += f" ({USAGES[x.venu].nom.lower()})"
    chez = []
    for t in diplo.contacts_of(state, tribe.id):
        autre = state.tribes.get(t)
        if autre is not None and autre.savoir is not None and any(iv.plat(o.chaine) == iv.plat(x.chaine) and not getattr(o, "morte", 0) for o in autre.savoir.techniques + [f for lot in autre.savoir.facons.values() for f in lot.values()]):
            chez.append(autre.name)
    return Fiche(nd, [SOURCES[x.chaine[0]].dit] + [GESTES[l].dit for l in iv.plat(x.chaine)[1:]], aides[:6], raison, [o.n for o in vue.noeuds.values() if o.parent == n or o.vient == n], sorted(chez))


# ----------------------------------------------------------------------------------------------------------------------
# CE QUI APPROCHE : ce que ce peuple ne peut pas encore, ce qui lui manque, et ce qui y mene
# ----------------------------------------------------------------------------------------------------------------------


@dataclass
class Horizon:
    geste: str  # « la fonte du métal »
    metier: str  # le metier qui en profiterait le plus
    manque: str  # « il faut un feu plus chaud » ou « il faut du cuivre »
    a: float  # ou vous en etes (0 a 1 du chemin ; 0 : une matiere que votre terre n'a pas)
    mene: list  # ce qui y mene, faisable maintenant : ["le four", "le soufflet"]
    chez: list  # les peuples connus qui savent le faire


def horizon(state, tribe_id: int, combien: int = 5) -> list:
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    return _garde(state, tribe, ("horizon", combien), lambda: _horizon(state, tribe, combien))


def _horizon(state, tribe, combien: int) -> list:
    s, c = tribe.savoir, arbre.contexte(state, tribe)
    gr = iv.grandeurs(s)
    bouts = iv.bouts_de(s, c)
    connus = [state.tribes[t] for t in diplo.contacts_of(state, tribe.id) if t in state.tribes and state.tribes[t].savoir is not None]
    out = []
    for l, g in GESTES.items():
        if s.maitrise.get(l, 0.0) > 0.05 or not any(q in bouts for q in g.prend):
            continue
        dur = [(v - gr[k], k, v) for k, v in g.veut.items() if gr[k] < v]
        non = iv.sans(l, c)
        if not dur and not non or len(dur) > 1:
            continue
        chez = sorted(o.name for o in connus if o.savoir.maitrise.get(l, 0.0) > 0.6)
        if non.startswith("matiere:"):
            if dur:
                continue
            mat = [nom for nom, (props, _ou) in MATIERES.items() if props.get(g.mat, 0.0) >= 0.8]
            manque, a, mene = f"il faut : {' ou '.join(mat[:3])} (absent de vos terres)", 0.0, ["l'échange avec un peuple qui en a", "une terre qui en porte"]
        elif non:
            continue
        else:
            ecart, k, v = dur[0]
            manque, a = f"pas encore assez : {noms.grandeur(k)}", max(0.0, min(0.99, gr[k] / v))
            mene = [noms.geste(m) for m, x in sorted(GESTES.items(), key=lambda e: -e[1].donne.get(k, 0.0)) if x.donne.get(k, 0.0) > gr[k] and iv.peut(s, c, gr, m) and any(q in bouts for q in x.prend)][:3]
            if not mene:
                continue
        metier = max(USAGES, key=lambda u: USAGES[u].prend.get(g.rend, 0.0) * c.direction.get(u, 0.0))
        out.append((-(a if a else 0.55 + 0.1 * bool(chez)) - 0.25 * g.gain * iv.convient(l, c.vie), l, Horizon(noms.geste(l), USAGES[metier].nom, manque, a, mene, chez)))
    out.sort(key=lambda e: e[:2])
    return [h for _v, _l, h in out[:combien]]


def ailleurs(state, tribe_id: int, combien: int = 4) -> list:
    """CE QUE FONT LES AUTRES : [(peuple, metier, leur facon, la votre, %)] : ou un peuple connu est le plus en avance sur vous."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    out = []
    for t in diplo.contacts_of(state, tribe_id):
        o = state.tribes.get(t)
        if o is None or o.savoir is None or not o.savoir.rend:
            continue
        for u in USAGES:
            a, b = tribe.savoir.rend.get(u, 0.0), o.savoir.rend.get(u, 0.0)
            x, y = iv.reine(o.savoir, u), iv.reine(tribe.savoir, u)
            if a > 0 and b > 1.15 * a and x is not None and y is not None and x.chaine != y.chaine:
                out.append((-(b / a), o.name, USAGES[u].nom, noms.technique(x, o.savoir), noms.technique(y, tribe.savoir), round(100 * (b / a - 1))))
    out.sort()
    vus, lot = set(), []
    for _v, *rang in out:
        if rang[1] not in vus:
            vus.add(rang[1])
            lot.append(tuple(rang))
    return lot[:combien]
