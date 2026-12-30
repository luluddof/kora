"""L'ARBRE QUI POUSSE, LU : ce que l'ecran Savoirs montre d'un peuple (arbre.py fait, ici on ne fait que lire).

    v = lire(state, tribe_id)      tout ce qu'il faut pour dessiner ; garde tant que l'arbre du peuple n'a pas change (rapide a rappeler)
    detail(state, tribe_id, n)     la fiche d'une invention
    ecarts(state, moi, autre)      en quoi un autre peuple n'est pas vous, metier par metier
Rien ici ne change la partie. N'importe pas pygame.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

from src.kora import arbre, diplo, francais, learning, noms, tech
from src.kora import inventer as iv
from src.kora.gestes import GESTES, PENCHANTS, MATIERES, SOURCES, TENUES, USAGES, VIES


@dataclass
class Metier:
    """Une rangee de l'arbre : un metier (un usage), et sa place dans la vie du peuple."""

    id: str
    nom: str  # « Les champs »
    part: float  # la part des EFFORTS (ce a quoi ils s'appliquent, pas des gens au travail), 0 a 1 : la DIRECTION que prend ce peuple
    avant: float  # la meme il y a un an
    pourquoi: list  # ce qui y pousse, le plus fort d'abord : ["vos champs", ...]
    progres: float  # 0 au premier jour, 1 : tres avance (il peut le depasser)
    effet: str  # ce que cela change dans le jeu : « récoltes +38 % » ("" : rien encore)
    encourage: bool
    apports: list  # [(nom, « force au combat +18 % »)] : les inventions qui font ce nombre, la plus forte d'abord
    fait: str  # la facon de faire principale aujourd'hui (son nom)
    usage: float  # la part du metier qui fait ainsi, 0 a 1
    noeuds: list = field(default_factory=list)  # les n de ses inventions, de la plus vieille a la plus neuve
    sens: int = 0  # depuis le debut de l'annee, son nombre va : -1 moins bien, 1 mieux (tendance)
    hier: str = ""  # sa valeur d'alors : « +66 % »
    cause: str = ""  # pourquoi : « vos gens le délaissent »
    soin: float = 1.0  # ce que valent ces efforts, a cote d'un peuple ordinaire (arbre.soin)
    ordinaire: float = 0.0  # la part qu'y donne un peuple ordinaire
    mot: str = ""  # le nombre du jeu que mene ce metier : « prestige par an »
    depuis: str = "au début de l'année"  # a quoi « avant » et « hier » se comparent : « il y a 8 mois » (depuis)
    combien: int = 0  # les inventions et reprises vivantes qui le poussent
    poids: float = 1.0  # ce que vaut un pas de plus dans ce metier (arbre.poids)
    reste: str = ""  # « +38 % » : ce que ni ses trois meilleures inventions ni ce que l'on savait deja n'expliquent
    gros: bool = False  # ce reste pese plus que chacune des trois
    deja: str = ""  # « +34 % » : ce peuple en savait deja plus que son arbre (une vieille partie) : une part du nombre vient de la

    def ids_vivants(self, noeuds: dict) -> list:
        return [n for n in self.noeuds if noeuds[n].etat in ("reine", "vive")]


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
    retour: bool = False  # on l'avait deja faite, puis laissee
    refaits: list = field(default_factory=list)  # ses GENERATIONS : [Refait, ...], la plus vieille d'abord
    reprises: list = field(default_factory=list)  # [(l'annee ou on l'a laissee, l'annee ou on l'a reprise)] : une meme chose, une seule ligne (_lignees)
    dernier: int = 0  # l'invention du moteur qui la fait vivre aujourd'hui (n : la premiere fois)
    perdue: bool = False  # laissee dans l'annee, et elle comptait : l'arbre la montre, meme de loin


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
    village: bool = True  # ce peuple a un village : les mots de ce que change un metier (_AU_CAMP)
    une: dict = field(default_factory=dict)  # {n d'une technique ou d'une facon du moteur: n du Noeud qui la montre} (_lignees)


RESTE = 10  # un essai laisse se lit encore dix ans dans l'arbre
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


def _ne_ici(x) -> bool:
    """Trouvee pendant la partie, et non sue au premier jour. (La fronde de la premiere quinzaine : « su au premier jour », disait sa bulle, quand le journal
    disait « vos gens savent faire : la fronde » ; le neuvieme joueur neuf.)"""
    return x.ne > 0 or x.d_ou not in ("origine", "recu")


def lire(state, tribe_id: int) -> Vue | None:
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return None
    # (Le village change les mots : fonde ce matin, sa fiche disait « vivres des bandes +4 %, vivres des bandes +31 % », le neuvieme joueur neuf.)
    return _garde(state, tribe, "vue" if a_un_village(state, tribe_id) else "vue, sans village", lambda: _lire(state, tribe))


# Ce que chaque metier change dans le jeu, en mots : (le nombre de arbre.PLEINS, comment le dire).
_MOTS = {
    "chasser": ("home_food", "vivres de la chasse"), "pecher": ("water_food", "vivres de la pêche"), "cultiver": ("field_yield", "récoltes"), "elever": ("village_food", "vivres des troupeaux"),
    "garder": ("stock_weeks", "semaines de place"), "vetir": ("winter_famine", "morts de faim l'hiver"), "batir": ("village_growth", "naissances au village"), "porter": ("move", "temps de voyage"),
    "frapper": ("combat", "force au combat"), "proteger": ("village_defense", "défense du village"), "echanger": ("trade_price", "prix de vente"), "retenir": ("chief_reach", "portée des ordres du chef"),
    "accorder": ("loyalty", "attachement des clans"), "croire": ("winter_prestige", "prestige par an"),
}


BAISSE_BIEN = ("porter", "vetir")  # leur nombre s'ecrit en moins : le voyage plus court, moins de morts de faim. Mieux, c'est descendre.

# Sans village, le meme metier change autre chose (le joueur neuf : « naissances au village +19 % », chez des nomades ; et « +15 % défense chez soi »
# chez lui, quand la fiche de son village disait x1,43).
_AU_CAMP = {"batir": ("camp_growth", "naissances au camp"), "proteger": ("home_defense", "défense chez soi"), "cultiver": ("camp_food", "vivres des bandes"),
            "elever": ("camp_food", "vivres des bandes")}


def a_un_village(state, tribe_id: int) -> bool:
    return any(x.kind == "village" and x.tribe_id == tribe_id for x in state.sites.values())


def part_du_jeu(usage: str, pct: int, soin: float = 1.0) -> float:
    """Le progres du metier que valent pct % de rendement de plus (arbre.progres compte pareil)."""
    a, b = arbre.ETALON[usage]
    return math.log(max(0.01, 1.0 + pct / 100.0)) / math.log(b / a) * soin


def dans_le_jeu(usage: str, pct: int, soin: float = 1.0, village: bool = True, tout: float = math.inf) -> str:
    """CE QU'UNE INVENTION CHANGE DANS LE JEU, quand tous s'y sont mis : son metier rend pct % de plus, donc (la meme regle que le progres du
    metier, arbre.progres) « prestige par an +1 ». Le joueur neuf (2026-12-29) : « +85 % les croyances : ca change quoi ? » "" : trop peu.
    soin : ce que valent les efforts du jour (« defense +2 %, surtout par des cuirasses : +4 % » : la partie depassait le tout)."""
    # tout : le progres du metier. LA PART NE DEPASSE PAS LE TOUT : « Mur de terre +3 % », et la ligne des defenses +2 % (le sixieme joueur neuf).
    return _effet_jeu(usage, min(max(0.0, tout), part_du_jeu(usage, pct, soin)), fin=True, village=village)


def effet_en_deux(s: str) -> tuple:
    """« récoltes +28 % » : (« récoltes », « +28 % »)."""
    for k, ch in enumerate(s):
        if ch in "+-−" and s[k + 1:k + 2].isdigit():
            return s[:k].strip(), s[k:].strip()
    return s, ""


def nombre(s: str) -> float:
    """« récoltes +28 % » : 28 ; « −3,5 » : -3,5 ; "" : 0."""
    x = "".join(k for k in effet_en_deux(s)[1].replace("−", "-").replace(",", ".") if k in "+-.0123456789")
    return float(x) if x else 0.0


