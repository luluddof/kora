"""L'ARBRE QUI POUSSE, dans la partie (2026-12-29) : il REMPLACE la recherche.

inventer.py sait inventer ; ici on lui dit la situation VRAIE d'un peuple, et on rend au jeu ce que ses inventions changent :

  direction_de   ce que font les gens : chasse, champs, metiers, soldats, guerres, routes, chantiers (la DIRECTION que prend un peuple)
  pays_de        ce que donne sa terre (Tribe.terre, note chaque semaine par learning.update_practice_steps) et ce que l'echange apporte
  semaine_steps  toutes les deux semaines, un peuple pratique, essaie, copie ses voisins, oublie
  marquer        LES MARQUES : les anciens savoirs (tech.TECHS) ne s'etudient plus ; un peuple en porte la marque quand ses mains savent le faire
                 (la poterie : on cuit l'argile) ET que la vie l'a permis (tech.Cond). Les batiments, les metiers, les evenements les lisent.
  effets         ce que rend chaque metier change les nombres du jeu (tech.bonuses), sans palier

Personne ne choisit une technique : on change la situation (s'installer, commercer, se battre), ou l'on encourage UN metier (Tribe.encourage).
Allume par state.research["vivant"] (le menu ; une vieille partie au chargement) ; eteint, la recherche d'avant tourne (les essais).
Module de simulation : jamais pygame, jamais state.viewer ; le hasard vient de la graine, du peuple et de la semaine.
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import replace
from typing import NamedTuple

from src.kora import approach, batiments, chiefs, diplo, goods, guerre, learning, noms, systems, tech, turning, villages
from src.kora import inventer as iv
from src.kora.gamestate import is_human, note
from src.kora.gestes import GESTES, PENCHANTS, SOURCES, USAGES, VIES
from src.kora.log import LogKind
from src.kora.places import band_of, site_of

PAS = 2  # semaines entre deux pas d'un peuple
AN = 52 // PAS
MEMOIRE = 52  # semaines ou l'on se sert encore de ce qu'une terre donnait
# Ce que vaut un metier encourage (les autres y perdent d'autant : les mains sont les memes), et ce qui s'y ajoute : un petit metier (5 % des
# efforts) n'en recevait que 9 %, et trois ans de champs encourages ne menaient a aucun village (le joueur neuf, 2026-12-29).
ENCOURAGE, ENCOURAGE_PLUS = 1.7, 0.04
# UNE DIRECTION TENUE PESE DE PLUS EN PLUS : onze ans de champs encourages ne donnaient que 7 % des efforts, et deux parties jouees l'une vers la mer,
# l'autre vers les champs, se ressemblaient comme deux jumelles (le cinquieme joueur neuf, 2026-12-29 ; mesure : 1,07 fois l'ecart du hasard).
TENU, TENU_ANS = 0.12, 7.0
ALLURE = 0.8  # la vitesse de l'histoire (1 : celle des mesures de tools/essai_universel.py)
HABITUDE = 0.10  # combien vite les habitudes suivent la vie


def allume(state) -> bool:
    return bool((getattr(state, "research", None) or {}).get("vivant"))


# ----------------------------------------------------------------------------------------------------------------------
# LA TERRE
# ----------------------------------------------------------------------------------------------------------------------

DONNE = {
    "plaine": ("herbe", "gibier", "terre", "vent", "eau"), "vallee": ("eau", "eau_vive", "rive", "terre", "herbe", "bois", "gibier"),
    "steppe": ("herbe", "gibier", "vent", "terre"), "savane": ("herbe", "gibier", "terre", "vent", "bois"), "foret": ("bois", "gibier", "eau", "terre"),
    "jungle": ("bois", "gibier", "eau", "terre"), "colline": ("bois", "gibier", "eau_vive", "eau", "herbe", "fer", "roche_noire"),
    "montagne": ("eau_vive", "eau", "vent", "gibier", "fer"), "cote": ("rive", "vent", "eau", "sable", "sel"), "desert": ("sable", "vent"),
    "toundra": ("gibier", "vent", "eau"), "marais": ("eau", "rive", "herbe", "bois", "terre", "fer"),
}
RESSOURCE = {k: (k,) for k in ("argile", "chevres", "aurochs", "chevaux", "rennes", "sel", "ocre", "cuivre", "etain", "silex", "obsidienne", "bois")}
RESSOURCE.update(poisson=("rive",), cereales=("terre", "herbe", "cereales"), racines=("terre", "racines"))
SEMENCES = frozenset(("cereales", "racines"))
BETES = ("aurochs", "chevres", "chevaux", "rennes")


def vu(tribe, terrains, ressources, tick: int) -> None:
    """Cette semaine, ce peuple a vecu sur ces sols, pres de ces ressources."""
    for t in terrains:
        for m in DONNE.get(t.value, ()):
            tribe.terre[m] = tick
    for r in ressources:
        for m in RESSOURCE.get(r, ()):
            tribe.terre[m] = tick


SERRES = 400  # gens : meme sans village, un grand peuple qui marche doit s'organiser


def pays_de(state, tribe) -> frozenset:
    """Ce que la terre lui donne, et « voisins » s'il connait un autre peuple (on n'adopte personne quand on est seul au monde)."""
    out = {m for m, t in tribe.terre.items() if state.tick_count - t <= MEMOIRE and m != "combat"}
    if diplo.contacts_of(state, tribe.id):
        out.add("voisins")
    # Ce que chacun doit au chef commence quand on vit serre : un village, ou des centaines de gens (« Memoire de l'impot » chez 128 nomades).
    if goods.has_village(state, tribe.id) or gens_de(state, tribe.id) >= SERRES:
        out.add("village")
    return frozenset(out)


ICI = 4  # semaines : ou ils vivent ce mois-ci


def ici_de(state, tribe) -> frozenset:
    return frozenset(m for m, t in tribe.terre.items() if state.tick_count - t <= ICI and m != "combat")


class Perte(NamedTuple):
    """UNE MATIERE QUE LEUR TERRE NE DONNE PLUS, ou bientot plus."""

    mat: str  # « bois » (noms.DE_LA_TERRE)
    age: int  # semaines depuis qu'ils n'en ont plus vu ; au-dela de MEMOIRE, c'est perdu
    touche: list  # les metiers qui y perdent, le plus touche d'abord


SECHE = 26  # semaines sans en voir : on previent, il en reste autant pour y retourner


def pertes(state, tribe, ages=None) -> list:
    """CE QU'ILS VONT PERDRE, OU ONT PERDU, EN QUITTANT UNE TERRE. (Le huitieme joueur neuf, 2026-12-29 : partis dans une savane sans arbres, un an plus
    tard cinq nombres tombaient le meme jour, le charbon « appris » etait « abandonné », et la seule raison dite etait « d'autres terres ».)
    ages : (de, a) semaines ; sinon de SECHE jusqu'a un an apres la perte."""
    s = tribe.savoir
    if s is None:
        return []
    de, a = ages or (SECHE, 2 * MEMOIRE)
    lot = [(m, state.tick_count - t) for m, t in sorted(tribe.terre.items()) if m != "combat" and de <= state.tick_count - t <= a]
    if not lot:
        return []
    c, out = contexte(state, tribe), []
    utiles = {GESTES[l].pays for l in s.maitrise if l in GESTES} | {x.pays for x in SOURCES.values()}
    for m, age in lot:
        avec, sans = (c._replace(pays=p, matieres=iv.matieres_de(p, s)) for p in (c.pays | {m}, c.pays - {m}))
        if avec.matieres == sans.matieres and m not in utiles:
            continue
        perdu = []
        for u in USAGES:
            x, y = iv.force_si(s, avec, u), iv.force_si(s, sans, u)
            if y < 0.97 * x:
                perdu.append((y / x, u))
        # Ce qui se dira perdu se dit avant : un essai de 7 % (le salage) partait sans prevenir (le neuvieme joueur neuf).
        # Et ce qui s'est dit « bientot » se dit le jour venu (« Bientôt plus de rive : 6 sem. », puis rien, et la ligne partie : le douzieme joueur neuf).
        if not perdu:
            vifs = [x for x in s.techniques if not x.morte and x.part >= 0.02] + [f for h in s.facons.values() for f in h.values()]
            perdu = [(1.0, x.usage) for x in vifs if iv.demande(x.chaine, avec, sans)]
        # Perdu depuis des mois, ce qui en vivait est deja laisse : ces metiers-la, dans l'annee.
        if not perdu and age > MEMOIRE:
            quand = date_de(state) - (age - MEMOIRE) // PAS - 2
            morts = [x for x in s.techniques if x.morte >= max(1, quand)] + [f for f in s.passees if f.fin >= max(1, quand)]
            perdu = [(1.0, x.usage) for x in morts if iv.demande(x.chaine, avec, sans)]
        if perdu:
            out.append(Perte(m, age, list(dict.fromkeys(u for _x, u in sorted(perdu)))))
    return sorted(out, key=lambda p: (-len(p.touche), p.mat))


def perdue(tribe, c, chaine) -> str:
    """La matiere que cette chaine demande et que leur terre ne donne plus : « de bois » ("" : aucune)."""
    for m in sorted(m for m in tribe.terre if m not in c.pays and m in noms.DE_LA_TERRE):
        pays = c.pays | {m}
        if iv.demande(chaine, c._replace(pays=pays, matieres=iv.matieres_de(pays, tribe.savoir)), c):
            return noms.DE_LA_TERRE[m][0]
    return ""


# ----------------------------------------------------------------------------------------------------------------------
# LA DIRECTION : ce que font les gens
# ----------------------------------------------------------------------------------------------------------------------

# Ce que tout peuple fait un peu, quoi qu'il arrive (part des mains).
FOND = {"chasser": 0.02, "pecher": 0.0, "cultiver": 0.01, "elever": 0.01, "garder": 0.05, "vetir": 0.055, "batir": 0.035, "porter": 0.03, "frapper": 0.03,
        "proteger": 0.02, "echanger": 0.015, "retenir": 0.03, "accorder": 0.03, "croire": 0.04}
METIER = {"potiers": "garder", "sauniers": "garder", "tisserands": "vetir", "pelletiers": "vetir", "tailleurs": "batir", "pecheurs": "pecher", "calculateurs": "retenir",
          "mineurs": "echanger", "bucherons": "batir", "teinturiers": "croire", "obsidiennes": "echanger", "ambriers": "croire", "fondeurs": "frapper"}
# CE QU'UN PEUPLE A CHOISI POUSSE AUSSI : ce qu'il a bati (par village), l'approche de son chef envers les autres, le caractere de ce chef.
BATI = {
    "huttes": (("batir", 0.02),), "maisons": (("batir", 0.03),), "maison_longue": (("batir", 0.05),), "fosses": (("garder", 0.03),), "sechoir": (("garder", 0.02), ("chasser", 0.01)), "grenier": (("garder", 0.05),),
    "enclos": (("elever", 0.08),), "puits": (("cultiver", 0.02),), "palissade": (("proteger", 0.06),), "tour": (("proteger", 0.04), ("retenir", 0.01)), "guerriers": (("frapper", 0.09),),
    "foyer": (("accorder", 0.03),), "autel": (("croire", 0.05),), "pierre": (("croire", 0.05), ("retenir", 0.01)), "conseil": (("accorder", 0.06),), "monument": (("croire", 0.07), ("batir", 0.03)),
    "atelier": (("vetir", 0.02), ("garder", 0.02), ("batir", 0.02)), "place": (("echanger", 0.07), ("porter", 0.02)),
}
APPROCHE = {
    "conquerant": (("frapper", 0.10), ("proteger", 0.02)), "protecteur": (("accorder", 0.06), ("croire", 0.04), ("echanger", 0.02)), "marchand": (("echanger", 0.08), ("porter", 0.05)),
    "paisible": (("croire", 0.04), ("batir", 0.03), ("cultiver", 0.02)), "mefiant": (("proteger", 0.09), ("frapper", 0.02)), "affame": (("chasser", 0.05), ("frapper", 0.05)),
    "soumis": (("garder", 0.03),), "retif": (("frapper", 0.06), ("proteger", 0.03)),
}
CHEF = {
    "chasseur": ("chasser", 0.05), "tueur_loups": ("chasser", 0.04), "guerrier": ("frapper", 0.06), "querelleur": ("frapper", 0.03), "sage": ("retenir", 0.05), "conteur": ("retenir", 0.04),
    "rassembleur": ("accorder", 0.05), "genereux": ("echanger", 0.03), "prudent": ("garder", 0.04), "ambitieux": ("croire", 0.03),
}
ANNEE_AUX_CHAMPS = 0.6  # des semailles a la recolte, puis plus rien : la part de l'annee ou les champs prennent des mains
SOUVENIR = 156  # semaines : une bataille marque un peuple trois ans
QUETE = 0.62  # la part de la vie que prend la nourriture (le reste : FOND, et ce que la partie demande)


