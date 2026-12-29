"""L'ARBRE QUI POUSSE, LU : ce que l'ecran Savoirs montre d'un peuple (arbre.py fait, ici on ne fait que lire).

    v = lire(state, tribe_id)      tout ce qu'il faut pour dessiner ; garde tant que l'arbre du peuple n'a pas change (rapide a rappeler)
    detail(state, tribe_id, n)     la fiche d'une invention
    ecarts(state, moi, autre)      en quoi un autre peuple n'est pas vous, metier par metier
Rien ici ne change la partie. N'importe pas pygame.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

from src.kora import arbre, diplo, learning, noms, tech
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
    quand: float = 0.0  # l'annee, avec sa part (13.5 : au milieu de l'an 13) ; 0 : au premier jour
    fin: float = 0.0  # l'annee ou l'on a cesse de la faire (0 : on la fait encore)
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
    quand: float = 0.0  # l'annee, avec sa part (comme Noeud.quand)


@dataclass
class Vue:
    metiers: list  # tous les metiers, dans l'ordre fixe des rangees
    noeuds: dict  # {n: Noeud}
    essais: int  # les inventions essayees sans suite, que l'on ne dessine pas
    de: int  # la premiere annee a montrer
    a: int  # l'annee en cours
    vie: list  # [(« la vie en marche », -1 a 1)] : le genre de vie, qui change ce que vaut chaque geste
    jour: float = 0.0  # aujourd'hui, avec sa part d'annee (comme Noeud.quand)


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


def _quand(state, date: int) -> float:
    """L'annee d'une date de l'arbre, avec sa part : ou la poser sur le temps."""
    return state.clock.year + (state.clock.week - 1 - (state.tick_count - date * arbre.PAS)) / 52.0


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


def effet_en_deux(s: str) -> tuple:
    """« récoltes +28 % » : (« récoltes », « +28 % »)."""
    for k, ch in enumerate(s):
        if ch in "+-−" and s[k + 1:k + 2].isdigit():
            return s[:k].strip(), s[k:].strip()
    return s, ""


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
        return f"{mot if abs(v) > 1 else mot.replace('semaines', 'semaine')} {v:+d}" if v else ""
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
                                t.d_ou == "copie", [(USAGES[a].nom, b) for a, b in t.effet], _quand(state, t.ne) if t.ne > 0 else 0.0, _quand(state, t.morte) if t.morte else 0.0)
            ids.append(t.n)
        for f in [f for f in s.passees + facons if f.usage == u]:
            if not f.effet and f.d_ou != "exige":
                caches += 1
                continue
            avant = next((g.n for g in s.passees if g.hote == f.hote and g.sorte == f.sorte and iv.plat(g.chaine) == iv.plat(f.avant)), 0) if f.avant else 0
            etat = "abandonnee" if f.fin else "essai" if f.part < PIC else "vive"
            noeuds[f.n] = Noeud(f.n, "moyen", u, noms.facon(f, c.matieres), noms.effet(f, c.matieres), arbre.an_de(state, f.ne) if f.ne > 0 else 0, etat, 0.0 if f.fin else f.part, f.gen, avant or _porte(s, f), _source(items, f),
                                f.d_ou == "copie", [(USAGES[a].nom, b) for a, b in f.effet], _quand(state, f.ne) if f.ne > 0 else 0.0, _quand(state, f.fin) if f.fin else 0.0)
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
            noeuds[n].refaits.append(Refait(x.n, arbre.an_de(state, x.ne), 0, noms.specialite(x), noms.effet(x, c.matieres), "maitres", x.d_ou == "copie", [(USAGES[a].nom, b) for a, b in x.effet], _quand(state, x.ne)))
    for x in sorted((x for lot in s.refaits.values() for x in lot), key=lambda x: x.n):
        n = x.sur if x.sur in noeuds else _ancetre(s, x.sur, noeuds)
        if n:
            noeuds[n].refaits.append(Refait(x.n, arbre.an_de(state, x.ne), x.gen, noms.generation(x), noms.effet(x, c.matieres), x.trait, x.d_ou == "copie", [(USAGES[a].nom, b) for a, b in x.effet], _quand(state, x.ne)))
    for nd in noeuds.values():
        nd.refaits.sort(key=lambda x: x.n)
    return Vue(metiers, noeuds, caches, arbre.an_de(state, debut) if debut else state.clock.year, state.clock.year, [(VIES[k], round(v, 2)) for k, v in c.vie.items()],
               _quand(state, arbre.date_de(state)))