def _effet_jeu(usage: str, x: float, fin: bool = False, village: bool = True) -> str:
    """fin : une part de ce nombre (une invention), a la decimale s'il se compte en unites. village : ce peuple en a un (_AU_CAMP)."""
    nombre, mot = _MOTS[usage] if village else _AU_CAMP.get(usage, _MOTS[usage])
    plein = arbre.PLEINS[nombre]
    if usage == "chasser":
        plein = sorted(arbre.PLEINS["food"].values())[len(arbre.PLEINS["food"]) // 2]
        v = round(100 * (plein ** x - 1))
    elif usage == "porter":
        v = -round(100 * max(-1.0, min(1.0, x)) * 0.35)
    elif usage == "pecher":
        v = round(100 * plein * x)
    elif nombre in tech._MULT:
        v = round(100 * (plein ** x - 1))
    elif fin and round(plein * x, 1) != round(plein * x):
        return f"{mot} {round(plein * x, 1):+}".replace(".", ",").replace("-", "−")
    else:
        v = round(plein * x)
        return f"{mot if abs(v) > 1 else mot.replace('semaines', 'semaine')} {v:+d}" if v else ""
    return f"{mot} {v:+d} %".replace("-", "−") if v else ""


def _source(items: list, x) -> int:
    """D'ou vient ce qu'elle emprunte : l'invention d'un autre metier dont la chaine commence la sienne."""
    ch = iv.plat(x.chaine)
    for k in range(len(ch), 1, -1):
        lot = [i for i in items if i.n != x.n and i.ne <= x.ne and i.usage != x.usage and iv.plat(i.chaine)[:k] == ch[:k]]
        if lot:
            # Le premier qui l'a fait : « Séchoir sous la tente » venait d'une tente sacree, quand la tente des maisons etait la avant (le joueur neuf).
            return max(lot, key=lambda i: (i.usage == x.venu, -len(i.chaine), -i.ne, -i.n)).n
    return 0


def _lignees(lot: list, cle, fin) -> list:
    """UNE MEME CHOSE LAISSEE PUIS REPRISE est UNE invention, avec ses reprises (2026-12-29, le joueur neuf : « Voile en peaux cousues » quatre
    fois de suite sur la meme ligne) : [[la premiere fois, ..., la derniere], ...], dans l'ordre de la liste."""
    out: list = []
    ouverte: dict = {}
    for x in sorted(lot, key=lambda x: (x.ne, x.n)):
        avant = ouverte.get(cle(x))
        if avant is not None and 0 < fin(avant[-1]) <= x.ne:
            avant.append(x)
        else:
            out.append([x])
            ouverte[cle(x)] = out[-1]
    rang = {x.n: k for k, x in enumerate(lot)}
    return sorted(out, key=lambda xs: rang[xs[-1].n])


def _reprises(state, xs: list, fin) -> list:
    """Les vides entre ces fois-la ; laissee et refaite un peu autrement le meme jour, elle ne s'est pas arretee."""
    return [(_quand(state, fin(a)), _quand(state, b.ne)) for a, b in zip(xs, xs[1:]) if b.ne > fin(a)]


def _lire(state, tribe) -> Vue:
    s = tribe.savoir
    c = arbre.contexte(state, tribe)
    village = a_un_village(state, tribe.id)
    pousse: dict = {}
    for u, v, mot in arbre.situation(state, tribe):
        pousse.setdefault(u, {})
        pousse[u][mot] = pousse[u].get(mot, 0.0) + v
    facons = [f for lot in s.facons.values() for f in lot.values()]
    items = s.techniques + s.passees + facons
    debut = min((x.ne for x in items if x.ne > 0), default=0)
    metiers, noeuds, caches = [], {}, 0
    une: dict = {}  # l'invention du moteur -> celle qui la montre (sa premiere fois)
    # CE QU'UNE INVENTION EXIGEAIT, et qui ne change rien au metier : une seule fois dans l'arbre, la ou cela sert (« Foin du pre engraisse »,
    # range dans les defenses parce qu'un attelage portait le bois du rempart : le deuxieme joueur neuf, 2026-12-29).
    ouverts = {l for l, _d in s.ouverts}  # « La roue, c'est appris, avec : Fil fait au rouet », et ce rouet n'etait nulle part (le onzieme joueur neuf)
    dits_ailleurs = {iv.plat(f.chaine) for f in s.passees + facons if f.effet}
    for u, us in USAGES.items():
        lot = [t for t in s.techniques if t.usage == u]
        reine = iv.reine(s, u)
        # Un essai de l'annee qui rend MOINS bien ne se montre pas : il n'a pas pris (le joueur neuf : un couteau « −5 % les armes », ne apres le poli).
        # CE QUI A ETE MONTRE RESTE, dix ans apres son abandon encore : l'arc, la fronde et le filet s'effacaient au bout d'un an (le septieme joueur neuf).
        montre = [t for t in lot if t.pic >= PIC or (t.pic >= 0.1 or dict(t.effet).get(u, 0) >= 0) and (not t.morte or t.morte >= arbre.date_de(state) - RESTE * arbre.AN)]
        caches += len(lot) - len(montre)
        lignees = _lignees(montre, lambda t: iv.plat(t.chaine), lambda t: t.morte)
        noms_ici = noms.distingue([ts[-1] for ts in lignees], s, c.matieres)
        ids = []
        for ts, nom in zip(lignees, noms_ici):
            t0, t = ts[0], ts[-1]
            une.update((x.n, t0.n) for x in ts)
            etat = "abandonnee" if t.morte else "reine" if t is reine else "vive" if t.part >= PIC else "essai"
            noeuds[t0.n] = Noeud(t0.n, "filiere", u, nom, noms.effet(t, c.matieres), arbre.an_de(state, t0.ne) if _ne_ici(t0) else 0, etat, t.part if not t.morte else 0.0, t.gen, t0.parent, _source(items, t0) if _ne_ici(t0) else 0,
                                 t0.d_ou == "copie", [(USAGES[a].nom, b) for a, b in t.effet], _quand(state, t0.ne) if _ne_ici(t0) else 0.0, _quand(state, t.morte) if t.morte else 0.0, _laissee(s, t0) > 0,
                                 reprises=_reprises(state, ts, lambda t: t.morte), dernier=t.n)
            ids.append(t0.n)
        moyens = [f for f in s.passees + facons if f.usage == u]
        dits = [f for f in moyens if f.effet or f.quoi in ouverts or f.d_ou == "exige" and iv.plat(f.chaine) not in dits_ailleurs]
        dits_ailleurs |= {iv.plat(f.chaine) for f in dits}
        caches += len(moyens) - len(dits)
        for fs in _lignees(dits, lambda f: noms.facon(f, c.matieres), lambda f: f.fin):
            f0, f = fs[0], fs[-1]
            une.update((x.n, f0.n) for x in fs)
            avant = next((g.n for g in s.passees if g.hote == f0.hote and g.sorte == f0.sorte and iv.plat(g.chaine) == iv.plat(f0.avant) and g.ne <= f0.ne and une.get(g.n) != f0.n), 0) if f0.avant else 0
            sert = 0.0 if f.fin else f.part * _suivi(lot, f)
            # Un moyen que tous ont pris, pour un geste que presque personne ne fait plus : « on s'en sert, 0 % du métier » se contredisait.
            etat = "abandonnee" if f.fin else "essai" if f.part < PIC or sert < 0.05 else "vive"
            noeuds[f0.n] = Noeud(f0.n, "moyen", u, noms.facon(f, c.matieres), noms.effet(f, c.matieres), arbre.an_de(state, f0.ne) if _ne_ici(f0) else 0, etat, sert, f.gen, avant or _porte(s, f0), _source(items, f0),
                                 f0.d_ou == "copie", [(USAGES[a].nom, b) for a, b in f.effet], _quand(state, f0.ne) if _ne_ici(f0) else 0.0, _quand(state, f.fin) if f.fin else 0.0, _laissee(s, f0) > 0,
                                 reprises=_reprises(state, fs, lambda f: f.fin), dernier=f.n,
                                 perdue=f.laisse != "" and arbre.date_de(state) - f.fin < arbre.AN and bool(f.effet) and f.effet[0][1] >= arbre.PESE)
            ids.append(f0.n)
        ids.sort(key=lambda n: (noeuds[n].an, n))
        x = arbre.progres(s, u)
        nom = noeuds[une[reine.n]].nom if reine is not None and reine.n in une else ""
        metiers.append(Metier(u, us.nom, s.direction.get(u, 0.0), s.avant.get(u, 0.0), [m for m, _v in sorted(pousse.get(u, {}).items(), key=lambda e: (-e[1], e[0]))], x, _effet_jeu(u, x, village=village),
                              tribe.encourage == u, [], nom, reine.part if reine is not None else 0.0, ids, *tendance(s, c, u, village, arbre.date_de(state)), arbre.soin(s.direction, u), arbre.ORDINAIRE[u], (_MOTS[u] if village else _AU_CAMP.get(u, _MOTS[u]))[1], depuis(state, s)))
    chaines = {x.n: iv.plat(x.chaine) for x in [*s.techniques, *s.passees, *(f for h in s.facons.values() for f in h.values())]}
    for nd in noeuds.values():
        nd.parent = _ancetre(s, nd.parent, une)
        nd.vient = une.get(nd.vient, 0) if une.get(nd.vient, 0) not in (nd.parent, nd.n) else 0
        # « Champ sur brulis : une idee venue des troupeaux » : on semait deja, ici. L'emprunt compte s'il apporte plus que ce que le metier avait.
        if nd.vient and nd.genre == "filiere" and nd.parent and _debut(chaines[nd.n], chaines[nd.parent]) >= max(2, _debut(chaines[nd.n], chaines[nd.vient])):
            nd.vient = 0
        if nd.parent == nd.n:
            nd.parent = 0
    for x in s.specialites.values():
        n = _ancetre(s, x.sur, une)
        if n:
            noeuds[n].refaits.append(Refait(x.n, arbre.an_de(state, x.ne), 0, noms.specialite(x), noms.effet(x, c.matieres), "maitres", x.d_ou == "copie", [(USAGES[a].nom, b) for a, b in x.effet], _quand(state, x.ne)))
    for x in sorted((x for lot in s.refaits.values() for x in lot), key=lambda x: x.n):
        n = _ancetre(s, x.sur, une)
        if n:
            noeuds[n].refaits.append(Refait(x.n, arbre.an_de(state, x.ne), x.gen, noms.generation(x, s.refaits.get(x.geste, ()), chaines.get(x.sur, ())), noms.effet(x, c.matieres), x.trait, x.d_ou == "copie", [(USAGES[a].nom, b) for a, b in x.effet], _quand(state, x.ne)))
    for nd in noeuds.values():
        nd.refaits.sort(key=lambda x: x.n)
    for m in metiers:
        m.poids = arbre.poids(s, m.id)
        # Ce qui fait ce nombre : le joueur neuf voyait « force au combat +42 % » et un couteau a +21 % ; « d'ou vient le reste ? »
        lot = []
        for nd in (noeuds[n] for n in m.ids_vivants(noeuds)):
            for nom, effet in [(nd.nom, nd.effet)] + [(g.nom, g.effet) for g in nd.refaits]:
                pct = dict(effet).get(m.nom, 0)
                if pct > 0 and dans_le_jeu(m.id, pct, m.poids, village, m.progres):
                    lot.append((part_du_jeu(m.id, pct, m.poids), nom))
        # LES PARTS NE DEPASSENT PAS LE TOUT : « force au combat +62 %, surtout par : Arc (+1261 %) », chez un peuple qui partait de rien (le sixieme joueur neuf).
        k = min(1.0, max(0.0, m.progres) / (sum(p for p, _n in lot) or 1.0))
        m.apports = [(nom, dit) for p, nom in sorted(lot, key=lambda e: (-e[0], e[1]))[:4] if (dit := _effet_jeu(m.id, k * p, fin=True, village=village))]
        m.combien = len(lot)
        d = s.acquis.get(m.id, 0.0)
        d *= 1.0 - min(1.0, max(0.0, x_sans(s, m.id)))
        m.deja = effet_en_deux(_effet_jeu(m.id, d, village=village))[1] if s.acquis.get(m.id, 0.0) > 0.02 else ""
        # CE QUI RESTE, EN NOMBRE (le sixieme joueur neuf : « pêche +51 %, 38 points sans aucune cause écrite »). Compte sur les nombres ecrits : les parts
        # se multiplient, et « 6 + 4 + 4 + 17 » ne faisait pas 40 (le dixieme).
        total, dites = nombre(m.effet), [nombre(dit) for _nom, dit in m.apports[:3]]
        x = total - sum(dites) - nombre(m.deja)
        if x * total > 0.0 and abs(x) >= 0.1:
            m.reste = f"{x:+.1f}".removesuffix(".0").replace(".", ",").replace("-", "−") + (" %" if "%" in m.effet else "")
            m.gros = abs(x) > max(map(abs, dites), default=0.0)
    return Vue(metiers, noeuds, caches, arbre.an_de(state, debut) if debut else state.clock.year, state.clock.year, [(VIES[k], round(v, 2)) for k, v in c.vie.items()],
               _quand(state, arbre.date_de(state)), village, une)


def x_sans(s, usage: str) -> float:
    """Ou en serait ce metier sans ce que ce peuple savait deja d'une vieille partie (arbre.progres_de)."""
    a, b = arbre.ETALON[usage]
    return max(0.0, math.log(max(a, s.rend.get(usage, a)) / a) / math.log(b / a)) * arbre.soin(s.direction, usage)


def _suivi(lot: list, f) -> float:
    """La part du metier qui fait le geste que ce moyen aide : « 100 % du metier s'en sert », dit d'un foin que 2 % des bergers donnaient."""
    return min(1.0, sum(t.part for t in lot if not t.morte and (f.hote == t.usage or f.hote in iv.pieces(t.chaine))))


def _porte(s, f) -> int:
    """La technique qui se sert du geste que cette facon aide."""
    t = next((t for t in s.techniques if f.sur and t.n == f.sur), None)
    if t is not None and (f.hote == t.usage or f.hote in iv.pieces(t.chaine)):
        return f.sur  # ou elle est nee (sinon le geste aide un autre moyen : le bois coupe pour le charbon du foyer)
    lot = [t for t in s.techniques if t.usage == f.usage and t.ne <= f.ne and (f.hote in iv.pieces(t.chaine) or f.hote == t.usage)]
    # Celle que l'on faisait encore ce jour-la d'abord : un moyen ne pousse pas sur une branche morte.
    if lot:
        return max(lot, key=lambda t: (not t.morte or t.morte > f.ne, t.part, t.ne)).n
    # Sinon le moyen qui s'en sert (la peche EN RADEAU, et la corde qui lie ce radeau).
    lot = [g for g in s.passees + [g for x in s.facons.values() for g in x.values()] if g.n != f.n and g.usage == f.usage and g.ne <= f.ne and f.hote in iv.pieces(g.chaine)]
    return max(lot, key=lambda g: (not g.fin or g.fin > f.ne, g.ne)).n if lot else 0


def _debut(a: list, b: list) -> int:
    """Combien de gestes, depuis le premier, deux chaines ont en commun."""
    return next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))


def _ancetre(s, n: int, une: dict) -> int:
    """L'invention de l'arbre qui montre celle-ci, ou la plus proche dont elle descend (0 : aucune)."""
    par = {t.n: t.parent for t in s.techniques}
    vus = set()
    while n and n not in une and n not in vus:
        vus.add(n)
        n = par.get(n, 0)
    return une.get(n, 0)


@dataclass
class Fiche:
    noeud: Noeud
    chaine: list  # les etapes, en mots : ["les bêtes sauvages", "on suit les troupeaux", ...]
    aides: list  # [(l'etape, ce qui l'aide)] : les moyens de ces gestes aujourd'hui
    raison: str  # pourquoi ce peuple-la l'a trouvee
    sert: list  # les n des inventions qui en sont nees
    chez: list  # les noms des peuples connus qui font pareil
    commun: str = ""  # ce qu'elle partage avec celle d'ou vient l'idee : « la pierre taillée » (le joueur neuf : un fourrage venu d'un harpon ?)
    ajoute: list = field(default_factory=list)  # les n des moyens qui s'y sont ajoutes (un javelot ne donne pas naissance a un service de guerre)
    pourquoi: list = field(default_factory=list)  # ce qui, CHEZ CE PEUPLE, la porte : ["vos rives", "cela va avec la vie en marche", "vous avez des rennes"]
    suite: bool = True  # elle garde un geste de celle dont elle part
    laissee: str = ""  # abandonnee : pourquoi (« Il y fallait du bois : votre terre n'en donne plus »)
    mieux: int = 0  # abandonnee : l'invention qui a pris sa place