def situation(state, tribe) -> list:
    """CE QUI POUSSE CE PEUPLE : [(usage, part des mains, pourquoi)], du vecu de la partie."""
    out = []
    bandes = [b for b in state.bands.values() if b.tribe_id == tribe.id and b.population > 0]
    gens = max(1, sum(b.population for b in bandes))
    pays = pays_de(state, tribe)
    chasse = cueille = champs = soldats = foyers = 0
    bati: dict = {}
    metiers: dict = {}
    en_marche = chantier = 0
    for b in bandes:
        o = villages.occupations(state, b)
        chasse, cueille, champs, soldats = chasse + o["chasse"], cueille + o["cueillette"], champs + o["champs"], soldats + o["soldats"]
        for cid, n in o["metiers"].items():
            metiers[cid] = metiers.get(cid, 0) + n
        if b.village:
            site = site_of(state, b)
            if site is not None:
                foyers += 1
                # L'ANNEE ENTIERE, pas la saison : sans cela « Les champs » allaient de 12 % l'hiver a 34 % l'ete dans tous les villages du monde a la fois,
                # et leurs recoltes avec (2026-12-29 ; le joueur neuf : « dix peuples montent aux champs ensemble »).
                an = ANNEE_AUX_CHAMPS * max(site.data.champs, len(site.data.fields)) * villages.FIELD_HANDS * villages.ACTIVE_NORM
                autres = o["chasse"] + o["cueillette"] + o["champs"]
                an = min(an, autres)
                reste = (autres - an) / max(1, o["chasse"] + o["cueillette"])
                champs, chasse, cueille = champs + an - o["champs"], chasse + (reste - 1.0) * o["chasse"], cueille + (reste - 1.0) * o["cueillette"]
                for k, n in site.data.buildings.items():
                    if n:
                        bati[k] = bati.get(k, 0) + 1
                if site.data.build or site.data.queue:
                    chantier += b.population
        elif b.kind != "armee":
            en_marche += b.population
    actifs = max(1, chasse + cueille + champs + soldats + sum(metiers.values()))
    betes = sum(1 for m in BETES if m in pays)
    # OU ILS VIVENT CE MOIS-CI : la terre se rappelle l'eau un an, et « La pêche 16 % : vos gens vivent près de l'eau », en pleine savane, a cote de « Bientôt plus
    # de rive » (le douzieme joueur neuf, 2026-12-30).
    au_bord = "rive" in ici_de(state, tribe)
    eau = 0.30 if au_bord and "poisson" in _pres(tribe) else 0.16 if au_bord else 0.0
    troupeau = min(0.45, 0.08 * betes + 0.10 * ("herbe" in pays and "bois" not in pays) + 0.10 * tribe.troupeau)
    dehors = QUETE * (chasse + cueille) / actifs
    out.append(("chasser", dehors * (1.0 - eau) * (1.0 - troupeau), "la chasse et la cueillette vous nourrissent"))
    out.append(("pecher", dehors * eau, "vos gens vivent près de l'eau"))
    out.append(("elever", dehors * (1.0 - eau) * troupeau, "les troupeaux paissent près de vous"))
    if "terre" in pays:
        out.append(("cultiver", QUETE * champs / actifs + (0.05 if SEMENCES & pays else 0.02), "vos champs" if champs else "des céréales ou des racines poussent ici" if SEMENCES & pays else "vos gens sèment un peu de ce qu'ils ramassent"))
    for cid, n in sorted(metiers.items()):
        out.append((METIER.get(cid, "echanger"), 0.9 * n / actifs, f"vos {goods.CRAFTS[cid].name.lower()}" if cid in goods.CRAFTS else "vos métiers"))
    guerres = guerre.wars_of(state, tribe.id)
    if soldats:
        out.append(("frapper", 0.7 * soldats / actifs, "vos guerriers sont partis"))
    if guerres:
        out.append(("frapper", 0.12, "vous êtes en guerre"))
        out.append(("proteger", 0.09, "vous êtes en guerre"))
    routes = len(goods.routes_of(state, tribe.id))
    if routes:
        out.append(("echanger", min(0.20, 0.05 * routes), f"{routes} route{'s' if routes > 1 else ''} d'échange"))
        out.append(("porter", min(0.14, 0.035 * routes), f"{routes} route{'s' if routes > 1 else ''} d'échange"))
    out.append(("porter", 0.06 * en_marche / gens, "vos bandes marchent"))
    out.append(("proteger", 0.03 * (1.0 - en_marche / gens), "un village ne fuit pas"))
    out.append(("garder", 0.06 * (1.0 - en_marche / gens), "un village a des réserves"))
    if chantier:
        out.append(("batir", 0.12 * chantier / gens, "un chantier"))
    if tribe.prestige > 0:
        out.append(("croire", min(0.06, 0.0005 * tribe.prestige), "votre prestige et vos rites"))
    if state.tick_count < tribe.feast_until:
        out.append(("croire", 0.05, "la grande fête"))
    for k, n in sorted(bati.items()):
        for u, x in BATI.get(k, ()):
            out.append((u, x * n / foyers, batiments.BUILDINGS[k].name.lower()))
    for u, x in APPROCHE.get(tribe.approach, ()):
        out.append((u, x, f"votre chef : {approach.APPROACHES[tribe.approach][0].lower()}"))
    chef = chiefs.chief_of(state, tribe.id)
    for t in chef.traits if chef is not None else ():
        if t in CHEF:
            out.append((*CHEF[t], f"{chef.name}, votre chef : {chiefs.TRAITS[t].name.lower()}"))
    depuis = state.tick_count - tribe.terre.get("combat", -9999)
    if depuis < SOUVENIR and not guerres:
        out.append(("frapper", 0.08 * (1.0 - depuis / SOUVENIR), "le souvenir des combats"))
        out.append(("proteger", 0.06 * (1.0 - depuis / SOUVENIR), "le souvenir des combats"))
    if tribe.famine_during_winter:
        out.append(("garder", 0.06, "la faim du dernier hiver"))
    menace = min((diplo.relation(state, tribe.id, t) for t in state.diplo.neighbors.get(tribe.id, ()) if t in state.tribes), default=0.0)
    if menace < -15 and not guerres:
        out.append(("proteger", min(0.06, -0.0012 * menace), "un voisin vous menace"))
    out.append(("accorder", min(0.10, 0.02 * math.log2(1.0 + gens / 60.0)), "il faut s'entendre à si nombreux"))
    out.append(("retenir", min(0.08, 0.012 * math.log2(1.0 + gens / 60.0)), "il y a plus à se rappeler"))
    return [x for x in out if x[1] > 0.0005]


def pres_de_l_eau(state, band) -> bool:
    return any("rive" in DONNE.get(state.world.terrain(x).value, ()) for x in state.world.hexes_in_radius(band.position, 1)) or "poisson" in state.world.resources_near(band.position)


def dehors(state, band) -> dict:
    """{metier: la part} de ceux d'une bande qui cherchent la nourriture dehors et ne sont ni a la chasse ni a la cueillette : a la peche (si CETTE bande est pres de
    l'eau : le sixieme joueur neuf voyait « 4 a la peche » dans la savane), pres des betes, aux semis (un village a ses champs, occupations). {} : un peuple sans arbre."""
    t = state.tribes.get(band.tribe_id)
    if t is None or t.savoir is None or not t.savoir.direction:
        return {}
    d, pays = t.savoir.direction, pays_de(state, t)
    sienne = {u: d.get(u, 0.0) for u in ("chasser", "pecher", "elever", "cultiver")}
    if any(b.village for b in state.bands.values() if b.tribe_id == t.id):
        sienne["cultiver"] = 0.0
    if not any(m in pays for m in BETES):
        sienne["elever"] = 0.0
    if sienne["pecher"]:
        lot = [b for b in state.bands.values() if b.tribe_id == t.id and b.population > 0]
        eau = sum(b.population for b in lot if pres_de_l_eau(state, b))
        sienne["pecher"] = min(3.0 * sum(sienne.values()), sienne["pecher"] * sum(b.population for b in lot) / eau) if eau and pres_de_l_eau(state, band) else 0.0
    tot = sum(sienne.values())
    return {u: x / tot for u, x in sienne.items() if u != "chasser" and x > 0.0} if tot > 0 else {}


def il_manque(state, tribe, usage: str) -> str:
    """CE QUE LA TERRE NE DONNE PAS a ce metier ("" : rien) : la flamme des champs, trois ans allumee sans une cereale au pays, ne le disait pas (le sixieme joueur neuf)."""
    pays = pays_de(state, tribe)
    if usage == "cultiver" and not SEMENCES & pays:
        return "Ni céréales ni racines sauvages près de vos gens : ils sèment peu, et sans elles pas de village de paysans."
    if usage == "elever" and not any(m in pays for m in BETES):
        return "Aucune bête à garder près de vos gens : ni chèvres, ni aurochs, ni chevaux, ni rennes."
    if usage == "pecher" and "rive" not in ici_de(state, tribe):
        return "Vos gens vivent loin de l'eau."
    if usage == "echanger" and "voisins" not in pays:
        return "Vous ne connaissez encore aucun peuple avec qui échanger."
    return ""


def _pres(tribe) -> set:
    return {k[4:] for k in tribe.practice if k.startswith("res:")}


def tenu_de(tribe, metier: str = "") -> float:
    """Combien d'annees d'encouragement ce metier garde (Savoir.voulu) ; metier "" : celui que l'on encourage aujourd'hui."""
    return tribe.savoir.voulu.get(metier or tribe.encourage, 0.0) if tribe.savoir is not None else 0.0


def _vouloir(s: iv.Savoir, metier: str) -> None:
    """UNE DIRECTION SE GAGNE ET SE PERD AU MEME PAS. Suivre six mois un conseil d'un autre metier remettait a zero deux ans de peche, sans un mot
    (le sixieme joueur neuf, 2026-12-29) : maintenant, cela coute six mois."""
    pas = 1.0 / AN
    s.voulu = {u: x - pas for u, x in s.voulu.items() if u != metier and x > pas} | ({metier: min(TENU_ANS, s.voulu.get(metier, 0.0) + pas)} if metier else {})


def direction_de(state, tribe, encourage: str | None = None, dans: float = 0.0) -> dict:
    """{usage: la part des mains} ; ce que la vie demande maintenant (les habitudes suivent : HABITUDE). encourage, dans : et si le chef encourageait
    celui-la, dans tant d'annees ?"""
    vise = tribe.encourage if encourage is None else encourage
    voulu = tribe.savoir.voulu if tribe.savoir is not None else {}
    d = dict(FOND)
    if "rive" in pays_de(state, tribe):
        d["pecher"] = 0.02
    for u, x, _pourquoi in situation(state, tribe):
        d[u] += x
    if d.get(vise, 0.0) > 0:
        d[vise] = d[vise] * ENCOURAGE + ENCOURAGE_PLUS
    for u in sorted({vise, *voulu}):
        if d.get(u, 0.0) > 0:
            d[u] += TENU * max(0.0, min(1.0, (voulu.get(u, 0.0) + (dans if u == vise else -dans)) / TENU_ANS))
    # « Marchands en pirogue », chez un peuple qui ne connait personne (le neuvieme joueur neuf, 2026-12-29) : l'echange commence avec le premier voisin.
    if "voisins" not in pays_de(state, tribe):
        d["echanger"] = 0.0
    t = sum(d.values())
    return {u: d[u] / t for u in USAGES}


def gens_de(state, tid: int) -> int:
    return sum(b.population for b in state.bands.values() if b.tribe_id == tid and b.population > 0)