def _porte(s, f) -> int:
    """La technique qui se sert du geste que cette facon aide."""
    lot = [t for t in s.techniques if t.usage == f.usage and t.ne <= f.ne and (f.hote in iv.plat(t.chaine) or f.hote == t.usage)]
    # Celle que l'on faisait encore ce jour-la d'abord : un moyen ne pousse pas sur une branche morte.
    return max(lot, key=lambda t: (not t.morte or t.morte > f.ne, t.part, t.ne)).n if lot else 0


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
    c = arbre.contexte(state, tribe)
    aides = [(noms.geste(l), noms.facon(f, c.matieres)) for l in iv.plat(x.chaine)[1:] for f in s.facons.get(l, {}).values()]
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


MIEUX = 0.05  # l'avance d'un voisin dans un metier (en progres), a partir de laquelle on le dit


def ailleurs(state, tribe_id: int, combien: int = 4) -> list:
    """CE QUE FONT LES AUTRES : [(peuple, metier, leur facon, la votre, ce que ca change, chez eux, chez vous)] : ou un peuple connu
    est le plus en avance sur vous. Les nombres sont ceux de la colonne de droite des arbres (« force au combat », « +69 % », « +22 % »)."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    out = []
    for t in diplo.contacts_of(state, tribe_id):
        o = state.tribes.get(t)
        if o is None or o.savoir is None or not o.savoir.rend:
            continue
        for u in USAGES:
            x, y, la, ici = iv.reine(o.savoir, u), iv.reine(tribe.savoir, u), arbre.progres(o.savoir, u), arbre.progres(tribe.savoir, u)
            # Mieux DANS LE JEU (ce que vous saviez deja d'une vieille partie compte aussi), et autrement que vous.
            if x is None or y is None or la < ici + MIEUX or iv.plat(x.chaine) == iv.plat(y.chaine):
                continue
            eux, nous = noms.technique(x, o.savoir), noms.technique(y, tribe.savoir)
            (mot, val), (_mot, val_nous) = effet_en_deux(_effet_jeu(u, la)), effet_en_deux(_effet_jeu(u, ici))
            if eux != nous and val != val_nous:
                out.append((ici - la, o.name, USAGES[u].nom, eux, nous, a_eux(mot), val, val_nous))
    out.sort()
    vus, lot = set(), []
    for _v, *rang in out:
        if rang[1] not in vus:
            vus.add(rang[1])
            lot.append(tuple(rang))
    return lot[:combien]


# ----------------------------------------------------------------------------------------------------------------------
# EN DEUX MOTS : ou va ce peuple, sa derniere invention, ce qui donne un ancien savoir
# ----------------------------------------------------------------------------------------------------------------------


@dataclass
class Resume:
    """Ou va un peuple : ce qu'il fait le plus, ce qui monte, ce qui baisse, sa vie."""

    surtout: list  # [Metier] : les deux ou trois qui prennent le plus de mains
    monte: list  # [(Metier, points de % gagnes en un an)], le plus fort d'abord
    baisse: list  # [(Metier, points de % perdus en un an)]
    vie: list  # les traits forts de sa vie : ["la vie en marche", "le sacré"]


MONTE = 0.015  # la part des mains gagnee ou perdue en un an, a partir de laquelle on le dit


def resume(vue: Vue) -> Resume:
    rang = sorted(vue.metiers, key=lambda m: (-m.part, m.id))
    surtout = [m for m in rang[:3] if m.part >= 0.12][:3] or rang[:1]
    ecart = sorted(((m, m.part - m.avant) for m in vue.metiers), key=lambda e: (-e[1], e[0].id))
    return Resume(surtout, [(m, round(100 * d)) for m, d in ecart if d >= MONTE][:2], [(m, round(100 * d)) for m, d in reversed(ecart) if d <= -MONTE][:2],
                  [nom for nom, v in sorted(vue.vie, key=lambda e: -e[1]) if v >= 0.35][:2])


def _minuscule(nom: str) -> str:
    return nom[:1].lower() + nom[1:]


def phrase(vue: Vue, qui: str = "Vos gens") -> str:
    """OU VA CE PEUPLE, en une ligne. qui : « Vos gens », « Les Maeil », « Ils »."""
    rs = resume(vue)
    s = f"{qui} font surtout : " + ", ".join(f"{_minuscule(m.nom)} {round(100 * m.part)} %" for m in rs.surtout)
    if rs.monte:
        s += "  ·  monte : " + ", ".join(f"{_minuscule(m.nom)} +{d}" for m, d in rs.monte)
    if rs.baisse:
        s += "  ·  baisse : " + ", ".join(f"{_minuscule(m.nom)} −{-d}" for m, d in rs.baisse)
    return s