def detail(state, tribe_id: int, n: int) -> Fiche | None:
    tribe = state.tribes.get(tribe_id)
    vue = lire(state, tribe_id)
    if vue is None or n not in vue.noeuds:
        return None
    return _garde(state, tribe, ("fiche", n), lambda: _detail(state, tribe, vue, n))


_NEE = {
    "geste": "On a ajouté un geste à ce que l'on faisait déjà", "moins": "On a retiré un geste qui ne servait plus", "naissance": "On a pris l'idée d'un autre métier, et on y a ajouté un geste",
    "source": "Le même ouvrage, commencé autrement", "reprise": "Vos gens l'avaient laissée ; elle va de nouveau avec leur vie", "retour": "Il a fallu y revenir : votre terre ne donnait plus de quoi faire mieux", "ailleurs": "On a pris telle quelle l'idée d'un autre métier", "place": "Ce travail avait besoin d'aide : on a trouvé de quoi l'aider",
    "copie": "On l'a vue faire chez un voisin", "origine": "Votre peuple le savait déjà au premier jour", "recu": "Un événement l'a mise entre leurs mains", "exige": "Il la fallait pour qu'une autre invention soit possible",
}


# Un moyen neuf vient combler un manque : lequel (« Ce travail avait besoin d'aide : on a trouvé de quoi l'aider », cinq fiches sur cinq : le septieme joueur neuf).
_SANS_CELA = {
    "bete": "sans l'aide des bêtes", "piege": "sans piège", "fil": "sans corde ni lien", "signe": "sans rien pour s'en souvenir", "vase": "sans rien pour contenir", "accord": "sans règle commune", "nage": "sans bateau",
    "piece": "sans bon outil", "charroi": "sans rien pour porter", "metal": "sans métal", "chaud": "sans feu", "ouvrage": "sans abri", "peau": "sans peau ni cuir", "force": "à la seule force des bras", "lumiere": "sans lumière",
    "ambre": "sans cette force nouvelle", "siege": "sans engin", "toile": "sans tissu", "elan": "sans arme qui porte loin", "flot": "sans l'aide de l'eau", "tour": "sans rien qui tourne", "vivres": "sans rien y ajouter", "pousse": "sans rien planter",
}
assert set(_SANS_CELA) == {q for x in (*GESTES.values(), *USAGES.values()) for q in x.places}


def _laissee(s, x) -> int:
    """La date ou ce peuple avait laisse cette meme chose, s'il l'avait deja faite (0 : jamais). Le joueur neuf : « derniere invention, an 11 :
    je l'avais deja l'an 2 ! »"""
    if hasattr(x, "hote"):
        lot = [(f.fin, f) for f in s.passees if (f.hote, f.sorte) == (x.hote, x.sorte)]
    else:
        lot = [(t.morte, t) for t in s.techniques if t.usage == x.usage]
    ch = iv.plat(x.chaine)
    return max((quand for quand, o in lot if 0 < quand <= x.ne and o.n != x.n and iv.plat(o.chaine) == ch), default=0)


def _detail(state, tribe, vue: Vue, n: int) -> Fiche:
    s, nd = tribe.savoir, vue.noeuds[n]
    par = {i.n: i for i in s.techniques + s.passees + [f for lot in s.facons.values() for f in lot.values()]}
    commun = ""
    # Une facon neuve qui n'a rien de celle d'avant est nee A COTE (« Pièges en corde. Elle part de : Javelot de chasse »).
    suite = nd.parent not in par or bool(set(iv.plat(par[n].chaine)[1:]) & set(iv.plat(par[nd.parent].chaine)[1:]))
    if nd.vient in par:
        a, b = ([par[k].chaine[0], *iv.pieces(par[k].chaine)] for k in (n, nd.vient))
        k = _debut(a, b)
        commun = noms.geste(a[k - 1]) if k > 1 else ""
    x, x0 = par[nd.dernier or n], par[n]  # ce qu'elle est aujourd'hui, et la premiere fois (d'ou l'idee est venue)
    c = arbre.contexte(state, tribe)
    aides = [(noms.geste(l), noms.facon(f, c.matieres)) for l in iv.pieces(x.chaine) for f in s.facons.get(l, {}).values()]
    raison = _NEE.get(x0.d_ou, "")
    ici = nd.genre == "filiere" and not nd.vient and nd.parent in par and x0.d_ou in ("naissance", "ailleurs") and _debut(iv.plat(x0.chaine), iv.plat(par[nd.parent].chaine)) >= 2
    if x0.d_ou == "source" and x0.chaine[0] in _FORCES:
        raison = f"Ce sont maintenant {SOURCES[x0.chaine[0]].dit} qui font le travail" if x0.chaine[0] == "*gibier" else f"C'est maintenant {SOURCES[x0.chaine[0]].dit} qui fait le travail"
    elif ici:
        raison = _NEE["geste"]
    elif (venu := vue.noeuds[nd.vient].metier if nd.vient in vue.noeuds else x0.venu) in USAGES and venu != x0.usage:  # le metier que le lien montre
        # Le metier d'abord : « On a pris l'idee d'un autre metier, et on y a ajoute un geste (la chasse et la cuei... » etait coupe.
        nom = USAGES[venu].nom.lower()
        raison = {"naissance": f"Une idée venue d'un autre métier : {nom}", "ailleurs": f"Prise telle quelle à un autre métier : {nom}", "geste": f"Un geste de plus, venu d'un autre métier : {nom}"}.get(x0.d_ou, raison)
    elif x0.d_ou == "naissance" and x0.quoi:  # d'aucun autre metier : « on a pris l'idée d'un autre métier », disait la fronde (le neuvieme joueur neuf)
        raison = f"Un geste neuf : {' et '.join(noms.geste(l) for l in x0.quoi.split('+'))}"
    if raison == _NEE["geste"] and nd.parent in par:  # lequel ? (la meme phrase sur la moitie des fiches)
        avant = set(iv.plat(par[nd.parent].chaine))
        plus = [l for l in iv.plat(x0.chaine)[1:] if l not in avant]
        raison = f"Un geste de plus : {noms.geste(x0.quoi if x0.quoi in plus else plus[-1])}" if plus else "Les mêmes gestes, dans un autre ordre"
    if x0.d_ou == "place" and hasattr(x0, "sorte"):
        raison = f"Ce travail se faisait {_SANS_CELA[x0.sorte]}"
    if vieux := _laissee(s, x0):
        raison = f"On y revient : vos gens l'avaient laissée l'an {arbre.an_de(state, vieux)}"
    if x0.d_ou == "exige":  # pour quelle invention ?
        l = getattr(x0, "hote", "")
        pour = next((vue.noeuds[vue.une[t.n]].nom for t in sorted(s.techniques, key=lambda t: t.ne) if t.ne >= x0.ne and t.n in vue.une and l in iv.plat(t.chaine)), "")
        raison = f"Il la fallait pour : {pour}" if pour else raison
    chez = []
    for t in diplo.contacts_of(state, tribe.id):
        autre = state.tribes.get(t)
        if autre is not None and autre.savoir is not None and any(iv.plat(o.chaine) == iv.plat(x.chaine) and not getattr(o, "morte", 0) for o in autre.savoir.techniques + [f for lot in autre.savoir.facons.values() for f in lot.values()]):
            chez.append(autre.name)
    metier = next(m for m in vue.metiers if m.id == nd.metier)
    laissee, mieux = _laissee_pour(state, tribe, vue, x, c) if nd.etat == "abandonnee" else ("", 0)
    return Fiche(nd, [SOURCES[x.chaine[0]].dit] + [GESTES[l].dit for l in iv.pieces(x.chaine)], aides[:6], raison, [o.n for o in vue.noeuds.values() if o.vient == n or o.parent == n and o.genre == "filiere"],
                 sorted(chez), commun, [o.n for o in vue.noeuds.values() if o.parent == n and o.vient != n and o.genre != "filiere"], _pourquoi(metier, x, nd.etat != "abandonnee" and arbre.date_de(state) - x.ne < arbre.AN), suite=suite, laissee=laissee, mieux=mieux)


def _laissee_pour(state, tribe, vue: Vue, x, c) -> tuple:
    """POURQUOI ILS L'ONT LAISSEE : (la phrase, l'invention qui a pris sa place). « Vos gens l'ont laissée », et jamais pourquoi (le huitieme joueur neuf)."""
    if mat := arbre.perdue(tribe, c, x.chaine):
        return f"Vos gens n'ont plus {mat} : un an sans en voir.", 0
    s = tribe.savoir
    if hasattr(x, "hote"):
        lot = [f for f in s.passees + list(s.facons.get(x.hote, {}).values()) if f.sorte == x.sorte and f.hote == x.hote and f.n > x.n and f.ne <= x.fin + 1]
        autre = min(lot, key=lambda f: f.n, default=None)
        t = next((t for t in s.techniques if t.n == _porte(s, x)), None)
        if autre is None and t is not None and t.morte:
            return "Vos gens ont laissé ce qu'elle aidait.", vue.une.get(t.n, 0)
    else:
        lot = [t for t in s.techniques if t.usage == x.usage and t.n != x.n and t.ne <= x.morte and (not t.morte or t.morte > x.morte)]
        autre = max(lot, key=lambda t: (t.part, t.pic, t.n), default=None)
    n = vue.une.get(autre.n, 0) if autre is not None else 0
    if not n and getattr(x, "laisse", "") and (y := s.facons.get(x.hote, {}).get(x.sorte)) is not None and vue.une.get(y.n, 0):
        return f"Vos gens ont changé de vie{f' : {arbre.CHANGE[x.laisse]}' if x.laisse in arbre.CHANGE else ''}. Depuis, à sa place : ", vue.une[y.n]
    if not n and (mal := getattr(x, "laisse", "")):
        retour = next((USAGES[u].nom for u in sorted(USAGES, key=lambda u: (u != mal[1:], -s.direction.get(u, 0.0))) if x.nom in a_retrouver(state, tribe.id, u)), "")
        return f"Vos gens ont changé de vie{f' : {arbre.CHANGE[mal]}' if mal in arbre.CHANGE else ''}. " + (f"Ils y reviendraient en encourageant : {_minuscule(retour)}." if retour else "Elle n'allait plus avec."), 0
    return ("Vos gens font mieux avec : " if n else "Vos gens s'en passent."), n


_FORCES = ("*eau_vive", "*vent", "*soleil", "*feu", "*gibier")  # ce qui travaille a la place des bras ; « en partant d'autre chose : la main » ne disait rien
_AVEC = {"guerre": "des gens prêts à se battre"}  # « la guerre » chez un peuple qui ne l'a jamais faite (le joueur neuf, 2026-12-29)
_SANS = {"mobile": "la vie sur place", "guerre": "la paix", "foule": "la vie en petits groupes"}
_DE_CHEZ_VOUS = {
    "laine": "la laine de vos chèvres", "chevaux": "des chevaux", "rennes": "des rennes", "bœufs": "des bœufs", "argile": "de l'argile", "silex": "du silex", "obsidienne": "de l'obsidienne", "sel": "du sel",
    "ocre": "de l'ocre", "cuivre": "du cuivre", "étain": "de l'étain", "fer": "du fer", "roche noire": "de la roche noire", "sable": "du sable", "cornes": "des cornes de chèvre",
}
assert set(_DE_CHEZ_VOUS) == arbre.RARES


def _pourquoi(metier: Metier, x, jeune: bool) -> list:
    """POURQUOI CHEZ NOUS (2026-12-29, le joueur neuf : « la fiche dit d'ou vient l'idee, jamais pourquoi NOUS ») : la terre et la vie du jour
    ou elle est nee (arbre._ici) ; et, si elle est de l'annee, ce qui pousse son metier aujourd'hui."""
    out = [m for m in metier.pourquoi if not m.startswith(_minuscule(metier.nom))][:2] if jeune else []
    mat, _, vie = x.ici.partition("|")
    if vie and (vie[0] == "+" or vie[1:] in _SANS):
        out.append(f"cela va avec {_AVEC.get(vie[1:]) or VIES[vie[1:]] if vie[0] == '+' else _SANS[vie[1:]]}")
    if x.jadis:
        out.append(f"c'était « {x.jadis} », quand votre terre en donnait")
    elif mat in _DE_CHEZ_VOUS:
        out.append(f"vous avez {_DE_CHEZ_VOUS[mat]}" if jeune else f"vous aviez {_DE_CHEZ_VOUS[mat]}")
    return out