def voisins_de(state, tribe) -> tuple:
    """De qui l'on peut copier : ceux avec qui l'on commerce d'abord, puis ceux que l'on cotoie."""
    routes = set()
    for r in goods.routes_of(state, tribe.id):
        routes.update((r.exporter, r.importer))
    lot = []
    for t in sorted(set(diplo.contacts_of(state, tribe.id)) | routes):
        autre = state.tribes.get(t)
        if t == tribe.id or autre is None or autre.savoir is None:
            continue
        pres = t in state.diplo.neighbors.get(tribe.id, ())
        f = 0.35 if t in routes else 0.25 if pres and diplo.allied(state, tribe.id, t) else 0.15 if pres else 0.0
        if f:
            lot.append((f, t))
    lot.sort(key=lambda x: (-x[0], x[1]))
    return tuple((state.tribes[t].savoir, f) for f, t in lot[:4])


def ennemi_de(state, tribe):
    """CONTRE QUI l'on s'arme : le plus fort de ceux qui nous font la guerre, sinon le voisin qui nous aime le moins (None : personne)."""
    guerres = [t for t in guerre.wars_of(state, tribe.id) if state.tribes[t].savoir is not None]
    if guerres:
        return state.tribes[max(guerres, key=lambda t: (gens_de(state, t), -t))]
    lot = [(diplo.relation(state, tribe.id, t), t) for t in sorted(state.diplo.neighbors.get(tribe.id, ())) if t in state.tribes and state.tribes[t].savoir is not None and not diplo.allied(state, tribe.id, t)]
    return state.tribes[min(lot)[1]] if lot else None


def contexte(state, tribe, direction: dict | None = None, voisins: bool = False) -> iv.Contexte:
    pays = pays_de(state, tribe)
    s = tribe.savoir
    d = direction or (s.direction if s is not None and s.direction else direction_de(state, tribe))
    g = max(20, gens_de(state, tribe.id))
    autre = ennemi_de(state, tribe)
    vie = iv.vie_de(d, g)
    return iv.Contexte(g, d, pays, iv.matieres_de(pays, s or iv.Savoir()), voisins_de(state, tribe) if voisins else (), vie, contre=iv.en_face(autre.savoir) if autre is not None else {},
                       habitude={k: s.coutume.get(k, x) for k, x in vie.items()} if s is not None else {}, ici=ici_de(state, tribe))


# ----------------------------------------------------------------------------------------------------------------------
# LES MARQUES : ce que les anciens savoirs veulent dire, en gestes
# ----------------------------------------------------------------------------------------------------------------------

# id -> (les gestes : « a|b+c » = (a ou b) et c ; la maitrise qu'il faut ; le metier et la chaine que l'on recoit quand un autre l'apporte).
MARQUES = {
    "epieu": ("lancer|emmancher", 0.7, "chasser", "*main tailler emmancher"),
    "cueillette": ("tresser|panier", 0.7, "garder", "*main tresser panier"),
    "fumage": ("secher", 0.7, "garder", "*feu secher"),
    "peche": ("tailler|nouer|radeau", 0.7, "pecher", "*main tailler emmancher"),
    "peaux": ("ecorcher|coudre", 0.8, "vetir", "*main ecorcher coudre"),
    "huttes": ("tente|pieux|terre_crue", 0.7, "batir", "*main ecorcher tente"),
    "rites": ("chanter|garder_feu|peindre|festoyer|dresser", 0.8, "croire", "*voix chanter"),
    "palabres": ("jurer|festoyer|chanter|donner_betes|juger", 0.8, "accorder", "*voix jurer"),
    "arc": ("plier", 0.6, "chasser", "*main tailler plier"),
    "troupeau": ("parquer|apprivoiser|suivre|affourager", 1.2, "elever", "*gibier suivre apprivoiser"),
    "salaison": ("saler", 0.6, "garder", "*feu secher saler"),
    "pirogue": ("coque|radeau|coracle", 0.6, "porter", "*bras radeau coque"),
    "portage": ("trainer|bater|coudre", 0.9, "porter", "*bras trainer"),
    "reperes": ("marquer|feux|guetter_ciel|reciter", 0.9, "retenir", "*main marquer"),
    "conte": ("reciter|peindre", 1.0, "retenir", "*voix reciter"),
    "mariages": ("donner_betes|jurer|festoyer|adopter", 1.1, "accorder", "*voix jurer"),
    "guetteurs": ("feux|charpente|guetter_ciel|marquer", 1.0, "retenir", "*feu feux"),
    "semis": ("semer", 0.7, "cultiver", "*sol semer"),
    "poterie": ("cuire", 0.6, "garder", "*main modeler cuire"),
    "filets": ("nouer", 0.6, "pecher", "*main tresser nouer"),
    "chiens": ("apprivoiser|suivre", 0.9, "elever", "*gibier suivre apprivoiser"),
    "campement": ("pieux|terre_crue|tente|dresser", 1.2, "batir", "*bras pieux"),
    "chefferie": ("ranger|part_due|tirer_sort|heriter|sacrer", 0.6, "accorder", "*voix jurer ranger"),
    "confederation": ("ranger|tirer_sort|jurer|voter|adopter", 1.4, "accorder", "*voix jurer tirer_sort"),
    "palissade": ("pieux", 0.6, "proteger", "*bras pieux"),
    "champs": ("labourer|trier|fumer_terre|arroser|reposer|bruler_champ", 0.6, "cultiver", "*sol semer trier"),
    "chevres": ("parquer|apprivoiser|affourager|choisir", 0.8, "elever", "*gibier suivre parquer"),
    "greniers": ("engranger", 0.6, "garder", "*bras pieux engranger"),
    "maisons": ("terre_crue|charpente|briques|ajuster", 0.8, "batir", "*main terre_crue"),
    "ancetres": ("dresser|rassembler|chanter|garder_feu", 1.3, "croire", "*voix chanter"),
    "echanges": ("bater|radeau|coque|trainer|jurer", 1.2, "echanger", "*voix jurer"),
    "messagers": ("jurer|marquer|monter|cordelettes", 1.1, "accorder", "*voix jurer"),
    "haches": ("polir|aiguiser", 0.7, "batir", "*main tailler polir"),
    "jachere": ("reposer|fumer_terre", 0.7, "cultiver", "*sol semer reposer"),
    "bovins": ("atteler|parquer|choisir|affourager", 0.9, "elever", "*gibier suivre parquer"),
    "tissage": ("tisser|fouler", 0.6, "vetir", "*main tresser tisser"),
    "freres": ("jurer|rassembler|part_due", 1.2, "accorder", "*voix jurer"),
    "megalithes": ("dresser", 0.8, "croire", "*bras dresser"),
    "routes": ("bater|rouler|aplanir|greer|coque", 0.7, "porter", "*gibier suivre apprivoiser bater"),
    "comptage": ("marquer|compter|cordelettes", 0.7, "retenir", "*main marquer"),
    "nombres": ("compter|sceller|cordelettes", 0.7, "retenir", "*main marquer compter"),
    "valeurs": ("peser|compter|sceller", 0.9, "echanger", "*main marquer compter"),
    "argent_pese": ("peser", 0.6, "echanger", "*main marteler peser"),
    "peages": ("part_due|peser", 0.8, "accorder", "*voix jurer part_due"),
    "torches": ("brandon|feux", 0.6, "frapper", "*feu brandon"),
    "enceintes": ("fosse|ajuster|briques", 1.2, "proteger", "*bras fosse"),
    "siege": ("contrepoids|treuil|lever", 0.7, "frapper", "*bras lever"),
    "araire": ("labourer+atteler", 0.7, "cultiver", "*sol semer labourer"),
    "festins": ("festoyer|cailler", 0.8, "croire", "*feu secher festoyer"),
    "lait": ("cailler", 0.6, "garder", "*gibier suivre parquer cailler"),
    "grand_chef": ("ranger", 1.2, "accorder", "*voix jurer ranger"),
    "otages": ("jurer|donner_betes", 1.3, "accorder", "*voix jurer"),
    "biens_prestige": ("marteler|teindre|peindre|polir|fondre", 0.8, "croire", "*main peindre"),
    "clan": ("jurer|chanter|festoyer|donner_betes", 0.9, "accorder", "*voix jurer"),
    "sedentarite": ("semer|secher|enfouir|engranger|parquer+pieux|terre_crue|tente|fosse", 0.8, "batir", "*bras pieux"),
    "domestication": ("apprivoiser|parquer", 0.9, "elever", "*gibier suivre apprivoiser"),  # suivre des betes sauvages n'est pas les apprivoiser
    "terre_ancetres": ("chanter|dresser|rassembler|garder_feu", 1.0, "croire", "*voix chanter"),
    "cite": ("part_due|ranger|loi|tirer_sort|voter|solder|confrerie+terre_crue|briques|charpente|ajuster", 1.0, "accorder", "*voix jurer part_due"),
    "steppe": ("monter|atteler|bater|cailler|fouler", 0.8, "elever", "*gibier suivre apprivoiser monter"),
    "fonte": ("fondre", 0.5, "frapper", "*feu charbon fondre"),
    "roue": ("rouler", 0.6, "porter", "*bras trainer rouler"),
    "bronze": ("allier", 0.5, "frapper", "*feu charbon fondre allier"),
    "etain": ("allier", 1.0, "echanger", ""),
    "canaux": ("rigole|barrer", 0.8, "cultiver", ""),
    "briques": ("briques", 0.6, "batir", "*main terre_crue briques"),
    "temple": ("rassembler|dresser|ajuster", 1.0, "croire", "*bras dresser rassembler"),
    "sceaux": ("sceller|ecrire", 0.6, "retenir", "*main modeler sceller"),
    "grenier_temple": ("engranger+part_due|festoyer|rassembler", 0.9, "garder", ""),
    "palais": ("part_due|loi+ajuster|briques|charpente", 1.0, "accorder", ""),
    "chariots": ("rouler+atteler", 0.6, "porter", "*bras trainer rouler"),
    "transhumance": ("affourager|choisir|suivre", 1.6, "elever", "*gibier suivre"),
    "feutre": ("fouler", 0.6, "vetir", "*main fouler"),
    "char": ("rouler+atteler|monter", 1.0, "frapper", ""),
    "arc_composite": ("lamer", 0.6, "frapper", "*main tailler plier lamer"),
    "horde": ("monter+ranger", 1.0, "frapper", ""),
    "don": ("jurer|donner_betes|festoyer|marquer", 1.0, "echanger", "*voix jurer"),
    "propulseur": ("propulser", 0.6, "chasser", "*main tailler lancer propulser"),
    "brulis": ("bruler_champ", 0.6, "cultiver", "*sol semer bruler_champ"),
    "peintures": ("peindre", 0.6, "croire", "*main peindre"),
    "rabattages": ("suivre|jurer|ranger", 1.3, "chasser", ""),
    "chamanes": ("chanter|reciter|guetter_ciel", 1.1, "croire", "*voix chanter"),
    "deesse": ("chanter|modeler|dresser|rassembler", 1.1, "croire", "*voix chanter"),
    "irrigation": ("arroser", 0.6, "cultiver", ""),
    "jetons": ("compter|sceller+modeler|cuire", 0.8, "retenir", ""),
    "cheval": ("monter", 0.6, "elever", "*gibier suivre apprivoiser monter"),
    "cuivre": ("marteler|fondre", 0.6, "frapper", "*main marteler"),
    "fromage": ("cailler", 1.4, "garder", ""),
    "kourganes": ("fosse|dresser", 1.2, "croire", "*bras fosse"),
    "dolmens": ("dresser|ajuster", 1.0, "croire", "*bras dresser"),
    "calendrier_soleil": ("guetter_ciel+dresser", 0.8, "retenir", "*ciel guetter_ciel"),
    "calendrier_lune": ("guetter_ciel+marquer|compter|cordelettes", 0.8, "retenir", "*ciel guetter_ciel"),
}
assert set(MARQUES) == set(tech.TECHS) - set(tech.START_KNOWLEDGE)
_GROUPES = {k: tuple(tuple(g.split("|")) for g in m[0].split("+")) for k, m in MARQUES.items()}
assert all(l in GESTES for gs in _GROUPES.values() for g in gs for l in g)
# CES MARQUES-LA DISENT « CE METIER EST BIEN FAIT », pas « ce geste-la est connu » : ce que les gens y font vraiment compte, quel que soit le geste. « Mon
# progrès détruit mon autel » (le neuvieme joueur neuf, 2026-12-29) : l'autel demandait des chants, ils priaient avec des colliers, et la barre reculait ; dans
# six mondes, 99 % des peuples priaient d'une facon que la liste ne connaissait pas (sous une tente, dans une maison).
LARGES = frozenset(("epieu", "peche", "huttes", "campement", "rites", "ancetres", "terre_ancetres", "palabres", "clan", "freres", "conte", "reperes", "troupeau"))
assert all(len(_GROUPES[k]) == 1 for k in LARGES)