# ----------------------------------------------------------------------------------------------------------------------
# UN AUTRE PEUPLE : ce qu'il est devenu, et en quoi il n'est pas vous (2026-12-29 : « l'évolution technologique du monde »)
# ----------------------------------------------------------------------------------------------------------------------


def connu(state, tribe_id: int, autre: int) -> bool:
    """Peut-on savoir comment ce peuple vit ? Il faut l'avoir rencontre : la meme regle que « Ailleurs, on fait mieux » et que leur force."""
    o = state.tribes.get(autre)
    return o is not None and o.savoir is not None and autre != tribe_id and autre in diplo.contacts_of(state, tribe_id)


@dataclass
class Ecart:
    """Un metier ou un autre peuple ne fait pas comme vous : sa facon principale, la votre."""

    usage: str
    metier: str  # « Les armes »
    eux: str  # « Arc à corne »
    nous: str
    dit_eux: str  # une phrase
    dit_nous: str
    n: int  # l'invention, dans LEUR arbre
    mot: str  # ce que ce metier change dans le jeu (« récoltes ») : les memes nombres que la colonne de droite des deux arbres
    val: str  # chez eux : « +28 % » ("" : rien encore)
    val_nous: str
    loin: float  # 0 : les memes gestes ; 1 : rien de commun


TOUJOURS = "frapper"  # les armes : ce que l'on veut savoir d'un peuple avant tout


def ecarts(state, tribe_id: int, autre: int, combien: int = 4) -> list:
    """EN QUOI IL N'EST PAS VOUS : les metiers ou sa facon principale est la plus loin de la votre (les gestes de la chaine), le plus loin
    d'abord ; ses armes toujours, si elles different."""
    moi, lui = state.tribes.get(tribe_id), state.tribes.get(autre)
    if moi is None or moi.savoir is None or not connu(state, tribe_id, autre):
        return []
    boite = _garde(state, lui, ("ecarts", tribe_id), lambda: [None, []])  # [mon savoir quand on a compare, les ecarts]
    if boite[0] is not moi.savoir:
        boite[:] = [moi.savoir, _ecarts(state, moi, lui)]
    tous = boite[1]
    lot = tous[:combien]
    armes = next((e for e in tous if e.usage == TOUJOURS), None)
    if armes is not None and armes not in lot and lot:
        lot = [*lot[:-1], armes]
    return lot


def _ecarts(state, moi, lui) -> list:
    nous, eux = lire(state, moi.id), lire(state, lui.id)
    lot = []
    for m in eux.metiers:
        x, y = iv.reine(lui.savoir, m.id), iv.reine(moi.savoir, m.id)
        if x is None or y is None or x.n not in eux.noeuds or y.n not in nous.noeuds:
            continue
        a, b, nx, ny = set(iv.plat(x.chaine)), set(iv.plat(y.chaine)), eux.noeuds[x.n], nous.noeuds[y.n]
        if a == b or nx.nom == ny.nom:
            continue
        (mot, val), (mot_nous, val_nous) = effet_en_deux(a_eux(m.effet)), effet_en_deux(next(o.effet for o in nous.metiers if o.id == m.id))
        lot.append((m.part, Ecart(m.id, m.nom, nx.nom, ny.nom, nx.dit, ny.dit, x.n, mot or a_eux(mot_nous), val, val_nous, 1 - len(a & b) / len(a | b))))
    lot = [e for _p, e in sorted(lot, key=lambda pe: (-pe[1].loin, -pe[0], pe[1].usage))]
    # UNE CHOSE, UNE LIGNE : leur arc sert a la chasse, a la peche et a la guerre ; il se dit une fois (la guerre d'abord), le reste apres.
    noms_: dict = {}
    for e in lot:
        if e.eux not in noms_ or e.usage == TOUJOURS:
            noms_[e.eux] = e
    return list(noms_.values()) + [e for e in lot if noms_[e.eux] is not e]