# ----------------------------------------------------------------------------------------------------------------------
# CE QUI A MONTE, CE QUI A BAISSE, ET POURQUOI (le joueur neuf : « mes nombres baissent sans un mot : aucune fleche, aucune raison »)
# ----------------------------------------------------------------------------------------------------------------------


def _laisses(s, usage: str, depuis: int) -> str:
    """Ce que ce metier a laisse depuis : « Séchoir sous la tente » (« des moyens se sont perdus » : lesquels ? le quatrieme joueur neuf)."""
    lot = [(f.part, f.nom, f.laisse) for f in s.passees if f.usage == usage and f.fin >= depuis and f.nom] + [(0.1, t.nom, "") for t in s.techniques if t.usage == usage and t.morte >= max(1, depuis) and t.nom]
    if not lot:
        return ""
    _part, nom, mal = max(lot)
    return f"{nom} ({arbre.CHANGE[mal]})" if mal in arbre.CHANGE else nom


def depuis(state, s) -> str:
    """A QUOI L'ON COMPARE : une photo de six mois a un an (arbre.avancer), et non le jour de l'an, ou tout s'effacait."""
    if "date" not in s.hier:
        return "au début de l'année"
    n = max(1, round((arbre.date_de(state) - s.hier["date"]) * 12 / arbre.AN))
    return "il y a un an" if n >= 12 else f"il y a {n} mois"


AUTREFOIS = "qu'autrefois"


def menaces(state, tribe_id: int) -> tuple | None:
    """CE QU'ILS RISQUENT DE LAISSER SI LEUR VIE CONTINUE AINSI (« un avertissement avant l'abandon » : la premiere demande du dixieme joueur neuf) :
    (ce qui change « plus de champs », [les choses, la plus menacee d'abord], [les metiers qui les garderaient]) ; None : rien qui compte."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return None
    return _garde(state, tribe, "menaces", lambda: _menaces(state, tribe))


def _menaces(state, tribe) -> tuple | None:
    s, c, date = tribe.savoir, arbre.contexte(state, tribe), arbre.date_de(state)
    if iv.mue(s, c) <= iv.VIRAGE:  # leur vie ne bouge plus assez : ils garderont tout
        return None
    avant, par = {**c.vie, **s.coutume}, {}
    for _x, (hote, q) in sorted(iv.menacees(s, c, date), key=lambda e: (-e[0], e[1])):
        f = s.facons[hote][q]
        if f.nom and f.effet and f.effet[0][1] >= arbre.PESE:
            par.setdefault(iv._ne_va_plus(f.chaine, c.vie, avant), []).append(f)
    if not par:
        return None
    p, lot = max(par.items(), key=lambda e: (len(e[1]), e[0]))
    if not p:
        return None
    signe = iv.ce_qui_change(p[1:], p[0] == "+", c.direction, s.avant) or p
    fait = iv.FAIT_LA_VIE.get(p[1:], {})  # ce qui ramenerait cette vie : les metiers qui vont dans l'autre sens
    garde = sorted((u for u, x in fait.items() if (x > 0.0) == (p[0] == "-")), key=lambda u: (-abs(fait[u]), -c.direction.get(u, 0.0), u))
    # « Votre vie change : moins de pêche », de 14,1 a 13,8 % : trois choses en danger pour un tiers de point (le onzieme joueur neuf). Ce n'est pas cette
    # annee qui les menace, c'est l'ecart avec leurs habitudes, vieux de plusieurs annees : on le dit.
    if abs(c.direction.get(signe[1:], 0.0) - s.avant.get(signe[1:], 0.0)) < 0.01:
        return f"{arbre.CHANGE[p]} {AUTREFOIS}", lot, garde[:2]
    return arbre.CHANGE[signe], lot, garde[:2]


def tendance(s, c, usage: str, village: bool = True, date: int = 0) -> tuple:
    """(-1, 0 ou 1 depuis le debut de l'annee, la valeur d'alors « +66 % », la cause en mots). On refait le compte en remettant UNE chose a la
    fois comme au debut de l'annee : la terre, le genre de vie, ce que les mains savaient ; ce qui reste vient des inventions."""
    h = s.hier
    if usage not in h.get("rend", {}):
        return 0, "", ""
    h = {**h, "vie": {**c.vie, **h["vie"]}}  # un penchant que cette photo ne connaissait pas n'a pas change (« plus de pêche », la peche a 15 %, puis 15 % : le onzieme joueur neuf)
    x, y = arbre.progres_de(s, h["rend"], usage, s.avant), arbre.progres(s, usage)
    hier, auj = (effet_en_deux(_effet_jeu(usage, v, village=village))[1] or "0" for v in (x, y))
    if hier == auj:
        return 0, "", ""
    ici = iv.force_si(s, c, usage)

    def pese(cc, maitrise=None):
        return math.log(ici / max(0.01, iv.force_si(s, cc, usage, maitrise)))
    lots = {"terre": pese(c._replace(pays=frozenset(h["pays"]), matieres=iv.matieres_de(frozenset(h["pays"]), s))), "vie": pese(c._replace(vie=h["vie"], habitude=dict(c.habitude) | h.get("coutume", {}))), "mains": pese(c, h["maitrise"])}
    lots["idees"] = math.log(s.rend[usage] / max(0.01, h["rend"][usage])) - sum(lots.values())
    # Tout se compare sur la meme echelle : celle du progres.
    a, b = arbre.ETALON[usage]
    lots = {k: v * arbre.soin(s.avant, usage) / math.log(b / a) for k, v in lots.items()}
    lots["efforts"] = y - arbre.progres_de(s, s.rend, usage, s.avant)
    sens = 1 if y > x else -1
    quoi = max(lots, key=lambda k: sens * lots[k])
    if sens * lots[quoi] <= 0.0:
        return sens, hier, ""
    if quoi == "terre":
        cause = _terres(s, c, h, usage, ici, sens)
    elif quoi == "vie":
        k = max(VIES, key=lambda k: abs(c.vie.get(k, 0.0) - h["vie"].get(k, 0.0)))
        monte = c.vie.get(k, 0.0) > h["vie"].get(k, 0.0)
        cause = f"votre vie change ({arbre.CHANGE[iv.ce_qui_change(k, monte, c.direction, s.avant) or ('+' if monte else '-') + k]})"
    elif quoi == "mains":
        cause = "les gestes entrent dans les mains" if sens > 0 else "des gestes se perdent"
    elif quoi == "efforts":
        cause = "vos gens s'y donnent davantage" if sens > 0 else "vos gens s'y donnent moins"
    elif sens > 0:
        cause = "ce que vos gens savent faire"
    else:
        r = iv.reine(s, usage)
        autre = r is not None and r.n != h["reines"].get(usage)
        perdu = _laisses(s, usage, h.get("date", date - date % arbre.AN))
        cause = f"{r.nom} remplace peu à peu ce que l'on faisait" if autre else f"vos gens ont laissé {perdu}" if perdu else "ce que l'on y faisait sert moins"
    return sens, hier, cause


def _terres(s, c, h: dict, usage: str, ici: float, sens: int) -> str:
    """« d'autres terres », dit de deux bandes qui n'avaient pas bouge depuis un an (le huitieme joueur neuf) : QUELLE matiere, et depuis quand."""
    hier = frozenset(h["pays"])
    lot = []
    for m in sorted((hier - c.pays if sens < 0 else c.pays - hier) & noms.DE_LA_TERRE.keys()):
        pays = c.pays | {m} if sens < 0 else c.pays - {m}
        lot.append((abs(math.log(ici / max(0.01, iv.force_si(s, c._replace(pays=pays, matieres=iv.matieres_de(pays, s)), usage)))), m))
    lot = [m for x, m in sorted(lot, reverse=True) if x > 0.005][:2]
    if not lot:
        return "d'autres terres"
    mots = [noms.DE_LA_TERRE[m][0] for m in lot]
    return f"plus {' ni '.join(mots)} depuis un an" if sens < 0 else f"votre terre a maintenant {' et '.join(map(_du, mots))}"


_FEMININS = {"rive", "rivière", "roche noire", "pierre de fer", "terre à semer"}


def _ou_en_trouver(mat: list) -> list:
    """La terre d'abord : la mer etait a cote, et la colonne ne parlait que de l'echange (le neuvieme joueur neuf)."""
    lieux = dict.fromkeys(noms.DE_LA_TERRE[MATIERES[m][1]][1].split(", ou")[0].split(" (")[0] for m in mat if MATIERES[m][1] in noms.DE_LA_TERRE)
    return [x if (x := next(iter(lieux))).startswith("une terre qui") else f"vivre près de : {x}"] if lieux else []


def _du(mot: str) -> str:
    """« de bois » : « du bois » ; « d'argile » : « de l'argile » ; « de chèvres » : « des chèvres »."""
    if mot.startswith("d'"):
        return "des " + mot[2:] if mot[-1] in "sx" else "de l'" + mot[2:]
    return ("des " if mot[-1] in "sx" else "de la " if mot[3:] in _FEMININS else "du ") + mot[3:]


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
    monte: str = ""  # ce qui fait avancer ce qui manque, en une phrase
    marque: str = ""  # ce que le JEU ouvrira (« Les accords commerciaux ») : l'ancien savoir qui le tient ; "" : un geste de l'arbre
    ouvert: int = 0  # c'est fait : l'annee ou le jeu l'a ouvert (0 : pas encore)
    pret: bool = False  # tout y est : il ne manque que l'idee (inventer._devenus_possibles)
    essaye: int = 0  # l'annee ou on l'a essaye pour rien (0 : non)
    cle: str = ""  # le geste (gestes.GESTES) : un clic ouvre sa fiche (a_venir)
    dit: str = ""  # ce que vos gens feraient : « Pour se défendre, on plante des pieux »
    effet: list = field(default_factory=list)  # [(nom du metier, %)] : ce que cela changerait, compte comme pour une vraie invention (inventer.ce_serait)
    avant: int = 0  # l'invention qui tient ce metier aujourd'hui


def horizon(state, tribe_id: int, combien: int = 5) -> list:
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    return _garde(state, tribe, ("horizon", combien), lambda: _horizon(state, tribe, combien))


def a_venir(state, tribe_id: int, l: str) -> Horizon | None:
    """LA FICHE D'UN GESTE QUE L'ON N'A PAS (le septieme joueur neuf, 2026-12-29 : il clique « La fronde », la fiche d'un javelot s'ouvre). None : ce n'est
    plus a venir (appris, ou plus rien ne l'appelle)."""
    return next((e for e in horizon(state, tribe_id, 14) if e.cle == l), None)


SUFFIT = "rien : il suffit de s'y mettre"
ABSENT = "absent de vos terres"
SANS_SUITE = "essayé : cela ne sert pas encore ici"
LOIN = 0.25  # pour le seul metier que l'on encourage : sa suite se montre de plus loin (« Le panneau solaire » a 21 % : non ; a 35 %, la peche ne voyait plus rien venir pendant quatre ans : le neuvieme joueur neuf)
# Et ce qui reste a faire tient dans un pas : a 35 %, le conseil des anciens est proche ; « En vue : le panneau solaire », a 35 % aussi, sous la tente (le
# dixieme joueur neuf). La part faite ne dit pas la distance. (Six parties : le bateau de planches et l'arbalete manquent de 1,2 ; la catapulte de 2,7.)
ECART = 1.5
PROCHE = 0.6  # la part deja faite, a partir de laquelle une chose approche (« Le panneau solaire », a 20 %, chez des laboureurs)


def en_vue(state, tribe_id: int, metier: str):
    """Le geste neuf que ce metier peut attendre si on l'encourage (Horizon), ou None : il plafonne. AVANT de choisir une direction, on sait ce qu'elle
    ouvre (le septieme joueur neuf : la peche de 2 a 45 % en trois ans, puis trois ans de plat, sans un mot)."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None or metier not in USAGES:
        return None
    lot = _garde(state, tribe, ("en_vue", metier), lambda: _horizon(state, tribe, 14, metier))
    return next((e for e in lot if e.metier == USAGES[metier].nom and not e.ouvert and not e.essaye), None)


def _rend_mieux(s, l: str) -> str:
    """Ce qui vaut mieux que ce geste, chez eux, aujourd'hui : « Javelot de chasse rend mieux » (le huitieme joueur neuf : « essayé sans suite » : pourquoi ?)."""
    # « L'hameçon : Javelot de chasse rend mieux » (le neuvieme joueur neuf) : son metier d'abord ; sinon, une chose qui fait la meme chose.
    sien = arbre.CHEZ_QUI.get(l) or ("pecher" if PENCHANTS.get(l, {}).get("eau", 0.0) > 0.0 else "")
    lot = [(u == sien, s.direction.get(u, 0.0), r.nom) for u, x in USAGES.items() if GESTES[l].rend in x.prend and (r := iv.reine(s, u)) is not None and r.nom
           and (u == sien or any(GESTES[g].rend == GESTES[l].rend for g in iv.plat(r.chaine)[1:]))]
    return f"{max(lot)[-1]} rend mieux" if lot else "ce que vos gens font déjà leur suffit"