# Au-dela de huit savoirs, chacun demande 17 % de maitrise de plus que le premier : l'histoire garde l'allure de l'ancien jeu. Au-dela de vingt-deux, 4 %
# seulement : a 40 savoirs (une partie de 44 ans), il en fallait plus que des mains n'en ont jamais (5), et plus rien ne venait.
LIBRES, FREIN, MURS, FREIN_MUR = 8, 0.17, 22, 0.04
CHAQUE_JOUR = 0.6  # la part d'un metier qui fait ainsi : tout le monde ou presque
VITE = 0.7  # ce que vaut le frein pour un geste de chaque jour (1 : comme les autres ; 0 : il n'attend rien, et l'an 17 avait 28 savoirs au lieu de 17)


def besoin(s: iv.Savoir, tid: str, n: int | None = None) -> float:
    """La maitrise qu'il faut dans chaque geste pour porter cette marque : plus un peuple en porte (n), plus la suivante demande de metier."""
    n = len(s.semes) if n is None else n
    return MARQUES[tid][1] * (1.0 + FREIN * max(0, min(n, MURS) - LIBRES) + FREIN_MUR * max(0, n - MURS))


class Elan(NamedTuple):
    """Les gestes qui attendent moins que les autres pour porter une marque."""

    jours: frozenset  # CE QUE TOUT LE MONDE FAIT CHAQUE JOUR : l'impot etait la facon principale de s'accorder, et la maison du conseil disait encore « il faut savoir faire l'impot »
    vises: frozenset  # CE QUE LE CHEF ENCOURAGE : sa barre reste ou elle etait ce jour-la


def elan_de(s: iv.Savoir) -> Elan:
    jours = {iv.plat(t.chaine)[-1] for t in s.techniques if not t.morte and t.part >= CHAQUE_JOUR}
    if not s.vise:
        return Elan(frozenset(jours), frozenset())
    metier, _n, tenus = s.vise
    return Elan(frozenset(jours.union(tenus)), frozenset(iv.gestes_du_metier(s, metier)))


def _tenir_la_barre(s: iv.Savoir, metier: str) -> None:
    """CE QUE L'ON ENCOURAGE GARDE SA BARRE : le nombre de savoirs de ce jour-la, et les gestes que tous y ont faits chaque jour depuis (quand les gens
    passaient de l'impot a une facon plus neuve de s'accorder, « Les accords commerciaux » tombait de 86 a 57 % en une saison)."""
    if not metier:
        s.vise = ()
        return
    if not s.vise or s.vise[0] != metier:
        s.vise = (metier, len(s.semes), ())
    e = elan_de(s)
    s.vise = (*s.vise[:2], tuple(sorted(e.jours & e.vises | set(s.vise[2]))))


def il_faut(s: iv.Savoir, tid: str, geste: str, e: Elan) -> float:
    """La maitrise de ce geste qui suffit a cette marque. LA BARRE DE CE QUE L'ON ENCOURAGE NE MONTE PLUS (2026-12-29, le troisieme joueur neuf : trois
    ans a suivre le conseil de l'ecran, et « Fonder un village » reculait de 84 a 78 %, parce que d'autres savoirs etaient venus entre-temps)."""
    barre, faut = MARQUES[tid][1], besoin(s, tid, min(s.vise[1], len(s.semes)) if geste in e.vises else None)
    return barre * (faut / barre) ** VITE if geste in e.jours else faut


def groupes(s: iv.Savoir | None, tid: str) -> tuple:
    """Les gestes qui donnent cette marque A CE PEUPLE : ceux de la liste, et, pour un metier entier (LARGES), ceux par lesquels il le fait."""
    if s is None or tid not in LARGES:
        return _GROUPES[tid]
    g = _GROUPES[tid][0]
    siens = dict.fromkeys(iv.plat(t.chaine)[-1] for t in s.techniques if t.usage == MARQUES[tid][2] and not t.morte and t.part >= 0.1)
    return (g + tuple(l for l in siens if l in GESTES and l not in g),)


def ou_en_est(s: iv.Savoir, tid: str, geste: str, e: Elan) -> float:
    """Ce geste, assez bien fait pour cette marque ? (1 : oui.)"""
    return s.maitrise.get(geste, 0.0) / il_faut(s, tid, geste, e)


def sait_faire(s: iv.Savoir, tid: str, e: Elan | None = None) -> bool:
    """Ses mains en tiennent tous les gestes. Une fois tenus, ils le restent (Savoir.tenus) : le besoin monte avec le nombre de savoirs, et le
    joueur neuf voyait « Les semailles : fait » devenir « 99 % » vingt-huit semaines apres."""
    if tid in s.tenus:
        return True
    e = elan_de(s) if e is None else e
    return all(etape(s, tid, k, e) >= 1.0 for k in range(len(_GROUPES[tid])))


def etape(s: iv.Savoir, tid: str, k: int, e: Elan) -> float:
    """OU EN EST L'ETAPE k DE CETTE MARQUE (1 : faite). UNE ETAPE FAITE LE RESTE. « Le village est un piège : j'encourage les champs, la maison retombe ;
    j'encourage les maisons, les graines retombent » (le huitieme joueur neuf, 2026-12-29 : 77, 74, 92, 90, puis 84 % en trois ans)."""
    if tid in s.tenus or f"{tid}:{k}" in s.tenus:
        return 1.0
    return max((ou_en_est(s, tid, l, e) for l in groupes(s, tid)[k]), default=0.0)


LOIN_DEVANT = 12  # annees : au-dela, le conseil ne donne plus de date


def qui_y_mene(state, tribe, s: iv.Savoir, tid: str, groupe) -> tuple:
    """(le metier a encourager, le geste qu'il fera avancer, dans combien d'annees : inf, jamais avec si peu de mains) pour ce qui manque a cette marque.
    LE CONSEIL SE CALCULE par la regle du jeu, il ne se devine pas : pour fonder un village, l'ecran disait « encourager les champs », et c'etaient
    les reserves qui y menaient (le troisieme joueur neuf, 2026-12-29 : 78 a 94 % en quatorze mois). ("", "", inf) : personne ne fait ces gestes."""
    e = elan_de(s)
    return chemin(state, tribe, s, {l: (il_faut(s, tid, l, e), il_faut(s, tid, l, Elan(e.jours, frozenset()))) for l in groupe if l in s.maitrise}, MARQUES[tid][2])


def chemin(state, tribe, s: iv.Savoir, buts: dict, attendu: str = "") -> tuple:
    """buts : {geste: (la maitrise qui suffit si son metier est deja encourage, celle qu'il faut sinon)}. Voir qui_y_mene."""
    c, lot = contexte(state, tribe), []
    avant = iv.mains_de(s, c)
    for u in USAGES:
        siens = [l for l in buts if l in iv.gestes_du_metier(s, u)]
        d = direction_de(state, tribe, u) if siens else {}
        if d.get(u, 0.0) <= 0.0:
            continue
        reste = max(0.1, TENU_ANS - tenu_de(tribe, u))
        apres, tard = (iv.mains_de(s, c._replace(direction=x)) for x in (d, direction_de(state, tribe, u, reste)))
        deja = s.vise and s.vise[0] == u
        for l in siens:
            faut, x, k = buts[l][0 if deja else 1], s.maitrise[l], 0
            while x < faut and k < LOIN_DEVANT * AN:
                k += 1
                part = (1.0 - HABITUDE) ** k  # les habitudes suivent
                tenu = min(1.0, k / AN / reste)  # de l'encouragement d'aujourd'hui a celui que l'on tient depuis sept ans
                la = (1.0 - tenu) * apres.get(l, 0.0) + tenu * tard.get(l, 0.0)
                but = iv.tiendra(s, l, {l: part * avant.get(l, 0.0) + (1.0 - part) * la})
                x += max(0.0, iv.MONTE / (1.0 + iv.DUR[l]) * (but - x))
            # Aucun chemin : celui ou ils la tiendraient le mieux (« La palissade : encourager les champs », quand c'etaient les maisons).
            lot.append((k / AN, 0.0, USAGES_RANG[u], u, l) if x >= faut else (math.inf, -iv.tiendra(s, l, tard) / faut, USAGES_RANG[u], u, l))
    if not lot:
        return "", "", math.inf
    # Le plus court chemin ; mais le metier ou l'on s'attend a voir ce geste, s'il y mene presque aussi vite (« la tente : encourager les croyances »).
    tot = min(lot)[0]
    # Et d'abord CELUI QUE L'ON ENCOURAGE DEJA : « la tour de guet : les réserves, puis les croyances, puis l'accord », en un an (le onzieme joueur neuf).
    # Aucun chemin : celui qui demande a peu pres le moins de gens. « La charpente : il y faut un peuple bien plus nombreux » : la couture en demandait 3 240, la
    # peche 219, et ils etaient 204 (le douzieme joueur neuf, 2026-12-30).
    presque = [v for v in lot if (v[0] <= 1.5 * tot + 0.5 if tot < math.inf else v[1] <= 0.95 * min(lot)[1])]
    ans, _x, _r, u, l = min([v for v in presque if v[3] == tribe.encourage and tot < math.inf] or [v for v in presque if v[3] in (attendu, CHEZ_QUI.get(v[4]))] or lot)
    return u, l, ans


def gens_qu_il_faut(state, tribe, u: str, l: str, faut: float) -> int:
    """COMBIEN DE GENS IL FAUDRAIT pour faire ce geste a ce point, ce metier encourage pour de bon : les mains suivent le nombre. « Et plus de gens », a qui
    lisait a cote « un peuple de 180 : atteint » (le onzieme joueur neuf, 2026-12-30) : combien ?"""
    s, c = tribe.savoir, contexte(state, tribe)
    mains = iv.mains_de(s, c._replace(direction=direction_de(state, tribe, u, max(0.1, TENU_ANS - tenu_de(tribe, u))))).get(l, 0.0)
    return math.ceil(c.gens * 3.0 * iv.monde(s, l) * (2.0**faut - 1.0) / mains) if mains > 0.0 else 0


USAGES_RANG = {u: i for i, u in enumerate(USAGES)}


def _chez_qui() -> dict:
    """{geste: le metier ou l'on s'attend a le voir} : celui du savoir d'avant qui ne demande presque que lui (les semailles : les champs)."""
    out: dict = {}
    for tid, m in MARQUES.items():
        for g in _GROUPES[tid]:
            for l in g:
                cout = (len(_GROUPES[tid]), len(g))
                if l not in out or cout < out[l][0]:
                    out[l] = (cout, m[2])
    return {l: u for l, (_c, u) in out.items()}


CHEZ_QUI = _chez_qui()


# LES DEUX VOIES DU BRONZE SE VIVENT, elles ne se choisissent pas : des annees derriere les betes, ou des annees dans la meme ville. Le joueur neuf
# (2026-12-29) vivait en paysan et recevait « la voie des steppes », pour tout l'age ; et des nomades sans village prenaient celle des cites.
STEPPE_MARCHE, STEPPE_BETES, VILLE = 0.4, 0.06, 150


def vit(state, tribe, s: iv.Savoir, voie: str) -> int:
    """Ce peuple vit-il ainsi ? 1 : oui, depuis des annees ; -1 : il vit le contraire ; 0 : entre les deux."""
    mobile = s.coutume.get("mobile", 0.0)
    villages = [b.population for x in state.sites.values() if x.kind == "village" and x.tribe_id == tribe.id and (b := band_of(state, x)) is not None]
    if voie == "steppe":
        return 1 if mobile >= STEPPE_MARCHE and s.direction.get("elever", 0.0) >= STEPPE_BETES else -1 if villages and mobile < 0.0 else 0
    return 1 if mobile <= 0.1 and max(villages, default=0) >= VILLE else -1 if not villages and mobile > 0.3 else 0