# Ce que l'arbre dit a « vous » (arbre.situation, _NEE, _MOTS), dit d'un autre peuple.
_EUX = (
    ("vous nourrissent", "les nourrissent"), ("vous menace", "les menace"), ("vous êtes", "ils sont"), ("près de vous", "près d'eux"), ("chez vous", "chez eux"),
    ("autres vous l'ont apporté", "autres le leur ont apporté"), ("Votre peuple", "Ce peuple"), ("votre ", "leur "), ("vos ", "leurs "),
)


def a_eux(s: str) -> str:
    """« vos gens vivent près de l'eau » : « leurs gens vivent près de l'eau »."""
    for vous, eux in _EUX:
        s = s.replace(vous, eux)
    return s


def derniere(vue: Vue) -> Noeud | None:
    """La derniere invention du peuple que l'on fait encore (rien : il n'en a pas encore)."""
    lot = [n for n in vue.noeuds.values() if n.quand > 0 and n.etat != "abandonnee"]
    return max(lot, key=lambda n: (n.quand, n.n)) if lot else None


@dataclass
class Ancien:
    """UN SAVOIR D'AVANT (la poterie, les semailles...) que le jeu demande encore : ce qui le donne ici."""

    nom: str
    sait: bool
    metier: str  # le metier ou il pousse d'ordinaire
    besoins: list  # [(ce qu'il faut, fait ?, ou l'on en est de 0 a 1)] : des gestes, puis ce qu'il faut avoir vecu


def _gestes_mots(g) -> str:
    noms_ici = [noms.geste(l) for l in g]
    return noms_ici[0] if len(noms_ici) == 1 else ", ".join(noms_ici[:-1]) + " ou " + noms_ici[-1]


def ancien(state, tribe_id: int, tid: str) -> Ancien | None:
    """Ce qui donne un ancien savoir a ce peuple : les gestes que ses mains doivent tenir (arbre.MARQUES), et ce qu'il doit avoir vecu."""

    tribe = state.tribes.get(tribe_id)
    if tribe is None or tid not in arbre.MARQUES or tid not in tech.TECHS:
        return None
    t = tech.TECHS[tid]
    s = tribe.savoir
    besoin = arbre.besoin(s, tid) if s is not None else arbre.MARQUES[tid][1]
    out = []
    for g in arbre._GROUPES[tid]:
        a = max((s.maitrise.get(l, 0.0) for l in g), default=0.0) / besoin if s is not None else 0.0
        # Le geste le mieux tenu d'abord : c'est par lui que cela vient.
        rang = sorted(g, key=lambda l: (-s.maitrise.get(l, 0.0), g.index(l))) if s is not None else list(g)
        out.append((_gestes_mots(rang[:3]), a >= 1.0, min(1.0, a)))
    aide = bool(learning._neighbors_know(state, tribe_id, tid))
    for cond in t.conds:
        a, b, mot = learning.cond_progress(state, tribe, cond, aide)
        out.append((learning.shown_progress(cond, a, b, mot, " : "), a >= b, min(1.0, a / b) if b else 1.0))
    if tech.closed(tribe, t):
        out.append(("votre peuple a pris une autre voie", False, 0.0))
    return Ancien(t.name, tid in tribe.knowledge, arbre.MARQUES[tid][2], out)


@lru_cache(maxsize=512)
def vient_de(tid: str, n: int = 2) -> str:
    """En une ligne, les gestes qui donnent un ancien savoir (n choix au plus par groupe) : « le labour ou le choix du grain »."""
    if tid not in arbre.MARQUES:
        return ""
    return ", et ".join(_gestes_mots(g[:n]) for g in arbre._GROUPES[tid])


def exemple(state, tribe_id: int, tid: str) -> tuple:
    """UN EXEMPLE SOUS LES YEUX (une carte : un fondeur de passage, un voisin qui montre) : (le geste que vos gens en prennent, pourquoi pas).
    La meme regle qu'arbre.semer : il faut la matiere et le savoir-faire d'avant."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None or tid not in arbre.MARQUES:
        return "", "rien à en apprendre"
    ch = tuple(arbre.MARQUES[tid][3].split())
    if tid in tribe.knowledge or arbre.sait_faire(tribe.savoir, tid):
        return "", "vos gens savent déjà le faire"
    if not ch:
        return "", "rien à en apprendre"
    c = arbre.contexte(state, tribe)
    if SOURCES[ch[0]].pays and SOURCES[ch[0]].pays not in c.pays or any(iv.sans(l, c) for l in ch[1:]):
        return "", "votre terre n'a pas ce qu'il faut"
    return noms.geste(ch[-1]), ""