def recule_par(state, tribe_id: int, e) -> str:
    """POURQUOI UNE BARRE RECULE, en vrai. « Vos gens s'y appliquent moins, ou ont moins de quoi le faire » (le neuvieme joueur neuf) : « ce "ou" n'est pas une
    raison ». e : l'Horizon."""
    tribe = state.tribes[tribe_id]
    s = tribe.savoir
    if not e.marque:
        return "vos gens en ont moins qu'avant"
    a, groupes = ancien(state, tribe_id, e.marque), arbre.groupes(s, e.marque)
    k = min((k for k, b in enumerate(a.besoins) if not b[1]), key=lambda k: (a.besoins[k][2], k), default=0)
    if k >= len(groupes):
        return f"c'est moins qu'avant : {_minuscule(a.besoins[k][0])}"
    el = arbre.elan_de(s)
    l = max(groupes[k], key=lambda x: (arbre.ou_en_est(s, e.marque, x, el), x))
    c, date = arbre.contexte(state, tribe), arbre.date_de(state)
    siens = [x for x in s.techniques if l in iv.plat(x.chaine) and (not x.morte or date - x.morte < arbre.AN)]
    if mat := next((m for x in siens if (m := arbre.perdue(tribe, c, x.chaine))), ""):
        return f"vos gens n'ont plus {mat}"
    if not siens:
        return f"plus personne ne fait : {noms.geste(l)}"
    x = max(siens, key=lambda x: (s.direction.get(x.usage, 0.0) * x.part, x.pic, x.n))
    r, m = iv.reine(s, x.usage), next(m for m in lire(state, tribe_id).metiers if m.id == x.usage)
    if r is not None and r.n != x.n and l not in iv.plat(r.chaine):
        return f"« {r.nom} » prend la place de « {x.nom} »" if r.nom and x.nom else "une autre façon de faire prend la place"
    if m.part < m.avant - 0.003:
        return f"{_minuscule(m.nom)}, {francais.decimal(100 * m.part)} % de vos efforts, contre {francais.decimal(100 * m.avant)} % {m.depuis}"
    return "vos gens savent plus de choses qu'avant, et chacune se mérite un peu plus"


def raison_abandon(state, tribe_id: int, n: int) -> str:
    """Au survol d'une croix : pourquoi (« il faut cliquer » : le neuvieme joueur neuf)."""
    vue = lire(state, tribe_id)
    f = detail(state, tribe_id, n)
    return f"{f.laissee}{vue.noeuds[f.mieux].nom}" if f.mieux in vue.noeuds and f.laissee.endswith(": ") else f.laissee


def plus_en_vue(state, tribe_id: int, l: str) -> str:
    """POURQUOI UNE ANNONCE A QUITTE L'ECRAN ("" : elle est apprise, essayee, ou servirait encore). « La fronde : rien n'y manque », puis plus un mot
    pendant trois ans (le huitieme joueur neuf) : le javelot avait grandi, elle ne valait plus rien."""
    tribe = state.tribes[tribe_id]
    s = tribe.savoir
    if s is None or l not in GESTES or s.maitrise.get(l, 0.0) > 0.05 or l in s.juges:
        return ""
    c = arbre.contexte(state, tribe)
    if iv.sans(l, c) or iv.loin_d_ici(l, c):
        mat = arbre.perdue(tribe, c, ("*main", l))
        return f"vos gens n'ont plus {mat}" if mat else "votre terre n'en donne plus de quoi"
    gr = iv.grandeurs(s)
    if not iv.peut(s, c, gr, l):
        k = max((k for k, v in GESTES[l].veut.items() if gr[k] < v), key=lambda k: GESTES[l].veut[k] / max(0.01, gr[k]), default="")
        return f"il y faut plus de : {noms.grandeur(k)}" if k else ""
    return "" if iv.ou_sert(s, c, l) else _rend_mieux(s, l)