def quitter_sa_voie(state, tribe, s: iv.Savoir) -> str:
    """Chaque annee : qui vit le contraire de sa voie depuis des annees la quitte ("" : personne). Ses gestes, eux, restent."""
    mine = tech.voie_of(tribe)
    if not mine or vit(state, tribe, s, mine) >= 0:
        return ""
    tid = tech.VOIES[mine].tournant
    tribe.knowledge.discard(tid)
    s.semes = [k for k in s.semes if k != tid]
    tech.invalidate()
    return mine


def _penche(state, tribe, s: iv.Savoir, tid: str, vie: dict) -> bool:
    """Deux facons de croire ou d'enterrer ses morts : celle qui va a la vie que l'on mene. Et les voies : celle que l'on vit."""
    if tid in ("steppe", "cite"):
        return vit(state, tribe, s, tid) > 0 and tech.voie_of(tribe) in ("", tid)
    bouge = vie.get("mobile", 0.0) + 0.5 * vie.get("guerre", 0.0)
    return {"chamanes": bouge > 0, "deesse": bouge <= 0, "kourganes": bouge > 0, "dolmens": bouge <= 0}.get(tid, True)


def marquer(state, tribe, s: iv.Savoir, vie: dict) -> list:
    """Les marques gagnees aujourd'hui (rend leurs ids)."""
    out = []
    e = elan_de(s)
    for tid, t in tech.TECHS.items():
        if tid in tribe.knowledge or tid not in MARQUES:
            continue
        if len(_GROUPES[tid]) > 1 and tid not in s.tenus:
            s.tenus.extend(k for i in range(len(_GROUPES[tid])) if (k := f"{tid}:{i}") not in s.tenus and etape(s, tid, i, e) >= 1.0)
        if not sait_faire(s, tid, e):
            continue
        if tid not in s.tenus:
            s.tenus[:] = [k for k in s.tenus if not k.startswith(tid + ":")] + [tid]
        if tech.closed(tribe, t) or not _penche(state, tribe, s, tid, vie):
            continue
        if t.group and any(o.group == t.group and o.id in tribe.knowledge for o in tech.TECHS.values()):
            continue
        if not learning.conditions_met(state, tribe, t):
            continue
        s.semes.append(tid)  # elle vient de ses mains : rien a recevoir
        s.ouverts = (*s.ouverts, (tid, date_de(state)))[-12:]
        tech.grant(tribe, tid)
        tech.invalidate()
        if t.turning:
            turning.on_adopted(state, tribe, tid)
        out.append(tid)
    return out


def semer(s: iv.Savoir, c: iv.Contexte, tid: str, date: int, maitrise: float = 1.6) -> None:
    """Un savoir venu d'ailleurs (une vieille partie, un peuple absorbe, un cadeau) entre dans les mains de ceux dont c'est le metier."""
    s.semes.append(tid)
    if tid not in MARQUES or sait_faire(s, tid):
        return
    _g, barre, usage, suite = MARQUES[tid]
    ch = tuple(suite.split())
    p = SOURCES[ch[0]].pays if ch else ""
    if not ch or p and p not in c.pays or any(iv.sans(l, c) for l in ch[1:]):
        return
    for l in ch[1:]:
        s.maitrise[l] = max(s.maitrise.get(l, 0.0), barre + 0.2, maitrise)
        s.appris.setdefault(l, usage)
        q = GESTES[l].exige
        if q and q not in s.facons.get(l, {}):
            b = max((b for b in iv.bouts_de(s, c).get(q, {}) if l not in b), key=lambda b: (iv.niveau(s, c, b), b), default=None)
            if b is None:
                return
            iv._pose(s, [(l, q, b)], usage, date)
    lot = [t for t in s.techniques if t.usage == usage and not t.morte]
    if iv.rend(ch) in USAGES[usage].prend and not any(t.chaine == ch for t in lot):
        s.techniques.append(iv.Technique(iv._n(s), usage, ch, lot[0].n if lot else 0, date, "recu", ch[-1], "", 0.5 if lot else 1.0, 0.5))
        for t in lot:
            t.part *= 0.5


# ----------------------------------------------------------------------------------------------------------------------
# CE QUE CELA CHANGE DANS LE JEU
# ----------------------------------------------------------------------------------------------------------------------

# Ce que rend un metier au premier jour, puis a l'an 60 (tools/essai_universel.py etalon : la mediane) : 0 et 1 du progres. Les aides se
# multiplient, donc le progres se lit sur l'echelle des rapports (log).
ETALON = {"chasser": (1.42, 8.8), "pecher": (1.19, 6.7), "cultiver": (1.52, 13.7), "elever": (1.24, 10.2), "garder": (1.34, 12.4), "vetir": (1.12, 6.1), "batir": (1.50, 13.4), "porter": (1.23, 12.0),
          "frapper": (1.47, 11.2), "proteger": (0.88, 15.4), "echanger": (1.26, 17.7), "retenir": (1.23, 10.9), "accorder": (1.26, 14.7), "croire": (1.24, 17.9)}
LOIN = 1.6  # au-dela de 1, le progres continue de moins en moins vite, jusque-la


# LA DIRECTION PAIE. Savoir faire et le faire tous les jours sont deux choses : un peuple qui donne quatre fois plus d'efforts aux armes que les autres n'y
# gagnait rien (mesure le 2026-12-29 sur deux mondes : +47 % contre +50 %), et le joueur neuf l'a senti : ses paysans recoltaient a peine mieux que ses
# nomades. ORDINAIRE : la part moyenne de chaque metier, dans trois mondes, de l'an 6 a l'an 21 ; pour les champs, celle des
# peuples qui en ont (80 peuples a l'an 21) : un nomade qui seme trois graines ne fait pas d'un laboureur moyen un laboureur acharne.
ORDINAIRE = {"chasser": 0.283, "pecher": 0.112, "cultiver": 0.250, "elever": 0.055, "garder": 0.056, "vetir": 0.045, "batir": 0.046, "porter": 0.062, "frapper": 0.031, "proteger": 0.023,
             "echanger": 0.018, "retenir": 0.040, "accorder": 0.051, "croire": 0.092}
SOIN, SOIN_MIN, SOIN_MAX = 0.45, 0.65, 1.5
# LES CHAMPS PAIENT TARD : a l'an 21, les villages recoltaient 1,6 a 2,7 fois la base, contre 1,0 a 1,4 dans l'ancien jeu, et 160 personnes avaient 47
# semaines de grain. La moitie du chemin des gestes n'est qu'un quart de la recolte.
LENT = {"cultiver": 1.8}


def soin(direction: dict, usage: str) -> float:
    """Ce que valent les efforts d'un peuple dans un metier : 1 pour un peuple ordinaire, plus pour qui s'y donne, moins pour qui le delaisse."""
    if usage not in direction:
        return 1.0
    return max(SOIN_MIN, min(SOIN_MAX, (direction[usage] / ORDINAIRE[usage]) ** SOIN))


def poids(s: iv.Savoir, usage: str) -> float:
    """Ce que vaut aujourd'hui, dans le jeu, un pas de plus dans ce metier : les efforts du peuple, et la pente du metier (LENT)."""
    k, d = soin(s.direction, usage), s.acquis.get(usage, 0.0)
    if usage in LENT and usage in s.rend:
        a, b = ETALON[usage]
        k *= LENT[usage] * max(0.02, math.log(max(a, s.rend[usage]) / a) / math.log(b / a) * k) ** (LENT[usage] - 1.0)
    return k * (1.0 - abs(d))  # « Champ au fumier : +4 % récoltes », et la colonne disait 0 (le troisieme joueur neuf, une partie d'avant l'arbre)


def progres(s: iv.Savoir, usage: str) -> float:
    """Ou en est un metier : 0 au premier jour, 1 ou menait tout l'ancien arbre, jusqu'a LOIN apres."""
    return progres_de(s, s.rend, usage, s.direction)


def progres_de(s: iv.Savoir, rend: dict, usage: str, direction: dict) -> float:
    """rend, direction : ce que rendait chaque metier et les efforts qu'on y mettait (aujourd'hui, ou au debut de l'annee : s.hier["rend"], s.avant)."""
    if usage not in rend:
        return 0.0
    a, b = ETALON[usage]
    x = (max(0.0, math.log(max(a, rend[usage]) / a) / math.log(b / a)) * soin(direction, usage)) ** LENT.get(usage, 1.0)
    d = s.acquis.get(usage, 0.0)
    x = x * (1.0 + d) if d < 0.0 else x + d * (1.0 - min(1.0, x))
    return x if x <= 1.0 else 1.0 + (LOIN - 1.0) * (1.0 - math.exp(-(x - 1.0) / 0.8))


RETARD = 0.88  # ce qu'une vieille partie avait en moins : il en reste la moitie apres cinq ans


def acquis_pour(x: float, voulu: float) -> float:
    """Savoir.acquis pour que le progres x vaille « voulu » aujourd'hui. Ce qu'il avait en plus s'efface en avancant (0 a 1) ; ce qu'il avait en moins
    reste une part (-1 a 0) : en retrait fixe, il s'effacait en trois ans, et les recoltes passaient de +77 % a +190 %."""
    return 0.0 if x >= 1.0 and voulu >= x or x <= 0.0 and voulu <= 0.0 else (min(1.0, voulu) - x) / (1.0 - x) if voulu > x else voulu / x - 1.0


def _deja(tribe, usage: str) -> float:
    """Le progres que valaient les savoirs d'une partie d'avant l'arbre, sur le premier nombre de ce metier."""
    n = NOMBRES[usage][0]
    plein = PLEINS[n]
    v = {} if n in ("food", "move") else 1.0 if n in tech._MULT else 0
    for tid in tribe.knowledge:
        x = tech.TECHS[tid].effects.get(n) if tid in tech.TECHS else None
        if x is None:
            continue
        if n in ("food", "move"):
            for sol, m in x.items():
                v[sol] = v.get(sol, 1.0) * m if n == "food" else m
        else:
            v = v * x if n in tech._MULT else v + x
    if n == "food":
        return min(1.0, sum(math.log(v.get(sol, 1.0)) / math.log(m) for sol, m in plein.items()) / len(plein))
    if n == "move":
        return len(v) / len(plein)
    return min(1.0, math.log(v) / math.log(plein) if n in tech._MULT else v / plein)


# Le metier dont depend chaque nombre du jeu. Ce que l'ancien arbre donnait en tout (PLEINS) est donne au progres 1.
NOMBRES = {
    "chasser": ("food", "home_food"), "pecher": ("water_food",), "cultiver": ("field_yield", "soil_loss", "camp_food"), "elever": ("village_food", "camp_food"),
    "garder": ("stock_weeks", "cache_cap", "cache_decay", "grain_rot", "granary"), "vetir": ("winter_famine", "winter_hills", "camp_shelter"),
    "batir": ("village_growth", "disease", "camp_growth"), "porter": ("move",), "frapper": ("combat",), "proteger": ("home_defense", "village_defense", "vision"),
    "echanger": ("trade_price", "gifts", "diplo", "diffusion"), "retenir": ("learn", "chief_reach"), "accorder": ("loyalty", "stability", "tax", "protect_ratio"),
    "croire": ("winter_prestige", "prestige_gain", "growth"),
}
MENE = frozenset(n for ns in NOMBRES.values() for n in ns)
_AU_PLUS = {"village_growth": 1.10, "stability": 45, "loyalty": 28, "field_yield": 2.9, "combat": 2.4, "home_defense": 1.5, "village_defense": 1.5, "vision": 7, "camp_food": 1.35}  # camp_food : la direction paie aussi sans village (des bergers et des semeurs nomades n'y gagnaient rien)


def _pleins() -> dict:
    """Ce que l'ancien arbre donnait en tout, nombre par nombre (les voies : la plus genereuse)."""
    out: dict = {}
    for t in sorted(tech.TECHS.values(), key=lambda t: t.id):
        for n, v in t.effects.items():
            if n not in MENE:
                continue
            if n in ("food", "move"):
                d = out.setdefault(n, {})
                for sol, x in v.items():
                    d[sol] = d.get(sol, 1.0) * x if n == "food" else min(d.get(sol, 999), x)
            elif n in tech._MULT:
                out[n] = out.get(n, 1.0) * v
            else:
                out[n] = out.get(n, 0) + v
    for n, x in _AU_PLUS.items():
        out[n] = min(x, out.get(n, x))
    return out


PLEINS = _pleins()


def menes() -> frozenset:
    """Les nombres du jeu que menent les metiers, et non plus les savoirs."""
    return MENE


def cran(tribe) -> tuple | None:
    """Ce que tech.bonuses lit : le progres de chaque metier, au centieme (None : ce peuple n'a pas d'arbre)."""
    s = getattr(tribe, "savoir", None)
    return None if s is None or not s.rend else tuple(round(50 * progres(s, u)) / 50 for u in USAGES)


def sources(tribe, nombre: str) -> list:
    """tech.sources_of : le metier qui mene ce nombre, et ce qu'il y met."""
    crans = cran(tribe)
    if crans is None or nombre not in MENE or nombre in ("food", "move"):
        return []
    plein = PLEINS[nombre]
    return [(USAGES[u].nom, plein ** x if nombre in tech._MULT else round(plein * x) if isinstance(plein, int) else plein * x)
            for u, x in zip(USAGES, crans) if nombre in NOMBRES[u] and x > 0]


def applique(crans: tuple, acc: dict, food: dict, move: dict) -> None:
    """Les nombres menes par les metiers (tech.bonuses_of)."""
    for u, x in zip(USAGES, crans):
        for n in NOMBRES[u]:
            plein = PLEINS.get(n)
            if plein is None or x <= 0:
                continue
            if n == "food":
                for sol, m in plein.items():
                    food[sol] = food.get(sol, 1.0) * m ** x
            elif n == "move":
                for sol, m in plein.items():
                    move[sol] = min(move[sol], round(move[sol] + (m - move[sol]) * min(1.0, x)))
            elif n in tech._MULT:
                acc[n] *= plein ** x
            elif isinstance(plein, int):
                acc[n] += round(plein * x)
            else:
                acc[n] += plein * x


# ----------------------------------------------------------------------------------------------------------------------
# DEUX SEMAINES D'UN PEUPLE
# ----------------------------------------------------------------------------------------------------------------------


def date_de(state) -> int:
    return state.tick_count // PAS