def epuise(state, tribe_id: int) -> list:
    """Ce que leur terre ne donne plus, ou bientot plus (arbre.pertes), le plus grave d'abord."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    return _garde(state, tribe, "epuise", lambda: arbre.pertes(state, tribe))


def par_elle(state, tribe_id: int, metier: str) -> list:
    """CE QUE LA LISTE CONSEILLE PAR CE METIER : la flamme le dit aussi (« La couture : encourager les défenses », et la flamme des défenses parlait
    d'autre chose : le huitieme joueur neuf)."""
    if metier not in USAGES:
        return []
    mots = [f"{x}{_minuscule(USAGES[metier].nom)}" for x in (ENCOURAGER, CONTINUER)]
    return [e for e in [*prochains(state, tribe_id, 6), *horizon(state, tribe_id, 14)] if not e.ouvert and not e.essaye and any(m == mot or m.startswith((mot + " (", mot + ",")) for m in e.mene for mot in mots)]


def a_retrouver(state, tribe_id: int, metier: str) -> list:
    """CE QUE VOS GENS REPRENDRAIENT si l'on encourageait ce metier : les noms (inventer.retrouvables, avec la vie que l'on menerait alors). La flamme le dit
    AVANT le clic : « rien de neuf en vue », disait-elle, et rien sur ce que l'on avait perdu (le onzieme joueur neuf, 2026-12-30)."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None or metier not in USAGES:
        return []

    def lot():
        c, date = arbre.contexte(state, tribe), arbre.date_de(state)
        vie = iv.vie_de(arbre.direction_de(state, tribe, metier, 1.0), c.gens)
        # Dans un an : ce que l'on vient de laisser aura eu le temps de revenir. Meme les petites choses : le journal les dit, le jour ou elles reviennent.
        return [f.nom for _x, f in iv.retrouvables(tribe.savoir, c._replace(vie=vie), date + arbre.AN // 2) if f.nom]
    return _garde(state, tribe, ("a_retrouver", metier), lot)


def _nee_de(s, l: str):
    """L'invention qui a mis ce geste dans leurs mains (None : elle n'est plus la)."""
    vives = [*(t for t in s.techniques if not t.morte), *(f for h in s.facons.values() for f in h.values())]
    # LA PREMIERE NEE, et toujours elle : « L'attelage, avec : Chevaux attelés à la charrue », puis « avec : Nouveau refuge sur pilotis » (le douzieme joueur neuf).
    return min((x for x in vives if x.quoi == l), key=lambda x: (x.ne, x.n), default=None) or next((x for x in vives if l in iv.plat(x.chaine)), None) or next((x for x in [*s.techniques, *s.passees] if x.quoi == l), None)


def _dit_appris(s, l: str, c) -> str:
    """« Le salage : on sale » ne disait rien : l'invention qu'il a donnee, que l'on retrouve dans l'arbre ; puis sa phrase, dans la bulle
    (« Le choix des portées : on se bat à cheval » ne se comprenait pas non plus)."""
    x = _nee_de(s, l)
    if x is None:
        return noms.fait(l)
    return f"avec : {x.nom} ; {noms.effet(x, c.matieres)}" if x.nom else noms.effet(x, c.matieres)


def _horizon(state, tribe, combien: int, vers: str | None = None) -> list:
    """vers : le metier que l'on encouragerait (None : celui d'aujourd'hui)."""
    vers = tribe.encourage if vers is None else vers
    s, c = tribe.savoir, arbre.contexte(state, tribe)
    gr = iv.grandeurs(s)
    bouts = iv.bouts_de(s, c)
    connus = [state.tribes[t] for t in diplo.contacts_of(state, tribe.id) if t in state.tribes and state.tribes[t].savoir is not None]
    lot, loin, mains = [], [], {}  # mains : {geste: (ce qui y mene, combien de gens)}, quand il n'y manque que des gens
    for l, g in GESTES.items():
        if s.maitrise.get(l, 0.0) > 0.05 or l in s.juges or not any(q in bouts for q in g.prend):
            continue
        dur = sorted(((gr[k] / v, k, v) for k, v in g.veut.items() if gr[k] < v))  # ce qui manque le plus d'abord
        non, monte = iv.sans(l, c) or iv.loin_d_ici(l, c), ""
        libre, pres = iv.peut(s, c, gr, l), 0.0  # pres : combien la chose est proche, pour l'ordre
        pret = libre and s.prets.get(l, 0) > 0
        if not libre and (not dur and not non or len(dur) > 2) or iv.sied(l, c) < 0.7 or any(x >= 0.5 and c.vie.get(k, 0.0) < 0.0 for k, x in PENCHANTS.get(l, {}).items()):
            continue  # (« la catapulte approche », chez 83 paysans en paix)
        chez = sorted(o.name for o in connus if o.savoir.maitrise.get(l, 0.0) > 0.6)
        if pret:
            manque, a, mene = PRET, 1.0, []
        elif libre:  # possible depuis toujours : personne n'y pense tant que son metier n'est pas encourage (inventer._devenus_possibles)
            manque, a, mene = SUFFIT, 0.0, []
        elif non.startswith("matiere:"):
            if dur:
                continue
            mat = [nom for nom, (props, _ou) in MATIERES.items() if props.get(g.mat, 0.0) >= 0.8]
            manque, a, mene = f"il faut : {' ou '.join(mat[:3])} ({ABSENT})", 0.0, [*_ou_en_trouver(mat), "l'échange avec un peuple qui en a"]
            if any(m in TENUES and MATIERES[m][1] in c.pays for m in mat):  # les betes sont la, mais sauvages
                manque, mene = f"il faut : {' ou '.join(mat[:3])}, de bêtes que l'on garde", [noms.geste("apprivoiser"), noms.geste("parquer")]
        elif non:
            continue
        else:
            ecart, k, v = dur[0]
            monte = noms.MONTE[k]
            a = max(0.0, min(0.99, gr[k] / v))
            if a < PROCHE:
                if vers and a >= LOIN and v - gr[k] <= ECART:
                    loin.append((-a, l, dur, chez))
                continue
            # LE CONSEIL SE CALCULE, comme pour ce que le jeu ouvre : MIEUX FAIRE ce que l'on fait deja, si cela suffit ; sinon il faut INVENTER autre chose
            # d'abord, et la barre ne bougera pas d'ici la : on n'en montre pas (le quatrieme joueur neuf, 2026-12-29 : « Le cuir » a 99 % trois ans de suite).
            # CE QUI MANQUE EST LA GRANDEUR, pas l'invention qui la porte : « La lecture des courants : faire encore mieux Graines semees pres du camp » et « Le
            # cuir : faire encore mieux Graines semees » etaient justes et incomprehensibles (le sixieme joueur neuf). Ce qui la porte est dans la bulle.
            # S'IL MANQUE DEUX CHOSES, C'EST LA PLUS LONGUE QUI COMPTE. « Le bateau de planches, 79 %, la précision des mains : quelques mois », et sept mois apres :
            # « laissé de côté, il y faut la dureté des outils » (le onzieme joueur neuf, 2026-12-30) : la ligne ne regardait que la premiere.
            voies = [(arbre.chemin(state, tribe, s, {m: (x, x) for m, x in iv.pour_atteindre(s, q, y).items()}, _PORTE[q]), q, y) for _e, q, y in dur]
            (u, fait, ans), k, v = max(voies, key=lambda e: e[0][2])
            dur = sorted(dur, key=lambda e: e[1] != k)
            if u and ans < math.inf:
                deja = _chez_vous(state, tribe, [fait], metier=u)
                # LA BARRE EST CELLE DE CE QUI AVANCE : la grandeur est la meilleure de tous leurs gestes, et ne bouge pas tant que celui que l'on pousse ne l'a
                # pas depassee (« La lame à dents : 85 %, puis 85 % six mois apres, avec la flamme conseillee » : le onzieme joueur neuf).
                pres, a = a, max(0.01, min(0.99, s.maitrise.get(fait, 0.0) / iv.pour_atteindre(s, k, v)[fait]))
                monte = " ".join(noms.IL_Y_FAUT[q] for _e, q, _y in dur)
                manque, mene = f"{PLUS}{noms.grandeur(k)}", [y_mener(u, ans, deja=u == tribe.encourage)]
                monte = f"{monte} {noms.grandeur(k)[:1].upper() + noms.grandeur(k)[1:]} vient surtout, chez vous, de : {deja}." if deja else monte
            else:
                if u:
                    faut = iv.pour_atteindre(s, k, v)[fait]
                    il_faut, ils_sont = arbre.gens_qu_il_faut(state, tribe, u, fait, faut), arbre.gens_de(state, tribe.id)
                    mains[l] = (y_mener(u, math.inf, il_faut, ils_sont, u == tribe.encourage) if il_faut else NOMBREUX,
                                f"Il y faudrait environ {_rond(il_faut)} personnes ; vous êtes {ils_sont}." if 0 < il_faut <= FOIS * ils_sont else "")
                manque, a, mene = DABORD, 0.0, []
        lot.append((-(1.5 if pret else pres or a if a else 0.8 if manque == SUFFIT else 0.7 if manque == DABORD else 0.55 + 0.1 * bool(chez)) - 0.25 * g.gain * iv.convient(l, c.vie), l, manque, a, mene, chez, monte, dur))
    # Ceux que l'on vient d'apprendre, un an durant, en tete.
    out = [Horizon(noms.geste(l), USAGES[s.appris[l]].nom if s.appris.get(l) in USAGES else "", "", 1.0, [], [], _dit_appris(s, l, c), ouvert=arbre.an_de(state, date), avant=getattr(_nee_de(s, l), "n", 0))
           for l, date in reversed(s.ouverts) if l in GESTES and s.maitrise.get(l, 0.0) > 0.0 and arbre.date_de(state) - date < arbre.AN and (x := _nee_de(s, l)) is not None and not getattr(x, "morte", 0) and not getattr(x, "fin", 0)]
    # ON N'ANNONCE QUE CE QUI SERVIRAIT, juge par la regle meme (inventer.ou_sert) : le jour ou c'est possible, on l'essaie, et cela reste. Et CE QUI VA DANS LE
    # SENS DU PEUPLE d'abord : ce qu'il encourage, puis ses grands metiers (le sixieme joueur neuf : trois ans de champs, et le barrage a poissons en tete).
    juges = []
    for v, l, manque, a, mene, chez, monte, dur in sorted(lot, key=lambda e: e[:2])[:3 * combien]:
        g = GESTES[l]
        ici = c if not g.mat or g.mat in c.matieres else c._replace(matieres={**c.matieres, g.mat: (1.0, "")})
        sert = iv.ou_sert(s, ici, l, bouts, gr)
        if not sert:
            continue
        p = iv.pour_lui(sert, vers) or sert[0]
        u = p.usage
        _z, x, effet = iv.ce_serait(s, ici, l, p, arbre.date_de(state), bouts, gr)
        if dict(effet).get(u, 0) <= 0:
            continue  # la place le voulait, le metier n'y gagne rien (« Colliers de mémoire : le savoir −2 % », annonce, jamais venu)
        # Ce que leur terre n'a pas passe apres le reste (« la liste montre le feutre, impossible ici, et cache la corde », le dixieme joueur neuf).
        v += 2.0 if ABSENT in manque and u != vers else 0.0
        juges.append((v - (0.6 if u == vers else 0.0) - min(0.4, 1.5 * s.direction.get(u, 0.0)), l, u, manque, a, mene, chez, monte, dur, noms.effet(x, ici.matieres), [(USAGES[m].nom, y) for m, y in effet]))
    # CE QUE L'ON ENCOURAGE A TOUJOURS UNE SUITE EN VUE, meme loin, et ce qui la retient (le septieme joueur neuf : la peche de 2 a 45 % en trois ans, puis
    # plus rien pendant trois ans, et pas une ligne pour elle). Un metier plafonne : c'est ailleurs que l'on trouve ce qui le relance.
    if vers and not any(e[2] == vers for e in juges):
        for v, l, dur, chez in sorted(loin)[:20]:
            p = next((x for x in iv.ou_sert(s, c, l, bouts, gr) if x.usage == vers), None)
            if p is None:
                continue
            _z, x, effet = iv.ce_serait(s, c, l, p, arbre.date_de(state), bouts, gr)
            if dict(effet).get(p.usage, 0) > 0:
                juges.append((-9.0, l, p.usage, DABORD, -v, [], chez, noms.MONTE[dur[0][1]], dur, noms.effet(x, c.matieres), [(USAGES[m].nom, y) for m, y in effet]))
                break
    for _v, l, u, manque, a, mene, chez, monte, dur, dit, effet in sorted(juges, key=lambda e: e[:2]):
        if len(out) >= combien:
            break
        if manque == PRET:
            mene = ["vos gens vont l'essayer (quelques mois)" if u == vers or s.direction.get(u, 0.0) >= iv.UN_METIER else y_mener(u, 0.5)]
        elif manque == SUFFIT:
            mene = ["vos gens vont l'essayer (un an au plus)" if u == vers else y_mener(u, 1.0)]
        elif manque == DABORD:
            _e, k, x = dur[0]
            # De loin (a > 0), un pas dans ce sens suffit : ce qui donne plus que ce que l'on a.
            pas = [m for m, y in sorted(GESTES.items(), key=lambda e: -e[1].donne.get(k, 0.0)) if y.donne.get(k, 0.0) >= (min(x, 1.1 * gr[k]) if a else x) and iv.peut(s, c, gr, m) and s.maitrise.get(m, 0.0) <= 0.05 and m not in s.juges]
            m, ou = next(((m, ou) for m in pas[:4] if (ou := iv.ou_sert(s, c, m, bouts, gr))), ("", None))
            if m:
                # Chez lui d'abord (« la couture : encourager les défenses », le huitieme joueur neuf : absurde).
                p = iv.pour_lui(ou, vers) or next((x for x in ou if x.usage == arbre.CHEZ_QUI.get(m) and x.gain >= 0.25 * ou[0].gain), ou[0])
                manque, mene = f"{DABORD}{noms.geste(m)}", ["vos gens vont l'essayer (un an au plus)" if p.usage == vers else f"encourager : {_minuscule(USAGES[p.usage].nom)}"]
            elif a:
                # « La précision des mains : filer, tisser, polir, coudre » : aucun n'est un metier de la liste (le neuvieme joueur neuf).
                manque, mene = f"{BEAUCOUP}{noms.grandeur(k)}", [f"de loin, par : {_minuscule(USAGES[_PORTE[k]].nom)}" if k in _PORTE else "c'est encore loin"]
            elif l in mains:
                # « La charpente » a 96 %, le métal a 85 %, chez 213 paysans : rien a inventer d'abord, il ne manque que des gens, et la liste n'en
                # disait rien. Sans barre : aucun metier ne la ferait monter jusqu'au bout.
                manque, mene, monte = DES_GENS, [mains[l][0]], mains[l][1]
            else:
                continue
        out.append(Horizon(noms.geste(l), USAGES[u].nom, manque, a, mene, chez, monte, pret=manque == PRET, cle=l, dit=dit, effet=effet, avant=principale(state, tribe.id, u)))
    # ESSAYE, ET SANS MIEUX : cela se dit un an, la ou on l'attendait (le sixieme joueur neuf : « Le soufflet était à 95 %, il a disparu sans un mot »).
    vains = [Horizon(noms.geste(l), "", SANS_SUITE, 0.0, [], [], _rend_mieux(s, l), cle=l, essaye=arbre.an_de(state, date))
            for l, date in sorted(s.juges.items(), key=lambda e: (-e[1], e[0])) if l in GESTES and arbre.date_de(state) - date < arbre.AN][:4]
    # Appris, dit, puis laisse dans l'annee : « la fronde que j'ai demandée : abandonnée, aucun mot » (le huitieme joueur neuf).
    vains = [Horizon(noms.geste(l), "", SANS_SUITE, 0.0, [], [], f"vos gens n'ont plus {mat}" if (mat := arbre.perdue(tribe, c, x.chaine)) else _rend_mieux(s, l), cle=l, essaye=arbre.an_de(state, date))
             for l, date in reversed(s.ouverts) if l in GESTES and l not in s.juges and arbre.date_de(state) - date < arbre.AN and (x := _nee_de(s, l)) is not None and (getattr(x, "morte", 0) or getattr(x, "fin", 0))][:2] + vains[:3]
    return out[: combien - len(vains)] + vains


# Le metier ou l'on s'attend a voir monter chaque grandeur, s'il y mene presque aussi vite que le plus court (arbre.chemin).
_PORTE = {"chaud": "garder", "fin": "vetir", "fort": "porter", "dur": "batir", "memoire": "retenir", "nombre": "accorder"}


def prochains(state, tribe_id: int, combien: int = 2) -> list:
    """CE QUE LE JEU VA OUVRIR (2026-12-29, le joueur neuf : « ma flamme a fait monter le serment de 50 a 89 %, c'est ce qui m'ouvrira le commerce ;
    c'est la bulle du commerce qui me l'a dit, pas l'arbre ») : les plus proches, en Horizon."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    return _garde(state, tribe, ("prochains", combien), lambda: _prochains(state, tribe, combien))


def _prochains(state, tribe, combien: int) -> list:
    out, vous = [], arbre.gens_de(state, tribe.id)
    # « Fonder un village » reste tant qu'il n'est pas fonde (le cinquieme joueur neuf : « a disparu, alors que je ne l'ai pas fonde »).
    recent = {tid: date for tid, date in tribe.savoir.ouverts if arbre.date_de(state) - date < arbre.AN or tid == "sedentarite" and not a_un_village(state, tribe.id)} if tribe.savoir is not None else {}
    for k, (tid, mot) in enumerate(arbre.OUVRIRA.items()):
        if tid in recent and tid in tribe.knowledge and (a := ancien(state, tribe.id, tid)) is not None and a.ouvre:
            # LA REUSSITE SE DIT LA OU L'ON REGARDAIT LA BARRE (le quatrieme joueur neuf : « Fonder un village disparait sans un mot »).
            # « Les pelletiers du village : c'est ouvert », a qui n'a pas de village (le neuvieme joueur neuf).
            ouvre = a.ouvre if a_un_village(state, tribe.id) or not a.ouvre.startswith(("Métier du village", "À bâtir au village")) else f"{SANS_VILLAGE}{_minuscule(a.ouvre)}"
            out.append((-1, 0, -recent[tid], k, Horizon(mot, "", "", 1.0, [], [], ouvre, tid, arbre.an_de(state, recent[tid]))))
            continue
        a = None if tid in tribe.knowledge else ancien(state, tribe.id, tid)
        if a is None or a.sait or not a.ouvre:
            continue
        n = len(arbre._GROUPES[tid])
        mains = min((x for _m, _ok, x in a.besoins[:n]), default=1.0)
        vecu = [m for m, ok, _x in a.besoins[n:] if not ok]
        # LE SENS DU PEUPLE D'ABORD (le sixieme joueur neuf : trois ans de champs, et rien sur les champs dans « Ce qui approche »).
        sien = arbre.MARQUES[tid][2] == tribe.encourage
        if mains < (0.3 if sien else PROCHE) or len(vecu) > 1:
            continue
        # « La tour de guet : encourager les réserves, et être 1700 », a 386 personnes : cela n'approche pas (le onzieme joueur neuf). En dernier, avec sa raison.
        loin = hors_de_portee(a.ans, a.gens, vous)
        reste = [(g, b) for g, b in enumerate(a.besoins) if not b[1]]
        if not reste:  # tout y est : il vient a la prochaine quinzaine
            continue
        # LA PHRASE DIT CE QUI MANQUE LE PLUS, comme la barre : « 20 semaines pres de cereales : 0 sur 20 », et pas « semer mieux » a qui n'en a pas au pays.
        g, (mot_manque, _ok, _x) = min(reste, key=lambda e: (e[1][2], e[0]))
        a_barre = 0.0 if loin and g < n else min(0.99, *(b[2] for _g, b in reste))
        if loin and g < n:
            mot_manque = DES_GENS
        elif g < n:
            # La meme chose que sa fiche (ancien) : « Jarre cuite à vivres » ici, « Cuir tanné » la-bas, pour la meme barre (le dixieme joueur neuf).
            mot_manque = mot_manque.split(" ou ")[0] if mot_manque.startswith((ENCORE, REPRENDRE)) else f"savoir faire : {noms.geste(a.avance)}"
        # LA BARRE EST CELLE DE CE QUI MANQUE LE PLUS (« Un camp de plus » : 96 %, puis 33 % le jour ou la deuxieme condition est sortie de l'ombre).
        out.append((2 if loin else 0 if sien else 1, bool(vecu), -mains, k, Horizon(mot, USAGES[a.metier].nom if a.metier else "", mot_manque, a_barre, [foule(a.gens, vous) if loin else y_mener(a.metier, a.ans, a.gens, deja=a.metier == tribe.encourage) if g < n else f"cela se vit, puis : {_minuscule(USAGES[a.metier].nom)}" if a.metier in USAGES else SE_VIT], [], a.ouvre, tid)))
    out.sort(key=lambda e: e[:4])
    faits, siens, autres, loin = ([e[-1] for e in out if e[0] == k] for k in (-1, 0, 1, 2))
    return (faits + siens[:1] + autres + siens[1:] + loin)[:combien]


def chemin_fait(state, tribe_id: int, tid: str) -> float:
    """Ou en est ce peuple d'une etape du jeu : ce qui lui manque le plus."""
    a = ancien(state, tribe_id, tid)
    return min((b[2] for b in a.besoins), default=0.0) if a is not None else 0.0