def an_de(state, date: int) -> int:
    """L'annee du jeu d'une date de l'arbre."""
    return state.clock.year - max(0, (state.tick_count - (state.clock.week - 1) - date * PAS + 51) // 52) if date < date_de(state) else state.clock.year


def naitre(state, tribe) -> None:
    """Le premier arbre d'un peuple : celui de ses parents, ou ce que ses savoirs disent."""
    parent = state.tribes.get(tribe.origin)
    if parent is not None and parent.savoir is not None and tribe.origin != tribe.id:
        tribe.savoir = parent.savoir
        return
    s = iv.Savoir()
    d = direction_de(state, tribe)
    c = contexte(state, tribe, d)
    date = date_de(state)
    iv.origine(s, c, 0)
    for tid in sorted((k for k in tribe.knowledge if k in tech.TECHS), key=lambda k: (tech.TECHS[k].tier, k)):
        semer(s, c, tid, date)
    s.direction, s.avant = d, dict(d)
    nommer(s, c, lambda d: an_de(state, d))
    iv.pratiquer(s, c)
    s.rend = {u: iv.force(s, c, u) for u in USAGES}
    for u in USAGES:
        x, deja = progres(s, u), _deja(tribe, u)
        if deja > x:
            s.acquis[u] = acquis_pour(x, deja)
    tribe.savoir = s


def avancer(state, tribe) -> list:
    """Deux semaines d'un peuple. Rend les faits (inventer.quinzaine)."""
    s = iv.copie(tribe.savoir)
    date = date_de(state)
    vise = direction_de(state, tribe)
    s.direction = {u: (1.0 - HABITUDE) * s.direction.get(u, vise[u]) + HABITUDE * vise[u] for u in USAGES} if s.direction else vise
    _tenir_la_barre(s, tribe.encourage)
    _vouloir(s, tribe.encourage)
    an_neuf = date % AN == 0 or not s.avant
    if an_neuf:
        s.acquis = {u: v * RETARD if v < 0.0 else v for u, v in s.acquis.items() if v > 0.0 or v < -0.03}
    c = contexte(state, tribe, s.direction, voisins=True)
    for tid in sorted(tribe.knowledge - set(s.semes)):
        semer(s, c, tid, date)
    # Ce qu'un evenement ou un peuple absorbe a appris a moitie : un exemple sous les yeux.
    for tid, points in sorted(tribe.progress.items()):
        if tid in MARQUES and tid not in tribe.knowledge and tid not in s.semes and points >= 0.45 * tech.TECHS[tid].cost:
            semer(s, c, tid, date, 1.0)
    rng = random.Random(f"{state.research.get('seed', 1)}:{tribe.id}:{date}")
    # Ce que l'on retient aide a trouver, mais de moins en moins : sinon les inventions s'emballent avec le nombre (deux fois trop de savoirs a l'an 20).
    elan = ALLURE * math.sqrt(tech.bonuses(tribe).learn) * chiefs.learn_mult(state, tribe.id)
    faits = iv.quinzaine(s, c, rng, date, elan)
    s.rend = {u: iv.force(s, c, u) for u in USAGES}
    # CE A QUOI ON COMPARE A ENTRE SIX MOIS ET UN AN. Au jour de l'an, tout repartait de zero : « les onze points perdus à l'automne ont disparu de l'écran »
    # (le dixieme joueur neuf). Deux photos : la derniere attend six mois avant de servir.
    if date % (AN // 2) == 0 or not s.hier:
        photo = {"date": date, "avant": {u: round(x, 4) for u, x in s.direction.items()}, "rend": {u: round(x, 4) for u, x in s.rend.items()}, "pays": sorted(c.pays), "vie": {k: round(x, 2) for k, x in c.vie.items()},
                 "coutume": {k: round(x, 3) for k, x in s.coutume.items()}, "maitrise": {l: round(x, 2) for l, x in s.maitrise.items()}, "reines": {u: x.n for u in USAGES if (x := iv.reine(s, u))}}
        s.hier = {**(s.hier.get("demi") or s.hier or photo), "demi": photo}
        s.avant = dict(s.hier.get("avant") or s.avant or s.direction)
    for genre, x in faits:
        if genre in ("nee", "facon", "refait", "specialite"):
            x.effet = iv.change(s, c, x)
    if date % AN == 0:
        iv.elague(s)
    finies = [m for m, t in sorted(tribe.terre.items()) if m != "combat" and MEMOIRE + 1 <= state.tick_count - t <= MEMOIRE + PAS]
    changes = renommer(s, c, finies, lambda d: an_de(state, d)) if finies else []
    nommer(s, c, lambda d: an_de(state, d))
    avant = tech.age_of(tribe)
    quittee = quitter_sa_voie(state, tribe, s) if an_neuf else ""
    sus = _attendus(state, tribe, s, date) if is_human(state, tribe.id) else []
    marques = marquer(state, tribe, s, c.vie)
    tribe.savoir = s
    tech.invalidate()
    if is_human(state, tribe.id):
        _dire(state, tribe, s, faits, marques, sus)
        for p in pertes(state, tribe, (SECHE, SECHE + PAS - 1)) + pertes(state, tribe, (MEMOIRE + 1, MEMOIRE + PAS)):
            y_perdent = ", ".join(USAGES[u].nom[:1].lower() + USAGES[u].nom[1:] for u in p.touche[:2])
            if p.age > MEMOIRE:
                note(state, LogKind.DECOUVERTE, f"Vos gens n'ont plus {noms.DE_LA_TERRE[p.mat][0]} : un an sans en voir. Y perdent : {y_perdent}.", to=tribe.id)
            else:
                note(state, LogKind.DECOUVERTE, f"Vos gens n'ont pas vu {noms.DE_LA_TERRE[p.mat][0]} depuis six mois. Dans six mois, y perdront : {y_perdent}. En donne : {noms.DE_LA_TERRE[p.mat][1]}.", to=tribe.id)
        if changes:
            liste = " ; ".join(f"{_petit_nom(a) if i else a} devient {_petit_nom(b)}" for i, (a, b) in enumerate(changes[:2])) + (f" ; et {len(changes) - 2} autre{'s' if len(changes) > 3 else ''}" if len(changes) > 2 else "")
            note(state, LogKind.DECOUVERTE, f"Vos gens n'ont plus {' ni '.join(noms.DE_LA_TERRE[m][0] for m in finies if m in noms.DE_LA_TERRE)}, ils font avec autre chose : {liste}.", to=tribe.id)
        if quittee:
            note(state, LogKind.DECOUVERTE, f"Vos gens ne vivent plus comme avant : ils quittent {tech.VOIES[quittee].name.lower()}. Leurs gestes, eux, restent.", to=tribe.id)
        if tech.age_of(tribe) > avant:
            note(state, LogKind.DECOUVERTE, f"Votre peuple entre dans un autre âge : {tech.ERAS[tech.age_of(tribe)][0].lower()}. {AGES[tech.age_of(tribe)]}", to=tribe.id)
    return faits


def _a_portee(state, tribe) -> tuple:
    """(contexte, grandeurs, bouts, [gestes que ce peuple pourrait faire demain et ne fait pas])."""
    s, c = tribe.savoir, contexte(state, tribe)
    gr, bouts = iv.grandeurs(s), iv.bouts_de(s, c)
    vus = {l for x in s.techniques + s.passees + [f for h in s.facons.values() for f in h.values()] for l in iv.plat(x.chaine)}
    lot = [l for l, g in GESTES.items() if l not in vus and l not in s.juges and s.maitrise.get(l, 0.0) <= 0.05 and any(q in bouts for q in g.prend) and iv.sied(l, c) >= 0.7 and iv.peut(s, c, gr, l)]
    return c, gr, bouts, lot


# CE QUI A CHANGE DANS LEUR VIE, en deux mots (Facon.laisse) : les efforts que l'on voit a gauche de l'ecran. « Ils marchent moins » : quatre fois en dix-huit
# mois, chez un peuple dont un clan de cent personnes traversait le pays (le dixieme joueur neuf).
_PLUS_DE = {
    "chasser": "de chasse", "pecher": "de pêche", "cultiver": "de champs", "elever": "de troupeaux", "garder": "de réserves", "vetir": "de vêtements", "batir": "de maisons", "porter": "de voyages",
    "frapper": "d'armes", "proteger": "de défenses", "echanger": "d'échanges", "retenir": "de savoir", "accorder": "d'assemblées", "croire": "de rites",
    "mobile": "de chasse et de troupeaux", "guerre": "de combats", "echange": "d'échanges", "sacre": "de rites", "foule": "de monde", "eau": "de pêche",
}
assert set(_PLUS_DE) == set(USAGES) | set(VIES)
CHANGE = {signe + k: f"{mot} {x}" for signe, mot in (("+", "plus"), ("-", "moins")) for k, x in _PLUS_DE.items()}


def idee(state, tribe, gardee=()) -> tuple:
    """UNE IDEE NEUVE CHEZ EUX : (le geste, le metier), a leur portee aujourd'hui, la ou ils s'appliquent le plus ; ("", "") : aucune.
    Elle prenait un savoir de l'ancienne liste : « vos gens avancent vers le chariot », l'an 3, chez cent pecheurs (le septieme joueur neuf, 2026-12-29)."""
    s = tribe.savoir
    c, gr, bouts, lot = _a_portee(state, tribe)
    # Celle de la carte, tant qu'elle attend (« le conseil des anciens » en automne, « les pilotis » en hiver, la meme jeune fille : le neuvieme joueur neuf).
    if len(gardee) == 2 and gardee[0] in lot and any(p.usage == gardee[1] for p in iv.ou_sert(s, c, gardee[0], bouts, gr)):
        return tuple(gardee)
    mieux = (0.0, "", "")
    for l in sorted(lot, key=lambda l: (-GESTES[l].gain * iv.sied(l, c), l))[:12]:
        sert = iv.ou_sert(s, c, l, bouts, gr)
        p = sert and (iv.pour_lui(sert, tribe.encourage) or sert[0])
        if p and (gagne := dict(iv.ce_serait(s, c, l, p, date_de(state), bouts, gr)[2]).get(p.usage, 0)) > 0:
            mieux = max(mieux, ((1.0 if p.usage == tribe.encourage else s.direction.get(p.usage, 0.0)) * min(gagne, 30), l, p.usage))
    return mieux[1:]


def enseigner(state, tribe, gardee=()) -> str:
    """« QU'ELLE ENSEIGNE A TOUS » : l'idee entre dans l'arbre le jour meme, dans quelques mains (un sur trois), et s'y tient (inventer.APPRIS). Le geste."""
    l, usage = idee(state, tribe, gardee)
    if not l:
        return ""
    c, gr, bouts, _lot = _a_portee(state, tribe)
    p = next(p for p in iv.ou_sert(tribe.savoir, c, l, bouts, gr) if p.usage == usage)
    s, x, effet = iv.ce_serait(tribe.savoir, c, l, p, date_de(state), bouts, gr, "recu")
    x.effet = effet
    if p.hote:
        x.part = 0.35
    else:
        for t in s.techniques:
            t.part = 0.35 if t is x else t.part * 0.65 if t.usage == usage and not t.morte else t.part
        x.pic = x.part
    s.maitrise[l] = max(1.0, s.maitrise.get(l, 0.0))
    nommer(s, c, lambda d: an_de(state, d))
    tribe.savoir = s
    tech.invalidate()
    return l


def deja(s: iv.Savoir, x) -> bool:
    """Ce peuple faisait-il deja cette chose-la, pour un autre metier ?"""
    ch = iv.plat(x.chaine)
    return any(y.n != x.n and y.ne <= x.ne and iv.plat(y.chaine)[: len(ch)] == ch for y in s.techniques + s.passees + [f for lot in s.facons.values() for f in lot.values()])


def renommer(s: iv.Savoir, c: iv.Contexte, perdues, an=None) -> list:
    """FAUTE D'OBSIDIENNE, ON TAILLE DU SILEX : ce qui se fait encore change de nom, garde l'ancien (jadis) et le journal le dit : [(avant, maintenant)].
    « Vos gens n'ont plus d'obsidienne », et neuf mois apres 98 % des guerriers portaient le « Javelot à pointe d'obsidienne » (le douzieme joueur neuf,
    2026-12-30). Ce qui est laisse garde le nom de son temps."""
    avec = iv.matieres_de(c.pays | set(perdues), s)
    mots = {n for p, (_v, n) in avec.items() if c.matieres.get(p, (0.0, ""))[1] != n and n not in {x for _v, x in c.matieres.values()}}
    if not mots:
        return []
    out = []
    vifs = [t for t in s.techniques if not t.morte] + [f for lot in s.facons.values() for f in lot.values()]
    for x in vifs:
        if not x.nom or not any(m in x.nom for m in mots):
            continue
        vieux, dit = x.nom, x.dit
        x.nom = x.dit = ""
        if isinstance(x, iv.Technique):
            neuf = noms.distingue([y for y in s.techniques if y.usage == x.usage and y.nom] + [x], s, c.matieres, an)[-1]
        else:
            neuf = noms.facon(x, c.matieres)
        if any(m in neuf for m in mots):
            x.nom, x.dit = vieux, dit
            continue
        x.jadis = x.jadis or vieux
        x.nom, x.dit = neuf, noms.effet(x, c.matieres)
        out.append((vieux, neuf))
    return out


def nommer(s: iv.Savoir, c: iv.Contexte, an=None) -> None:
    """LE NOM DE NAISSANCE de ce qui n'en a pas encore, et sa phrase. Il ne change plus jamais, meme si ses pieces changent (inventer._partage).
    Le joueur neuf (2026-12-29) : « GRAVE : LE PASSE CHANGE. Chasse avec des rennes s'appelle un an plus tard Chasse avec des chevaux ». an : date -> annee du jeu (« Semis au bon jour, 2e methode », et pas de 1re :
    l'annee ne promet rien)."""
    for u in USAGES:
        lot = [t for t in s.techniques if t.usage == u]
        for t in [t for t in lot if not t.nom]:
            # La meme chose, laissee puis reprise, garde son nom (« Chants sacrés de l'an 7 », dessines au premier jour : le troisieme joueur neuf).
            t.nom = next((x.nom for x in lot if x.nom and x.morte and iv.plat(x.chaine) == iv.plat(t.chaine)), "") or noms.distingue([x for x in lot if x.nom] + [t], s, c.matieres, an)[-1]
            t.dit = noms.effet(t, c.matieres)
            t.ici = t.ici or _ici(t, c)
    for f in [f for lot in s.facons.values() for f in lot.values()] + s.passees:
        if not f.nom:
            f.dit = noms.effet(f, c.matieres)
            f.nom = noms.facon(f, c.matieres)
            f.ici = f.ici or _ici(f, c)


# Les matieres que tout le monde n'a pas : celles qui expliquent pourquoi une chose est nee ICI.
RARES = {"laine", "chevaux", "rennes", "bœufs", "argile", "silex", "obsidienne", "sel", "ocre", "cuivre", "étain", "fer", "roche noire", "sable", "cornes"}


def _ici(x, c: iv.Contexte) -> str:
    """Ce qui, chez eux, a fait naitre cette chose : « chevaux +mobile ». Garde le jour de sa naissance : la terre et la vie changent, le passe non."""
    if x.ne <= 0:
        return ""
    gestes = iv.plat(x.chaine)[1:]
    ici = next((m for l in gestes if GESTES[l].mat for m in [c.matieres.get(GESTES[l].mat, (0.0, ""))[1]] if m in RARES), "")
    fort, k = max(((v * c.vie.get(k, 0.0), k) for l in gestes for k, v in PENCHANTS.get(l, {}).items()), default=(0.0, ""))
    # A 0,12, presque toutes les fiches disaient « cela va avec la vie en marche », meme un champ engraisse (le troisieme joueur neuf).
    return f"{ici}|{('+' if c.vie[k] > 0 else '-') + k if fort >= 0.45 and (x.usage, k) != ('cultiver', 'mobile') else ''}"


def _attendus(state, tribe, s: iv.Savoir, date: int) -> list:
    """LES GESTES APPRIS AUJOURD'HUI que « Ce qui approche » montrait : la reussite se dit (le cinquieme joueur neuf, 2026-12-29 : « le cuir, le fromage,
    la lecture du ciel, atteints en suivant le conseil ; personne ne me dit que c'est arrive »). Ils y restent un an (Savoir.ouverts)."""
    neufs = [l for l in s.maitrise if l in GESTES and l not in tribe.savoir.maitrise]
    if not neufs:
        return []
    montres = {h.geste for h in systems.fn("arbre_lu.horizon")(state, tribe.id, 8)}
    # Et ce qui est neuf dans la direction que l'on tient (le huitieme : la premiere roue sur ses chemins, encourages cinq ans, « vue par hasard »).
    out = [l for l in neufs if noms.geste(l) in montres or s.appris.get(l) == tribe.encourage]
    s.ouverts = (*s.ouverts, *((l, date) for l in out))[-12:]
    return out


def _premier(s, x, sus=()) -> bool:
    """Cette invention met-elle dans leurs mains un geste que rien n'avait encore ?"""
    if x.quoi not in GESTES:
        return False
    autres = [y for y in [*s.techniques, *s.passees, *(f for h in s.facons.values() for f in h.values())] if y.n < x.n]
    return not any(x.quoi in iv.plat(y.chaine) for y in autres)


PESE = 3  # %, a sa naissance : un moyen laisse qui apportait moins ne se dit pas au journal


def _laisses_dits(s, date: int) -> str:
    """CHANGER DE VIE FAIT LAISSER, et cela se dit : une ligne par demi-annee, pas une par chose (douze en un an, le jour ou l'on fonde un village).
    Le neuvieme joueur neuf (2026-12-29) : « personne ne m'a prevenu que des champs me couteraient ma cavalerie »."""
    lot = sorted((f for f in s.passees if f.laisse and date - AN // 2 < f.fin <= date and f.nom and f.effet and f.effet[0][1] >= PESE), key=lambda f: (-f.effet[0][1], f.n))
    if not lot:
        return ""
    # Chaque raison avec ce qu'elle a fait laisser : la plus frequente servait pour tout (« marcher moins ferait oublier l'enseignement ? », le dixieme).
    par: dict = {}
    for f in lot:
        par.setdefault(CHANGE.get(f.laisse, ""), []).append(f.nom[:1].lower() + f.nom[1:])
    dits = []
    for pourquoi, noms_ in sorted(par.items(), key=lambda e: (not e[0], -len(e[1]), e[0]))[:2]:
        n = len(noms_) - 3
        liste = ", ".join(noms_[:3] if n > 1 else noms_) + (f" et {n} autres" if n > 1 else "")
        dits.append(f"{pourquoi[:1].upper() + pourquoi[1:]}, et ils ont laissé : {liste}" if pourquoi else f"Ils ont aussi laissé : {liste}" if dits else f"Ils ont laissé : {liste}")
    return f"Vos gens ont changé de vie. {'. '.join(dits)}."


def _petit_nom(x: str) -> str:
    return x[:1].lower() + x[1:]


def _su(l: str, ou) -> str:
    """« L'enclos (sacrifice de chevaux) », « le mur de pierre (pierres sacrées) » : un enclos n'est pas un sacrifice (le douzieme joueur neuf). Le geste, puis ce
    a quoi il sert d'abord ; « la fronde (fronde de chasse) » se lit bien ainsi."""
    if ou is None or not ou.nom:
        return noms.geste(l)
    if _petit_nom(ou.nom) == noms.geste(l).split(" ", 1)[-1]:  # « le barrage à poissons (barrage à poissons) »
        return noms.geste(l)
    mot = noms.geste(l).split(" ", 1)[-1].split("'")[-1].split(" ")[0]
    return f"{noms.geste(l)} ({_petit_nom(ou.nom)})" if mot[:5].lower() in ou.nom.lower() else f"{noms.geste(l)} (pour : {_petit_nom(ou.nom)})"


def _dire(state, tribe, s, faits, marques, sus=()) -> None:
    """Le journal : ce qui l'emporte (« reine ») et ce qui change un metier ; pas chaque essai."""
    c = contexte(state, tribe)
    for l in sus:
        ou = next((x for _g, x in faits if l in iv.plat(getattr(x, "chaine", ()))), None)
        note(state, LogKind.DECOUVERTE, f"Vos gens savent faire : {_su(l, ou)}. {noms.effet(ou, c.matieres) if ou is not None and hasattr(ou, 'chaine') else noms.fait(l)}.", to=tribe.id)
    for genre, x in faits:
        if genre == "reine":
            # « Harpon lancé l'emporte », puis « Harpon de pierre l'emporte », le meme automne (le huitieme joueur neuf) : on y revient, et cela se dit.
            vieux = any(t.usage == x.usage and t.ne > x.ne and date_de(state) - t.ne < 3 * AN and t.pic >= 0.4 for t in s.techniques)
            quoi = f"vos gens reviennent à : {noms.technique(x, s, c.matieres)}" if vieux else f"{noms.technique(x, s, c.matieres)} l'emporte"
            # « Bœufs porteurs l'emporte », et le voyage de -21 a -9 % : ce n'etait pas un progres, le bois manquait (le meme joueur).
            avant = max((t for t in s.techniques if t.usage == x.usage and t.n != x.n and (not t.morte or t.morte == date_de(state))), key=lambda t: t.part, default=None)
            if avant is not None and (mat := perdue(tribe, c, avant.chaine)):
                quoi = f"plus {mat} pour {avant.nom[:1].lower() + avant.nom[1:]}, vos gens se rabattent sur : {noms.technique(x, s, c.matieres)}"
            elif not vieux and x.ne > 0 and x.effet and dict(x.effet).get(x.usage, 0) < 2:
                continue  # « Enclos et foin pour chevaux l'emporte », et sa fiche : « à peine mieux » (le neuvieme joueur neuf) : l'arbre le montre, cela suffit
            elif x.usage == "pecher" and c.ici and "rive" not in c.ici or any(l in GESTES and iv.loin_d_ici(l, c) for l in iv.plat(x.chaine)):
                continue  # « Pirogue l'emporte », « Harpon l'emporte », trente semaines apres la derniere riviere (le douzieme joueur neuf)
            note(state, LogKind.DECOUVERTE, f"{USAGES[x.usage].nom} : {quoi}. {noms.effet(x, c.matieres)}.", to=tribe.id)
        elif genre == "facon" and not deja(s, x):  # la meme chose, dans un metier de plus : l'arbre le montre, le journal l'a deja dit
            if not _premier(s, x, sus):
                note(state, LogKind.DECOUVERTE, f"Invention : {noms.facon(x, c.matieres)}. {noms.effet(x, c.matieres)}.", to=tribe.id)
            elif x.quoi not in sus:  # « Lames polies à la meule » : personne ne sait que la roue est arrivee
                nom = noms.facon(x, c.matieres)
                note(state, LogKind.DECOUVERTE, f"Invention : {noms.geste(x.quoi)} ({nom[:1].lower() + nom[1:]}). {noms.effet(x, c.matieres)}.", to=tribe.id)
        elif genre == "nee" and x.quoi not in sus and _premier(s, x, sus):
            nom = noms.technique(x, s, c.matieres)
            note(state, LogKind.DECOUVERTE, f"Invention : {noms.geste(x.quoi)} ({nom[:1].lower() + nom[1:]}). {noms.effet(x, c.matieres)}.", to=tribe.id)
        elif genre == "refait" and x.effet:
            # Par le nom que l'arbre lui donne (le joueur neuf : « ce ne sont pas les noms de l'arbre, un troisieme vocabulaire »).
            ou = next((y.nom for y in [*s.techniques, *(f for h in s.facons.values() for f in h.values())] if y.n == x.sur and y.nom), "")
            mieux = noms.generation(x, s.refaits.get(x.geste, ()), next((y.chaine for y in s.techniques if y.n == x.sur), ()))  # le rang est celui du geste : « Javelot, 5e », puis « Javelot, 3e » (le sixieme joueur neuf)
            note(state, LogKind.DECOUVERTE, f"{ou} : {mieux[:1].lower() + mieux[1:]}." if ou else f"{mieux}. {noms.effet(x, c.matieres)}.", to=tribe.id)
        elif genre == "specialite":
            note(state, LogKind.DECOUVERTE, f"Des maîtres apparaissent : {noms.specialite(x).replace('Les m', 'les m')}. {noms.effet(x, c.matieres)}.", to=tribe.id)
    if date_de(state) % (AN // 2) == 0 and (dit := _laisses_dits(s, date_de(state))):
        note(state, LogKind.DECOUVERTE, f"Vos gens ont changé de vie{dit.removeprefix('Vos gens ont changé de vie')}", to=tribe.id)
    if repris := list(dict.fromkeys(x.nom for genre, x in faits if genre == "reprise" and x.nom)):
        note(state, LogKind.DECOUVERTE, f"Vos gens reprennent : {', '.join(n[:1].lower() + n[1:] for n in repris[:3])}{f' et {len(repris) - 3} autres' if len(repris) > 4 else ''}. Leur terre donne de nouveau ce qu'il y faut.", to=tribe.id)
    if repris := [x.nom for genre, x in faits if genre == "retrouvee" and x.nom]:
        note(state, LogKind.DECOUVERTE, f"Vos gens reprennent : {', '.join(n[:1].lower() + n[1:] for n in repris)}. Cela va de nouveau avec leur vie.", to=tribe.id)
    for tid in marques:
        t = tech.TECHS[tid]
        ouvre = ouvre_mots(t, tribe)
        if ouvre and not t.turning:
            # Ce qui s'ouvre d'abord (le joueur neuf, 2026-12-29 : « il ne dit pas que le commerce est ouvert »).
            mot = OUVRIRA.get(tid, "")
            neuf = f"C'est ouvert : {mot[:1].lower() + mot[1:]}. " if mot else ""
            note(state, LogKind.DECOUVERTE, f"{OUVRE}{noms.geste(tient(s, tid))}. {neuf}{ouvre}.", to=tribe.id)


def fait(tribe, usage: str) -> str:
    """Comment ce peuple fait ce metier, aujourd'hui : « Freres de garde » ("" : il n'a pas d'arbre)."""
    s = getattr(tribe, "savoir", None)
    x = iv.reine(s, usage) if s is not None else None
    return x.nom if x is not None else ""


CONTRE_MURS = 0.6  # ce qu'une arme de siege, prise par tous, retire a ce qu'ajoutent les murs


def contre_murs(tribe) -> float:
    """CE QUI RESTE DES MURS D'EN FACE devant les armes de ce peuple (1 : tout). Une catapulte est plus faible en plaine et s'arme contre une
    palissade (gestes.CONTRE) : sans cela, sa fiche ne montrait que « −18 % force au combat » (le deuxieme joueur neuf, 2026-12-29)."""
    s = getattr(tribe, "savoir", None)
    if s is None:
        return 1.0
    return 1.0 - CONTRE_MURS * min(1.0, sum(t.part for t in s.techniques if t.usage == "frapper" and not t.morte and iv.rend(t.chaine) == "siege"))


AGES = ("", "Il se fixe, sème, ou vit de ses troupeaux.", "Il fait couler le métal.")


def age(tribe) -> int:
    """L'AGE d'un peuple dont l'arbre pousse (tech.ERAS) : le bronze quand il fond le metal, le neolithique quand il se fixe, garde un troupeau ou
    fond son premier village. (Le joueur neuf : « Age du bronze » chez 128 nomades sans village.)"""
    k = tribe.knowledge
    if k & {"fonte", "bronze"}:
        return 2
    return 1 if k & {"sedentarite", "steppe", "champs", "messagers", "cite", "horde"} else 0


# CE QUE LE JEU OUVRE, en quelques mots, pour ce que l'arbre ne montre pas autrement.
OUVRIRA = {
    "fumage": "Les caches de vivres", "peche": "Les pêcheurs du village", "peaux": "Les pelletiers du village", "huttes": "Les campements", "rites": "L'autel des ancêtres", "troupeau": "La vie de la steppe",
    "salaison": "Les sauniers du village", "pirogue": "Longer les rives", "mariages": "Les alliances par mariage", "guetteurs": "La tour de guet", "poterie": "Les potiers du village", "campement": "Un camp de plus",
    "chefferie": "La maison du conseil", "confederation": "L'union avec un peuple ami", "palissade": "La palissade du village", "chevres": "L'enclos du village", "maisons": "Les maisons de terre",
    "echanges": "Les accords commerciaux", "messagers": "La diplomatie", "haches": "Défricher la forêt", "tissage": "Les tisserands du village", "freres": "Des villages frères", "megalithes": "La pierre levée",
    "routes": "Un commerce plus lointain", "comptage": "Les nombres", "nombres": "Les calculateurs du village", "valeurs": "L'argent et le trésor", "argent_pese": "Les mineurs d'argent", "peages": "Les péages",
    "torches": "Brûler les palissades", "siege": "Le siège des villages", "festins": "La fête avec les voisins", "grand_chef": "Deux tributaires de plus", "otages": "Des tributaires plus calmes",
    "biens_prestige": "Des dons qui obligent", "sedentarite": "Fonder un village", "semis": "Les premières semailles", "palais": "Un tributaire de plus", "cuivre": "Les batteurs de cuivre",
}

OUVRE = "Vos gens le font assez bien, maintenant : "  # « maitrisent enfin la tente », a qui dormait dessous depuis quatorze ans (le cinquieme joueur neuf)


def tient(s, tid: str) -> str:
    """Le geste par lequel ce peuple tient un ancien savoir : le mieux su de ceux qui le donnent."""
    return max((l for g in groupes(s, tid) for l in g), key=lambda l: s.maitrise.get(l, 0.0))


def ouvre_mots(t, tribe=None) -> str:
    """Ce qu'une marque OUVRE dans le jeu (les nombres, eux, viennent des metiers : MENE) ; "" : rien, et le journal se tait. (2026-12-29, le
    joueur neuf : « DEUX LISTES : une deuxieme liste de savoirs, cachee, avec d'autres noms ».)"""
    lignes = tech.effect_lines(replace(t, effects={n: v for n, v in t.effects.items() if n not in MENE}), tech.bonuses_without(tribe, t.id) if tribe is not None else None)
    lignes = [re.sub(r" \((?:au départ|aujourd'hui) [^)]*\)$", "", x) for x in lignes]
    batir = [b.name[:1].lower() + b.name[1:] for b in batiments.BUILDINGS.values() if b.needs == t.id]
    dits = " ".join(lignes).lower()
    batir = [b for b in batir if b not in dits]
    return " ; ".join(lignes + ([f"À bâtir au village : {', '.join(batir)}"] if batir else []))


def semaine_steps(state):
    """learning.update_learning_steps, quand l'arbre est allume : la moitie des peuples cette semaine, l'autre la suivante."""
    vivants = {b.tribe_id for b in state.bands.values() if b.population > 0}
    for tribe in list(state.tribes.values()):
        if tribe.id not in vivants:
            continue
        if tribe.savoir is None:
            naitre(state, tribe)
            yield
        elif (state.tick_count + tribe.id) % PAS == 0:
            avancer(state, tribe)
            yield
            if state.tribes.get(tribe.id) is not tribe:
                continue
    yield from systems.fn("arbre_passe.semaine_steps")(state)


def allumer(state, say=None) -> None:
    """Une partie neuve, ou une vieille partie que l'on ouvre : l'arbre commence avec ce que chacun sait deja, et son passe se rejoue (arbre_passe)."""
    state.research["vivant"] = True
    for tribe in state.tribes.values():
        tribe.learning = None
        siennes = [b for b in state.bands.values() if b.tribe_id == tribe.id and b.population > 0]
        # QUI VIT AU VILLAGE N'A QUE SA TERRE. Tout ce que 44 ans de marche avaient vu etait « la, aujourd'hui » : un an apres l'ouverture d'une vieille partie,
        # « plus d'ocre, plus d'obsidienne, plus de chèvres » la meme semaine (le douzieme joueur neuf, 2026-12-30). Ceux qui marchent, eux, y retournent.
        fixe = bool(siennes) and all(b.village for b in siennes)
        for cle in [] if fixe else list(tribe.practice):
            sol = cle[4:] if cle.startswith("res:") else cle
            for m in (RESSOURCE if cle.startswith("res:") else DONNE).get(sol, ()):
                tribe.terre.setdefault(m, state.tick_count)
        for b in siennes:
            site = site_of(state, b) if b.village else None
            if site is not None and not site.data.champs and site.data.last_harvest:  # une partie sauvee l'hiver : ses champs sont sus (situation)
                site.data.champs = len(site.data.fields) or len(villages.choose_fields(state, site, b))
            vu(tribe, *learning.autour(state, b), state.tick_count)  # le meme regard que chaque semaine
        vu(tribe, (), learning.par_echange(tribe), state.tick_count)
    for tribe in state.tribes.values():
        if tribe.savoir is None and gens_de(state, tribe.id):
            naitre(state, tribe)
    systems.fn("arbre_passe.raconter")(state, say)


def presenter(state) -> None:
    """Une partie d'avant l'arbre s'ouvre avec lui : rien ne le disait (le douzieme joueur neuf, 2026-12-30)."""
    for t in state.tribes.values():
        if is_human(state, t.id) and t.savoir is not None:
            note(state, LogKind.DECOUVERTE, "Vos savoirs poussent maintenant tout seuls, selon ce que font vos gens : ouvrez Savoirs [T], et encouragez un métier.", to=t.id)


def encourager(state, tribe_id: int, usage: str) -> bool:
    """Le chef encourage UN metier ("" : aucun) : on y essaie plus de choses, un peu moins ailleurs."""
    tribe = state.tribes[tribe_id]
    if usage and (usage not in USAGES or usage == "pecher" and "rive" not in pays_de(state, tribe)):
        return False
    tribe.encourage = "" if tribe.encourage == usage else usage
    return True