SANS_VILLAGE = "quand vous aurez un village : "
SE_VIT = "cela se vit : aucun métier à encourager"
ENCOURAGER, CONTINUER = "encourager : ", "continuer : "


BIEN_PLUS = 1.5  # au-dela, « être 1700 », dit a un peuple de 386, n'est pas un conseil (le onzieme joueur neuf, 2026-12-30)
NOMBREUX = "il y faut un peuple bien plus nombreux"
FOULE = "il faudrait être environ "
FOIS = 2.5  # au-dela, le nombre s'enfuit d'un mois a l'autre
DES_GENS = "il y faut plus de gens"  # et dans « ce qui y mene », combien : « encourager : la pêche (dès 220 gens) »


def _rond(gens: int) -> str:
    """Un seul arrondi partout : la ligne disait « 13 000 », et sa fiche « 12830 » (le douzieme joueur neuf)."""
    n = 10 ** max(1, len(str(gens)) - 2)
    return f"{math.ceil(gens / n) * n:,}".replace(",", " ")


def foule(gens: int, vous: int = 0) -> str:
    """« Il y faut un peuple bien plus nombreux » : de combien ? (le douzieme joueur neuf, 2026-12-30). Pas au-dela de FOIS fois ce qu'ils sont : « environ 430 »,
    puis 480, 620, 990 et 1 500 en quinze semaines, a population egale ; ils faisaient de moins en moins ce geste (le meme)."""
    if vous and gens > FOIS * vous:
        return NOMBREUX
    return f"{FOULE}{_rond(gens)}" if gens > 0 else NOMBREUX


def trop_peu(e) -> bool:
    """Cette annonce demande un peuple bien plus grand : elle vient en dernier."""
    return bool(e.mene) and e.mene[0].startswith((FOULE, NOMBREUX))


def hors_de_portee(ans: float, gens: int, vous: int) -> bool:
    """Leurs mains n'y suffiront pas, meme s'ils ne faisaient que cela, avant d'etre bien plus nombreux."""
    return ans == math.inf and gens > BIEN_PLUS * vous


def y_mener(metier: str, ans: float, gens: int = 0, vous: int = 0, deja: bool = False) -> str:
    """Ce que le joueur peut faire pour ce qui manque, et dans combien de temps, si rien d'autre ne change (arbre.chemin). vous : combien ils sont ; deja :
    ce metier est encourage (« encourager : les réserves », dit pendant sept ans a qui les encourage : le onzieme joueur neuf)."""
    if metier not in USAGES:
        return SE_VIT
    nom = f"{CONTINUER if deja else ENCOURAGER}{_minuscule(USAGES[metier].nom)}"
    if ans == math.inf:
        if vous and hors_de_portee(ans, gens, vous):
            return foule(gens, vous)
        # « Et plus de gens », a cote de « un peuple de 180 : atteint » : combien ? (le onzieme joueur neuf)
        return f"{nom} (dès {_rond(gens)} gens)" if gens > 0 else f"{nom} (il y faut plus de mains)"
    return f"{nom} ({'quelques mois' if ans < 0.75 else 'un an environ' if ans < 1.5 else f'{round(ans)} ans environ'})"


MIEUX = 0.05  # l'avance d'un voisin dans un metier (en progres), a partir de laquelle on le dit


def _presque(a: str, b: str) -> bool:
    """« Chasse +14 %, vous +12 % » : rien a en faire (le septieme joueur neuf)."""
    if not a.endswith("%"):
        return False
    x, y = (float(v.strip("+−% ").replace(",", ".") or 0) * (-1 if v.startswith("−") else 1) if v else 0.0 for v in (a, b))
    return abs(x - y) < 4.0


def ailleurs(state, tribe_id: int, combien: int = 4) -> list:
    """CE QUE FONT LES AUTRES : [(peuple, metier, leur facon, la votre, ce que ca change, chez eux, chez vous, son id)] : ou un peuple connu
    est le plus en avance sur vous. Les nombres sont ceux de la colonne de droite des arbres (« force au combat », « +69 % », « +22 % »)."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return []
    village = a_un_village(state, tribe_id)
    out = []
    for t in diplo.contacts_of(state, tribe_id):
        o = state.tribes.get(t)
        if o is None or o.savoir is None or not o.savoir.rend:
            continue
        for u in USAGES:
            x, y, la, ici = iv.reine(o.savoir, u), iv.reine(tribe.savoir, u), arbre.progres(o.savoir, u), arbre.progres(tribe.savoir, u)
            # Mieux DANS LE JEU (ce que vous saviez deja d'une vieille partie compte aussi).
            if x is None or y is None or la < ici + MIEUX:
                continue
            # CE QU'ILS ONT ET PAS VOUS, d'abord : « surtout Comptes de marchand gravés », que le joueur avait deja (le sixieme joueur neuf).
            siens = {iv.plat(z.chaine) for z in tribe.savoir.techniques if z.usage == u and not z.morte}
            x = next((z for z in sorted((z for z in o.savoir.techniques if z.usage == u and not z.morte and z.part >= 0.15), key=lambda z: (-z.part, z.n)) if iv.plat(z.chaine) not in siens), x)
            eux, nous = noms.technique(x, o.savoir), noms.technique(y, tribe.savoir)
            # La meme facon, et ils en tirent plus : « personne ne fait mieux que vous » etait faux (le troisieme joueur neuf).
            nous = "la même façon, moins bien" if eux == nous or iv.plat(x.chaine) == iv.plat(y.chaine) else nous
            (mot, val), (_mot, val_nous) = (effet_en_deux(_effet_jeu(u, v, village=village)) for v in (la, ici))
            if val != val_nous and not _presque(val, val_nous):
                out.append((ici - la, o.name, USAGES[u].nom, eux, nous, a_eux(mot), val, val_nous, t))
    out.sort()
    vus, lot = set(), []
    for _v, *rang in out:
        if rang[1] not in vus:
            vus.add(rang[1])
            lot.append(tuple(rang))
    return lot[:combien]


def principale(state, tribe_id: int, usage: str) -> int:
    """L'invention par laquelle ce peuple fait surtout ce metier (0 : aucune)."""
    vue, r = lire(state, tribe_id), iv.reine(state.tribes[tribe_id].savoir, usage)
    return vue.une.get(r.n, 0) if vue is not None and r is not None else 0


def comment_copier(state, tribe_id: int, autre: int) -> str:
    """Comment ce qu'ils savent vient chez nous (arbre.voisins_de : la regle meme)."""
    f = next((f for s, f in arbre.voisins_de(state, state.tribes[tribe_id]) if s is state.tribes[autre].savoir), 0.0)
    if f >= 0.35:
        return "Vos échanges avec eux vous l'apprennent peu à peu."
    if f:
        return "Vous êtes voisins : cela s'apprend peu à peu ; une route d'échange irait plus vite."
    return "Pour l'apprendre d'eux : une route d'échange, ou vivre à côté d'eux."


# ----------------------------------------------------------------------------------------------------------------------
# EN DEUX MOTS : ou va ce peuple, sa derniere invention, ce qui donne un ancien savoir
# ----------------------------------------------------------------------------------------------------------------------


@dataclass
class Resume:
    """Ou va un peuple : ce qu'il fait le plus, ce qui monte, ce qui baisse, sa vie."""

    surtout: list  # [Metier] : les deux ou trois ou ils s'appliquent le plus
    monte: list  # [(Metier, points de % gagnes en un an)], le plus fort d'abord
    baisse: list  # [(Metier, points de % perdus en un an)]
    vie: list  # les traits forts de sa vie : ["la vie en marche", "le sacré"]


MONTE = 0.015  # la part des efforts gagnee ou perdue en un an, a partir de laquelle on le dit


def resume(vue: Vue) -> Resume:
    rang = sorted(vue.metiers, key=lambda m: (-m.part, m.id))
    surtout = [m for m in rang[:3] if m.part >= 0.12][:3] or rang[:1]
    ecart = sorted(((m, m.part - m.avant) for m in vue.metiers), key=lambda e: (-e[1], e[0].id))
    return Resume(surtout, [(m, round(100 * d)) for m, d in ecart if d >= MONTE][:2], [(m, round(100 * d)) for m, d in reversed(ecart) if d <= -MONTE][:2],
                  [nom for nom, v in sorted(vue.vie, key=lambda e: -e[1]) if v >= 0.35][:2])


def _minuscule(nom: str) -> str:
    return nom[:1].lower() + nom[1:]


def phrase(vue: Vue, qui: str = "Vos gens", detail: int = 2) -> str:
    """OU VA CE PEUPLE, en une ligne. qui : « Vos gens », « Les Maeil », « Ils ». detail : combien de metiers qui montent, qui baissent (a l'etroit : moins)."""
    rs = resume(vue)
    s = f"{qui} s'appliquent surtout à : " + ", ".join(f"{_minuscule(m.nom)} {round(100 * m.part)} %" for m in rs.surtout)
    if rs.monte and detail:
        s += "  ·  monte : " + ", ".join(f"{_minuscule(m.nom)} +{d}" for m, d in rs.monte[:detail])
    if rs.baisse and detail:
        s += "  ·  baisse : " + ", ".join(f"{_minuscule(m.nom)} −{-d}" for m, d in rs.baisse[:detail])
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
        if x is None or y is None or x.n not in eux.une or y.n not in nous.une:
            continue
        a, b, nx, ny = set(iv.plat(x.chaine)), set(iv.plat(y.chaine)), eux.noeuds[eux.une[x.n]], nous.noeuds[nous.une[y.n]]
        if a == b or nx.nom == ny.nom:
            continue
        (mot, val), (mot_nous, val_nous) = effet_en_deux(a_eux(m.effet)), effet_en_deux(next(o.effet for o in nous.metiers if o.id == m.id))
        lot.append((m.part, Ecart(m.id, m.nom, nx.nom, ny.nom, nx.dit, ny.dit, nx.n, mot or a_eux(mot_nous), val, val_nous, 1 - len(a & b) / len(a | b))))
    lot = [e for _p, e in sorted(lot, key=lambda pe: (-pe[1].loin, -pe[0], pe[1].usage))]
    # UNE CHOSE, UNE LIGNE : leur arc sert a la chasse, a la peche et a la guerre ; il se dit une fois (la guerre d'abord), le reste apres.
    noms_: dict = {}
    for e in lot:
        if e.eux not in noms_ or e.usage == TOUJOURS:
            noms_[e.eux] = e
    return list(noms_.values()) + [e for e in lot if noms_[e.eux] is not e]


# Ce que l'arbre dit a « vous » (arbre.situation, _NEE, _MOTS), dit d'un autre peuple.
_EUX = (("vous avez", "ils ont"), ("vous aviez", "ils avaient"), ("vos chèvres", "leurs chèvres"), 
    ("vous nourrissent", "les nourrissent"), ("vous menace", "les menace"), ("vous êtes", "ils sont"), ("près de vous", "près d'eux"), ("chez vous", "chez eux"),
    ("Votre peuple", "Ce peuple"), ("votre ", "leur "), ("vos ", "leurs "), ("Vos ", "Leurs "),
)


def a_eux(s: str) -> str:
    """« vos gens vivent près de l'eau » : « leurs gens vivent près de l'eau »."""
    for vous, eux in _EUX:
        s = s.replace(vous, eux)
    return s


def derniere(vue: Vue) -> Noeud | None:
    """La derniere invention QUI A PRIS chez ce peuple (rien : il n'en a pas encore). Pas un essai : le joueur neuf (2026-12-29) a cherche au
    printemps, sans la trouver, celle que la barre du haut annoncait a l'automne."""
    lot = [n for n in vue.noeuds.values() if n.quand > 0 and n.etat in ("reine", "vive") and not n.retour]
    return max(lot, key=lambda n: (n.quand, n.n)) if lot else None


# CE QUE VEUT UN OBJECTIF, dans les memes mots partout (le joueur neuf : « Savoir semer » a faire, quand l'arbre montre un champ des le premier
# jour ; et sa page s'appelait « Les semailles, et le mur de pieux »).
BUTS = {"semis": "Semer chaque année", "sedentarite": "Savoir vivre sur place", "huttes": "Savoir camper"}


@dataclass
class Ancien:
    """UN SAVOIR D'AVANT (la poterie, les semailles...) que le jeu demande encore : ce qui le donne ici."""

    nom: str  # son ancien nom : ne se montre pas (l'arbre ne le connait pas)
    geste: str  # ce que l'arbre en montre : « La tente »
    ouvre: str  # ce qu'il permet dans le jeu : « Campements : jusqu'a 2 (bouton Camper ici) »
    sait: bool
    metier: str  # le metier a encourager pour ce qui manque ("" : aucun, cela se vit)
    besoins: list  # [(ce qu'il faut, fait ?, ou l'on en est de 0 a 1)] : des gestes, puis ce qu'il faut avoir vecu
    titre: str = ""  # ce que le jeu ouvre, en quelques mots (OUVRIRA), sinon le geste
    avance: str = ""  # le geste que ce metier fera avancer, le premier qui manque ("" : les mains savent tout, il reste a vivre)
    ans: float = math.inf  # dans combien d'annees il fera assez bien ce geste-la, si on l'encourage (inf : jamais avec si peu de mains)
    gens: int = 0  # et alors, combien il faudrait etre (arbre.gens_qu_il_faut)


def _gestes_mots(g) -> str:
    noms_ici = [noms.geste(l) for l in g]
    return noms_ici[0] if len(noms_ici) == 1 else ", ".join(noms_ici[:-1]) + " ou " + noms_ici[-1]


ENCORE = "faire encore mieux : "
REPRENDRE = "reprendre : "  # ce peuple l'a fait, et l'a laisse
PRET = "tout est prêt : l'idée peut venir"
PLUS = "un peu plus de : "
BEAUCOUP = "beaucoup plus de : "
DABORD = "inventer d'abord : "


def _chez_vous(state, tribe, gestes, combien: int = 1, metier: str = "", laisses: bool = False) -> str:
    """LES INVENTIONS DE L'ARBRE qui font deja ces gestes (« Vivres séchés ») ; "" : aucune. Le jeu demandait « le séchage des vivres », « l'impôt »,
    « l'art de monter » a qui avait Vivres sechés, Impôt commun et Bergers a cheval sous les yeux : cinq fois « contradiction » dans le rapport du
    troisieme joueur neuf (2026-12-29). Il le fait, pas encore assez bien : on le dit, avec le nom qu'il connait. metier : dans ce metier-la, s'il l'y
    fait (« faire encore mieux : Troc sur parole, encourager : l'accord », et ce troc est sur la ligne de l'echange). laisses : ce qu'il a laisse."""
    vue = lire(state, tribe.id) if tribe.savoir is not None else None
    lot = [vue.noeuds[n] for l in gestes if (n := _au_geste(state, tribe.id, vue, l, metier) or _au_geste(state, tribe.id, vue, l))] if vue is not None else []
    return " ou ".join(list(dict.fromkeys(nd.nom for nd in lot if nd.etat in (("abandonnee",) if laisses else ("reine", "vive", "essai"))))[:combien])


def ancien(state, tribe_id: int, tid: str) -> Ancien | None:
    """Ce qui donne un ancien savoir a ce peuple : les gestes que ses mains doivent tenir (arbre.MARQUES), et ce qu'il doit avoir vecu."""

    tribe = state.tribes.get(tribe_id)
    if tribe is None or tid not in arbre.MARQUES or tid not in tech.TECHS:
        return None
    t = tech.TECHS[tid]
    s = tribe.savoir
    e = arbre.elan_de(s) if s is not None else None
    out = []
    for k, g in enumerate(arbre.groupes(s, tid)):
        ou = {l: arbre.ou_en_est(s, tid, l, e) if s is not None else 0.0 for l in g}
        a = max(ou.values(), default=0.0)
        # Le geste le mieux tenu d'abord : c'est par lui que cela vient.
        rang = sorted(g, key=lambda l: (-ou[l], g.index(l)))
        a = 1.0 if s is not None and arbre.etape(s, tid, k, e) >= 1.0 else a
        deja = _chez_vous(state, tribe, [l for l in rang if ou[l] >= 0.5 * a], 2) if 0.05 <= a < 1.0 else ""
        # « Savoir faire : le mur de pierre (32 %) », a qui en a eu pendant vingt-neuf ans (le quatrieme joueur neuf) : il l'a laisse.
        jadis = _chez_vous(state, tribe, [l for l in rang if ou[l] >= 0.5 * a], 1, laisses=True) if 0.05 <= a < 1.0 and not deja else ""
        out.append((f"{ENCORE}{deja}" if deja else f"{REPRENDRE}{jadis}" if jadis else _gestes_mots(rang[:3]), a >= 1.0, min(1.0, a)))
    aide = bool(learning._neighbors_know(state, tribe_id, tid))
    for cond in t.conds:
        a, b, mot = learning.cond_progress(state, tribe, cond, aide)
        out.append((learning.shown_progress(cond, a, b, mot, " : "), a >= b, min(1.0, a / b) if b else 1.0))
    if tech.closed(tribe, t):
        out.append(("votre peuple a pris une autre voie", False, 0.0))
    geste = BUTS.get(tid) or vient_de(tid, 1)
    geste = geste[:1].upper() + geste[1:]
    # Le metier qui fait vraiment avancer le geste qui manque : c'est lui qu'il faut encourager.
    metier, avance, ans = arbre.MARQUES[tid][2] if s is None else "", "", math.inf
    for g, (_mot, ok, _a) in zip(arbre.groupes(s, tid), out):
        if not ok and s is not None:
            metier, avance, ans = arbre.qui_y_mene(state, tribe, s, tid, g)
            avance = avance or max(g, key=lambda l: arbre.ou_en_est(s, tid, l, e))
            metier = metier or arbre.CHEZ_QUI[avance]
            break
    gens = arbre.gens_qu_il_faut(state, tribe, metier, avance, arbre.il_faut(s, tid, avance, arbre.Elan(e.jours, frozenset()))) if avance and ans == math.inf and s.maitrise.get(avance, 0.0) > 0.05 else 0
    return Ancien(t.name, geste, arbre.ouvre_mots(t, tribe), tid in tribe.knowledge, metier, out, arbre.OUVRIRA.get(tid) or geste, avance, ans, gens)


@lru_cache(maxsize=512)
def vient_de(tid: str, n: int = 2) -> str:
    """En une ligne, les gestes qui donnent un ancien savoir (n choix au plus par groupe) : « le labour ou le choix du grain »."""
    if tid not in arbre.MARQUES:
        return ""
    return ", et ".join(_gestes_mots(g[:n]) for g in arbre._GROUPES[tid])


def arme(state, tribe_id: int) -> str:
    """L'arme que ses guerriers ont surtout en main : « Javelot à crochet » ("" : il n'a pas d'arbre)."""
    return arbre.fait(state.tribes[tribe_id], "frapper") if tribe_id in state.tribes else ""


def au_village(state, tribe_id: int) -> str:
    """Ce que l'arbre donne a un village : « récoltes +56 %, naissances au village +6 % » (le joueur neuf : « la fiche du village ne dit rien des savoirs »)."""
    vue = lire(state, tribe_id)
    lot = [m.effet for m in vue.metiers if m.id in ("cultiver", "elever", "batir", "garder") and m.effet] if vue is not None else []
    return ", ".join(lot)


def porteur(state, tribe_id: int, tid: str) -> int:
    """L'invention de l'arbre par laquelle ce peuple tient un ancien savoir (0 : il ne le tient pas) : c'est elle que l'on montre, jamais le nom
    d'une deuxieme liste."""
    vue = lire(state, tribe_id)
    if vue is None or tid not in arbre.MARQUES or tid not in state.tribes[tribe_id].knowledge:
        return 0
    return _au_geste(state, tribe_id, vue, arbre.tient(state.tribes[tribe_id].savoir, tid))


def _au_geste(state, tribe_id: int, vue: Vue, l: str, metier: str = "") -> int:
    s = state.tribes[tribe_id].savoir
    rang = {"reine": 3, "vive": 2, "essai": 1, "abandonnee": 0}
    lot = [x for x in s.techniques + s.passees + [f for d in s.facons.values() for f in d.values()] if x.n in vue.une and l in iv.plat(x.chaine) and (not metier or x.usage == metier)]
    return vue.une[max(lot, key=lambda x: (iv.plat(x.chaine)[-1] == l, rang[vue.noeuds[vue.une[x.n]].etat], -x.n)).n] if lot else 0


def nommee(state, tribe_id: int, texte: str) -> int:
    """L'invention dont parle cette nouvelle du journal (0 : aucune) : le plus long nom qu'on y lit."""
    vue = lire(state, tribe_id)
    if vue is None:
        return 0
    if "grand tournant" in texte:  # « Votre peuple a adopte le grand tournant La domestication » : l'invention par laquelle ce peuple y est venu
        s = state.tribes[tribe_id].savoir
        return next((_au_geste(state, tribe_id, vue, arbre.tient(s, tid)) for tid, t in tech.TECHS.items() if t.turning and tid in arbre.MARQUES and f"grand tournant {t.name} " in texte), 0)
    debut = next((x for x in (arbre.OUVRE, "Vos gens savent faire : ") if texte.startswith(x)), "")
    if debut:  # « Vos gens le font assez bien, maintenant : la tente. Campements... »
        geste = texte[len(debut):].split(".")[0].split(" (")[0]
        return next((_au_geste(state, tribe_id, vue, l) for l in GESTES if noms.geste(l) == geste), 0)
    dits = [(len(nd.nom), n) for n, nd in vue.noeuds.items() if nd.nom.lower() in texte.lower()]
    return max(dits)[1] if dits else 0


def manque(state, tribe_id: int, tid: str) -> str:
    """CE QUI MANQUE ENCORE A CE PEUPLE-LA pour un ancien savoir, a mettre apres « il faut » : « savoir faire : le labour » (il ne le fait pas),
    « faire encore mieux : Serment (45 %) » (il le fait, pas assez : le joueur neuf, 2026-12-29, voyait une croix rouge sur ce que son arbre
    montrait deja), « encore : un camp, 12 semaines sur 26 » (les mains savent, il reste a vivre)."""
    a = ancien(state, tribe_id, tid)
    if a is None:
        return ""
    for (dit, fait, x), g in zip(a.besoins, arbre.groupes(state.tribes[tribe_id].savoir, tid)):
        if not fait:
            tribe = state.tribes[tribe_id]
            e = arbre.elan_de(tribe.savoir) if tribe.savoir is not None else None
            mieux = max(g, key=lambda l: (arbre.ou_en_est(tribe.savoir, tid, l, e), -g.index(l))) if tribe.savoir is not None else ""
            if x < 0.05 or not mieux:
                return f"savoir faire : {_gestes_mots(g[:2])}"
            return f"{dit if dit.startswith((ENCORE, REPRENDRE)) else f'savoir faire : {noms.geste(mieux)}'} ({max(1, min(99, round(100 * x)))} %)"
    reste = [dit for dit, fait, _x in a.besoins if not fait]
    return f"encore : {reste[0][:1].lower() + reste[0][1:]}" if reste else ""


def exemple(state, tribe_id: int, tid: str, c=None) -> tuple:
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
    c = c or arbre.contexte(state, tribe)
    if SOURCES[ch[0]].pays and SOURCES[ch[0]].pays not in c.pays or any(iv.sans(l, c) for l in ch[1:]):
        return "", "votre terre n'a pas ce qu'il faut"
    return noms.geste(ch[-1]), ""


def idee(state, tribe_id: int, gardee=()) -> str:
    """Le geste qu'un des votres va montrer a tous (l'evenement « enfant_prodige ») : arbre.idee, garde le temps d'une quinzaine. "" : aucun."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None or tribe.savoir is None:
        return ""
    l = _garde(state, tribe, ("idee", *gardee), lambda: arbre.idee(state, tribe, gardee)[0])
    return noms.geste(l) if l else ""
