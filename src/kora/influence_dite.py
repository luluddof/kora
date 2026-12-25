"""L'INFLUENCE, DITE EN MOTS (interface ; la carte la montre : nappe.py, la
regle la compte : terres.py).

  - ici(state, h, point, nappe) : LA BULLE D'UN LIEU. Elle lit ce que la
    carte MONTRE a cet instant (Nappe.autour), au point sous la souris. Dedans,
    elle dit toujours qui suit qui, et combien ne suivent personne ; a moins
    de BORD lieue du trait, « Au bord de votre pays » (le trait suit le
    relief : il passe un peu a cote de la valeur nue) ; plus loin dehors, rien.
    Une terre partagee : ce que sont les rayures, qui y avance et pourquoi.
    Une terre a soi ou plus personne ne vit : qui y vivait, et qu'elle oublie.
    Hors de vue, ce qu'on y a vu ; un peuple inconnu n'a pas de nom ;
  - pays(state, tid) : LA LIGNE D'UN PAYS, sa taille, sa fleche (toujours sur
    trois mois), sa cause ; draw la dessine (le mode Influence, l'ecran du
    pays, la fiche d'un peuple) ;
  - raisons(state, tid) : ou les terres se gagnent et se perdent, en mots, avec
    leurs lieues ; cause n'en garde une que si elle fait la moitie du
    changement au moins ;
  - aide(state) : LA BULLE DE LA LIGNE (tip) : les raisons, ce que ce pays donne
    aujourd'hui (jamais une promesse), comment l'agrandir ;
  - gestes(state) : LES GESTES QUI L'AGRANDISSENT, le meilleur d'abord. Envoyer
    un clan, scinder : toujours vers un lieu precis et proche, essaye d'avance
    (il reste fidele, il passe l'hiver) ; sans un tel lieu, le geste ne se dit
    pas. montrer(state) : son repere sur la carte.
"""

from __future__ import annotations

import copy

from src.kora import bands as bandes, battle, casus, chiefs, diplo, francais, goods, guerre, influence, money, points, population, sites, situations, systems, tech
from src.kora import terres, theme, villages
from src.kora.gamestate import screen_held, seen_of
from src.kora.influence import ZONE_MIN
from src.kora.nappe import TIGHT, colonnes, part_au_point
from src.kora.path import astar_steps, search_limits
from src.kora.theme import C
from src.kora.types import Terrain
from src.kora.vision import is_explored, is_visible, vision_of

# Le trait dessine passe a moins de tant de lieues de la valeur nue
# (nappe_gl.NEAR, et un cheveu) : au plus pres, on est « au bord ».
BORD = 0.55
# Une terre est partagee (la carte y met des rayures) quand un autre y tient
# au moins cette part ; au-dessous de SAID_MIN, un peuple ne se dit pas.
PARTAGE = 0.06
SAID_MIN, SAID_MOST = 0.03, 3
# Combien de lieues carrees en trois mois pour dire qu'un voisin avance ; et de
# combien la part d'une terre quittee doit baisser en un mois : elle oublie.
FRONT = 0.35
OUBLI = 0.003
# Un clan a moins de tant de lieues d'un autre des votres : leurs terres se
# recouvrent.
SERRE = 6
# On ne conseille de scinder qu'une bande dont chaque moitie peut vivre.
SCINDER = 32
# LE LIEU D'UN CLAN DE PLUS (gestes) : a tant de lieues des votres au moins (ses
# terres sont a lui), de la bande qui part au plus (une a trois semaines) ;
# combien de lieux on essaie jusqu'a leur hiver ; ce qu'une lieue de marche
# ote a un lieu (en lieues carrees neuves).
ECART, PRES, ESSAIS, PAS = 4, 8, 3, 0.3
# Son repere, demande d'un clic, reste tant de semaines (la bande partie : non).
MONTRE = 26
# CE QUI COMPTE LE PLUS (2026-12-25, le deuxieme joueur neuf : 36 personnes sur
# un petit rond, 23 sur un grand, et rien ne disait pourquoi). La regle, mesuree
# (tests/test_conseils_du_pays.py) : un clan tient les neuf dixiemes de ses
# terres apres deux ans au meme lieu ; deux fois plus dans une vallee que sur une
# colline ; quatre fois plus de gens, un tiers de plus.
COMPTE_D_ABORD = "Compte d'abord le temps (deux ans sur place), puis le sol (une vallée vaut deux collines), puis le nombre de gens"
# Un changement d'attachement qui se dit (le prix du geste) ; un clan qui s'en
# ira un jour, ou qu'il vive, sert encore s'il reste tant de mois.
PRIX, DURE = 3, 39
# Une terre quittee : quelqu'un y vivait, a moins de tant de lieues.
QUITTE = 5
# La ligne : au-dessous, le pays ne bouge pas (en part de sa surface).
STABLE = 0.012
# Les gens ou les vivres d'un foyer expliquent ses terres quand ils changent de
# tant ce qu'il en tient (terres.pousse).
COMPTE = 0.04


def _known(state, tid: int) -> bool:
    """Ce peuple a-t-il un nom pour le joueur : le sien, un peuple rencontre,
    apercu, ou dont il a vu le village (la carte le nomme alors)."""
    me = state.viewer
    if tid == me or tid in diplo.contacts_of(state, me) or tid in seen_of(state, me):
        return True
    vis = vision_of(state, me)
    return vis is not None and any(rec[3] == tid for rec in vis.sites.values())


def _les(state, tid: int) -> str:
    """« les Rail », « un peuple inconnu »."""
    return f"les {state.tribes[tid].name}" if tid in state.tribes and _known(state, tid) else "un peuple inconnu"


# --- la bulle d'un lieu -----------------------------------------------------------


def _cells(state, h) -> dict:
    """Sans la nappe (un autre mode de carte, une carte sans dessin) : la carte
    du mois ; hors de vue, ce dont on se souvient (la part des siens, elle, est
    toujours d'aujourd'hui)."""
    world, me = state.world, state.viewer
    seen = is_visible(state, h, me)
    vis = vision_of(state, me)
    old = vis.zones if vis is not None else {}
    col, row = world._index(h)
    cells = {}
    side = colonnes(world.width, world.height, row)
    for r in range(row - 3, row + 4):
        for c in range(col - side, col + side + 1):
            k = (c % world.width, r)
            cell = world._influence.get(k)
            if not seen:
                mine = (cell or {}).get(me)
                cell = {t: v for t, v in zip(old[k][::2], old[k][1::2]) if t != me} if k in old else {}
                if mine:
                    cell[me] = mine
            if cell:
                cells[k] = cell
    return cells


def _loin(value, x: float, y: float, wide: float) -> float:
    """A combien de lieues du trait est ce point (plus de 0 : dedans) : la
    valeur, divisee par sa pente. value(x, y) : ce qui depasse du bord ; wide :
    la largeur d'une colonne ici, en rangees (points.largeur)."""
    e = 0.2
    v = value(x, y)
    dx = (value(x + e / wide, y) - value(x - e / wide, y)) / (2 * e)
    dy = (value(x, y + e) - value(x, y - e)) / (2 * e)
    return v / max(0.02, (dx * dx + dy * dy) ** 0.5)


def ici(state, h, point=None, nappe=None) -> list[str]:
    """Les lignes de la bulle (deux au plus) ; rien si l'on n'est chez
    personne, ni a son bord."""
    world, me = state.world, state.viewer
    if world.terrain(h) is Terrain.EAU:
        return []   # (le dessin ne peint pas l'eau)
    col, row = world._index(h)
    cells = nappe.autour(col, row) if nappe is not None else _cells(state, h)
    if not cells:
        return []
    at = points.center(h) if point is None else point
    x, y = points.to_colrow(*at)
    who = sorted({t for cell in cells.values() for t in cell if t in state.tribes})
    width = world.width
    parts = {t: part_au_point(cells, x, y, t, width, height=world.height) for t in who}
    if not parts:
        return []
    top = max(parts, key=lambda t: (parts[t], -t))
    rest = [t for t in who if t != top]
    second = max(rest, key=lambda t: (parts[t], -t), default=0)

    wide = max(TIGHT, points.largeur(width, world.height, y))
    z = _loin(lambda a, b: part_au_point(cells, a, b, top, width, height=world.height) - ZONE_MIN, x, y, wide)
    seen = is_visible(state, h, me)
    past = not seen and any(t != me and parts[t] >= SAID_MIN for t in who)
    if z < -BORD:
        return []
    before = "À votre dernière visite" if past else ""
    if second and parts[second] >= PARTAGE:
        out = [_cent(state, parts, before, past)]
        if parts[top] < ZONE_MIN:
            return out   # (entre deux pays : a personne, la carte n'y raye rien)
        out.append(_front(state, at, top, second, seen))
        return out
    if parts[top] < ZONE_MIN or z < BORD:
        n = max(1, round(100 * parts[top]))
        some = "1 personne" if n == 1 else f"{n} personnes"
        verb = ("suivait" if past else "suit") if n == 1 else ("suivaient" if past else "suivent")
        # DE QUEL COTE (2026-12-25, le deuxieme joueur neuf : « Au bord de votre
        # pays » dedans comme dehors), et ce qu'il y manque.
        if parts[top] >= ZONE_MIN:
            head = "Chez vous, tout au bord" if top == me else f"{_chez_eux(state, top)}, tout au bord"
            need = ""
        else:
            head = "Juste hors de votre pays" if top == me else f"Juste hors du pays {_des(state, top)}"
            need = f" (il en faut {round(100 * ZONE_MIN)})"
        head = f"{head} : {some} sur 100 {'vous' if top == me else 'les'} {verb}{need}"
        return [f"{before}, {head[0].lower()}{head[1:]}" if before else head]
    out = [_cent(state, parts, before, past)]
    if top == me:
        left = _quittee(state, at, parts)
        if left:
            out.append(left)
    return out


def _chez_eux(state, tid: int) -> str:
    return f"Chez {_les(state, tid)}"


def _des(state, tid: int) -> str:
    return f"des {state.tribes[tid].name}" if _known(state, tid) else "d'un peuple inconnu"


def _cent(state, parts: dict, before: str, past: bool) -> str:
    """« Sur 100 personnes, 15 vous suivent, 7 les Rail, 78 ne suivent
    personne » : le compte y est, le verbe aussi (2026-12-25, le deuxieme
    joueur neuf : « 80 personne » se lisait comme une faute)."""
    here = sorted((-round(100 * v), t) for t, v in parts.items() if v >= SAID_MIN)
    said, left, follow = [], 100, "suivaient" if past else "suivent"
    for k, (n, t) in enumerate(here[:SAID_MOST]):
        n = -n
        left -= n
        who = "vous" if t == state.viewer else _les(state, t)
        said.append(f"{n} {who}" if said else f"{n} vous {follow}" if t == state.viewer else f"{n} {follow} {who}")
    if left > 0:
        alone = left == 1
        said.append(f"{left} ne {('suivait' if past else 'suit') if alone else follow} personne")
    head = "sur 100 personnes, "
    return (f"{before}, {head}" if before else head.capitalize()) + ", ".join(said)


def _front(state, at, a: int, b: int, seen: bool) -> str:
    """Une terre partagee : ce que sont les rayures, qui de vous deux y avance
    depuis trois mois (terres.bilan : d'un mois a l'autre, la limite tremble
    d'un rien) et pourquoi."""
    head, me = "Rayures : terre partagée", state.viewer
    if me not in (a, b) or not seen:
        return head   # (hors de vue : ce qu'on y a vu, pas ce qui s'y passe)
    other = b if a == me else a
    got = terres.bilan(state, me)
    if not got["sait"]:
        return head
    move = sum(v for kind, who, v in got["mouvements"] if who == other and kind in ("avance", "recule", "front"))
    if abs(move) < FRONT:
        return f"{head} ; la limite tient en place"
    win, lose = (me, other) if move > 0 else (other, me)
    name = _les(state, win)
    said = "vous avancez" if win == me else f"{name} avance{'nt' if name.startswith('les ') else ''}"
    why = _pourquoi(state, at, win, lose)
    return f"{head} ; {said}{f' ({why})' if why else ''}"


def _pourquoi(state, at, win: int, lose: int) -> str:
    """Pourquoi l'un avance sur l'autre, ici : ce qu'on peut verifier sur la
    carte (la faim, qui est le plus pres, le nombre) ; "" si rien ne le dit."""
    me = state.viewer
    if not _known(state, win) or not _known(state, lose):
        return ""
    near, d_win = _plus_pres(state, at, win)
    foe, d_lose = _plus_pres(state, at, lose)
    if foe is not None and lose == me and terres.affame(state, foe.id):
        return "vos gens ont faim"
    if near is None or foe is None:
        return ""
    if d_lose - d_win >= 1.5:
        return "plus près"
    if near.population >= 1.3 * foe.population:
        return "plus nombreux"
    return ""


def _plus_pres(state, at, tid: int):
    """(la bande la plus proche de ce peuple, que le joueur voit, a combien de
    lieues) ; (None, 0) s'il n'en voit pas."""
    me, best, far = state.viewer, None, 0.0
    for band in state.bands.values():
        if band.tribe_id != tid or band.population <= 0 or band.kind == "armee" or (tid != me and not is_visible(state, band.position, me)):
            continue
        d = points.length(state.world, at, points.point_of(state.world, band)) / points.FINE
        if best is None or d < far:
            best, far = band, d
    return best, far


def _quittee(state, at, parts: dict) -> str:
    """Une terre a soi ou plus personne ne vit : qui y vivait, et le temps
    qu'elle met a oublier ; "" si quelqu'un vit tout pres."""
    near, d1, left, d2 = terres.proches(state.world, state.foyers.get(state.viewer, ()), at)
    if left is None or d2 >= d1 or d2 > QUITTE * points.FINE:
        return ""
    who = left[terres.NOM] or "Un de vos clans"
    me = state.viewer
    old = terres.parts_hier(state.world, at)
    now = influence.parts_au_point(state.world, at)
    if old is not None and old.get(me, 0.0) - now.get(me, 0.0) < OUBLI:
        return f"{who} vivait ici ; vos autres gens gardent cette terre"
    months = _mois_restants(me, old, now) if old is not None else 0
    # (plus loin que six mois, le rythme change trop : pas de nombre)
    when = "peu à peu" if not 0 < months <= 6 else "bientôt" if months < 2.5 else f"en {round(months)} mois environ"
    return f"{who} vivait ici : on vous y oublie {when}"


def _mois_restants(tid: int, old: dict, now: dict) -> float:
    """Dans combien de mois cette terre sera hors du bord, a ce rythme."""
    def weight(parts):
        return influence.PERSONNE * parts.get(tid, 0.0) / max(1e-3, 1.0 - sum(parts.values()))
    w, rate = weight(now), weight(old) - weight(now)
    least = influence.PERSONNE * ZONE_MIN / (1.0 - ZONE_MIN)
    return (w - least) / rate if rate > 0.02 and w > least else 0.0


def mettre(state, info: dict | None, point=None, nappe=None) -> dict | None:
    """La fiche d'un lieu (sim.hex_inspect), avec ces mots a la place de ses
    lignes d'influence ; ce que le sol lui fait reste dessous (Alt)."""
    if info is not None:
        said = ici(state, info["hex"], point, nappe)
        soil = _sol(state, info) if said or nappe is not None else ""
        # (une copie : celle de la semaine reste a sa place, render.shown_inspect)
        info = {**info, "zone": said + ([soil] if soil else []), "zone_court": len(said)}
    return info


def _sol(state, info: dict) -> str:
    """CE QUE LE SOL FAIT ICI A L'INFLUENCE (influence.sol_word) ; au bord d'une
    riviere ou d'un fleuve, c'est l'eau qui compte : elle va le long, elle passe
    mal en face (influence.LE_LONG, GUE ; 2026-12-25, le deuxieme joueur neuf :
    « L'influence coule vite ici (une vallée) » la ou le bord s'arrete a la
    riviere)."""
    world = state.world
    rivers = world.rivers
    size = max((rivers[row * world.width + col] >> 3 for col, row in (world._index(x) for x in world.hexes_in_radius(info["hex"], 1))), default=0) if rivers else 0
    if size >= 2 and influence.AISE.get(info["terrain"], 1.0) > 0.1:
        return "L'influence suit le fleuve, mais ne le passe presque pas" if size >= 3 else "L'influence suit la rivière, mais la passe mal"
    return influence.sol_word(info["terrain"])


# --- la ligne d'un pays ----------------------------------------------------------------


def _pousse(state, f: list, up: bool) -> tuple[str, str]:
    """Pourquoi les terres d'un foyer ou l'on vit toujours grandissent ou
    reculent : (mots, genre). Ses gens, ses vivres ou ses champs, seulement
    s'ils comptent vraiment dans la regle (les terres suivent de loin le nombre
    des gens : quatre fois plus en tiennent une moitie de plus) ; sinon, le lieu
    seul."""
    sign, more = (1, "plus") if up else (-1, "moins")
    people, food, fields = (sign * v for v in terres.pousse(f))
    most = max(people, food, fields)
    if most >= COMPTE:
        if food == most and up:
            # (2026-12-25, le deuxieme joueur neuf : « mieux nourris chez Armae »
            # pendant l'alerte « réserve à la limite »)
            if min(f[terres.NOURRIS][3:] or f[terres.NOURRIS]) < 100 * influence.PEU_DE_VIVRES:
                return f"moins faim {_a(f)}", "vivres"
            return (f"mieux nourris {_a(f)}", "vivres") if not _en_alerte(state, f) else (_autour(f), "foyer")
        if food == most:
            return f"peu de vivres {_a(f)}", "vivres"
        return (f"{more} de gens {_a(f)}", "gens") if people == most else (f"{more} de champs {_a(f)}", "champs")
    # Ce qu'on perd autour de gens qui restent est toujours ce qui est le plus
    # loin d'eux : ils ne tiennent pas tant de terres (2026-12-25, le deuxieme
    # joueur neuf : « terres trop loin de vos clans », aucun n'avait bouge).
    return (_autour(f), "foyer") if up else (f"trop de terres pour {_chez(f)}", "loin")


def _en_alerte(state, f: list) -> bool:
    """La reserve de ses gens est-elle en alerte (les mots de leur fiche) ?"""
    band = state.bands.get(f[terres.BANDE])
    return band is not None and bandes.food_verdict(bandes.provisions(state, band)) in ("vide", "juste")


def _a(f: list) -> str:
    """« à Ilsen », « chez Nera »."""
    return f"{'à' if f[terres.VILLAGE] else 'chez'} {f[terres.NOM] or 'vos gens'}"


def _chez(f: list) -> str:
    """« Ilsen », « le clan de Nera »."""
    if not f[terres.NOM]:
        return "votre village" if f[terres.VILLAGE] else "un de vos clans"
    return f[terres.NOM] if f[terres.VILLAGE] else f"le clan {francais.de(f[terres.NOM])}"


def _autour(f: list) -> str:
    """« autour d'Ilsen », « autour du clan de Nera »."""
    if not f[terres.NOM]:
        return "autour de votre village" if f[terres.VILLAGE] else "autour d'un de vos clans"
    return f"autour {francais.de(f[terres.NOM])}" if f[terres.VILLAGE] else f"autour du clan {francais.de(f[terres.NOM])}"


def raisons(state, tid: int, got: dict | None = None) -> list[tuple[float, str, str]]:
    """OU LES TERRES SE GAGNENT ET SE PERDENT en trois mois (terres.bilan) :
    [(lieues carrees, mots, genre)], la plus grande d'abord. Un genre :
    "faim", "quitte", "parti", "neuf", "vivres", "gens", "champs", "foyer",
    "loin", "voisin"."""
    got = terres.bilan(state, tid) if got is None else got
    # Un meme lieu, un meme voisin : une seule raison.
    homes: dict[int, dict] = {}
    foes: dict[int, dict] = {}
    out = []
    for kind, who, v in got["mouvements"]:
        if kind == "quitte":
            f = terres.foyer(state, tid, who)
            place = f"là où vivait {_chez(f)}" if f is not None else "là où plus personne ne vit"
            out.append((v, place, "quitte"))
        elif kind == "parti":
            f = terres.foyer(state, tid, who)
            out.append((v, f"{_chez(f)} vous a quittés" if f is not None else "un clan vous a quittés", "parti"))
        else:
            row = (homes if kind in ("foyer", "faim") else foes).setdefault(who, {})
            row[kind] = row.get(kind, 0.0) + v
    for number, row in sorted(homes.items()):
        f, v = terres.foyer(state, tid, number), sum(row.values())
        if f is not None and v > 0 and f[terres.JUSQU] >= 0:
            # Elle est repartie : la terre gagnee est la sienne, ou elle est.
            f = next((g for g in state.foyers.get(tid, ()) if g[terres.BANDE] == f[terres.BANDE] and g[terres.JUSQU] < 0), f)
        if f is None:
            continue
        if v < 0 and row.get("faim", 0.0) <= v / 2.0:
            out.append((v, f"la faim {_a(f)}", "faim"))
        elif f[terres.JUSQU] >= 0:
            out.append((v, f"là où vivait {_chez(f)}", "quitte"))
        elif v > 0 and state.tick_count - f[terres.DEPUIS] < terres.AN - terres.GLISSE:
            out.append((v, f"votre nouveau village, {f[terres.NOM]}" if f[terres.VILLAGE] else f"{_chez(f)} s'installe", "neuf"))
        else:
            out.append((v, *_pousse(state, f, v > 0)))
    for other, row in sorted(foes.items()):
        v, name = sum(row.values()), _les(state, other)
        many = name.startswith("les ")
        if v < 0:
            said = f"{name} avance{'nt' if many else ''}" if row.get("avance", 0.0) <= v / 2.0 else f"la guerre avec {name}" if guerre.declared_war(state, tid, other) else f"face {'aux ' + name[4:] if many else 'à ' + name}"
        else:
            said = f"{name} recule{'nt' if many else ''}" if row.get("recule", 0.0) >= v / 2.0 else f"vous avancez vers {name}"
        out.append((v, said, "voisin"))
    return sorted(out, key=lambda it: (-abs(it[0]), it[1]))


# Plusieurs raisons du meme genre, dites ensemble.
ENSEMBLE = {
    "faim": "la faim", "quitte": "là où vos clans ne vivent plus", "parti": "des clans vous ont quittés", "neuf": "vos clans s'installent", "vivres": "les vivres de vos clans",
    "gens": "vos clans grandissent", "champs": "les champs de vos villages", "foyer": "autour de vos clans", "loin": "trop de terres pour vos clans", "voisin": "vos voisins",
}


def cause(rows: list, change: float) -> str:
    """La raison qui fait au moins la moitie du changement ; sinon plusieurs du
    meme genre ; sinon « en plusieurs endroits », ce qui est vrai."""
    same = [(abs(v), text, kind) for v, text, kind in rows if v * change > 0]
    total = sum(v for v, _t, _k in same)
    if not same or total <= 0:
        return ""
    if same[0][0] >= total / 2.0:
        return same[0][1]
    kinds: dict[str, float] = {}
    for v, _text, kind in same:
        kinds[kind] = kinds.get(kind, 0.0) + v
    best = max(kinds, key=lambda k: (kinds[k], k))
    return ENSEMBLE[best] if kinds[best] >= total / 2.0 else "en plusieurs endroits"


def pays(state, tid: int) -> dict:
    """Ou en est ce pays : "taille" (en mots), "sens" (1, 0, -1 ; None : on ne
    sait pas encore), "suite" (« 6 de moins en 3 mois (la faim à Ilsen) »)."""
    got = terres.bilan(state, tid)
    mine = tid == state.viewer
    now, was = got["surface"], got["avant"]
    if now < 0.5:
        return {"taille": "aucune terre", "sens": None, "suite": ""}
    n = max(1, round(now)) if mine else max(10, round(now / 10.0) * 10)
    said = francais.nombre(n, "lieue carrée", "lieues carrées")
    out = {"taille": said if mine else f"environ {said}", "sens": None, "suite": ""}
    if not got["sait"]:
        return out   # trop tot pour dire ou il va
    # L'ecart des deux nombres que le joueur a lus.
    gap = n - round(was) if mine else 0
    change = now - was
    if abs(change) < max(0.75, (STABLE if mine else 4 * STABLE) * was) or (mine and gap * change <= 0):
        return {**out, "sens": 0, "suite": "stable depuis 3 mois"}
    up = change > 0
    if not mine:
        return {**out, "sens": 1 if up else -1, "suite": "s'étend depuis 3 mois" if up else "recule depuis 3 mois"}
    why = cause(raisons(state, tid, got), change)
    return {**out, "sens": 1 if up else -1, "suite": f"{abs(gap)} de {'plus' if up else 'moins'} en 3 mois" + (f" ({why})" if why else "")}


def draw(surf, state, tid: int, x: int, y: int, most: int, role: str = "petit") -> int:
    """La ligne d'un pays : son nom, sa taille, la fleche, la cause ; rend sa
    largeur (0 : pas de pays)."""
    if tid not in state.tribes:
        return 0
    said = pays(state, tid)
    x0 = x
    x += theme.text(surf, "Votre pays : " if tid == state.viewer else "Leur pays : ", role, C.cendre, (x, y), most)
    x += theme.text(surf, said["taille"], role, C.os, (x, y), most - (x - x0))
    if said["suite"]:
        color = {1: C.bon, -1: C.mauvais}.get(said["sens"], C.lin)
        x += 8
        if said["sens"]:
            theme._arrow(surf, x, y + theme.font(role).get_height() // 2 - 3, said["sens"] > 0, color)
            x += 12
        x += theme.text(surf, said["suite"], role, color, (x, y), most - (x - x0))
    return x - x0


# --- la bulle de la ligne : pourquoi, a quoi il sert, comment l'agrandir ------------------


def _dons(state) -> tuple[str, list[str]]:
    """CE QUE CE PAYS DONNE AUJOURD'HUI, avec les vrais nombres du moment : ce
    qui sert partout chez soi, puis (Alt) ce que touchent les clans, les routes."""
    me, world = state.viewer, state.world
    know = tech.bonuses(state.tribes[me])
    said = []
    if know.home_food > 1.0:
        said.append(f"+{round(100 * (know.home_food - 1.0))} % de cueillette")
    said.append(f"+{battle.HOME_MORALE:.0f} de moral au combat")
    if know.home_defense > 1.0:
        said.append(f"+{round(100 * (know.home_defense - 1.0))} % en défense")
    more = []
    core = zone = 0
    for band in state.bands.values():
        if band.tribe_id != me or band.population <= 0 or band.kind == "armee" or chiefs.is_chief_band(state, band):
            continue
        v = influence.part_au_point(world, points.point_of(world, band), me)
        core, zone = core + (v >= influence.CORE_MIN), zone + (ZONE_MIN <= v < influence.CORE_MIN)
    for n, gain in ((core, chiefs.CORE_PART), (zone, chiefs.ZONE_PART)):
        if n:
            more.append(f"{francais.nombre(n, 'clan y vit', 'clans y vivent')} : +{gain:.0f} d'attachement{' chacun' if n > 1 else ''}")
    if know.tolls:
        n = sum(1 for r in goods.all_routes(state) if r.paid > 0 and money.toll_owner(state, r) == me)
        more.append(f"Péages : {francais.nombre(n, 'route étrangère paie', 'routes étrangères paient')}" if n else "Péages : aucune route étrangère n'y passe")
    return "Chez vous : " + ", ".join(said), more


def _risques(state) -> list[str]:
    """Ce qu'une frontiere partagee coute : un motif de guerre."""
    me, out = state.viewer, []
    for other, theirs in casus.terres_disputees(state, me):
        out.append(f"Terres partagées avec {_les(state, other)} : un motif de guerre pour {'eux' if theirs else 'vous'}")
    return out


def _cle(state) -> tuple:
    """Ce qui change les gestes : les bandes, leur faim, le savoir, le mois
    (temps qui court : la saison)."""
    me = state.viewer
    mine = tuple((b.id, b.position, bool(b.path), b.village, b.population >= SCINDER, chiefs.obeys(state, b), terres.affame(state, b.id))
                 for b in state.bands.values() if b.tribe_id == me and b.population > 0 and b.kind != "armee")
    return me, len(state.tribes[me].knowledge), state.tick_count // situations.plan_weeks(state), mine


def gestes(state) -> list[dict]:
    """COMMENT L'AGRANDIR : ce qu'on peut faire aujourd'hui, le plus utile
    d'abord. [{"text", "band", "tip"}] ; "tip" : le lieu a montrer, comme un
    conseil du plan d'hiver ("kind", "marks", "goes"), None s'il n'y en a pas.
    Un lieu se cherche (30 ms) : pendant une image, ce qui etait garde, et la
    demande ("_grandir_wanted" ; Play._plan_frame la fait en morceaux)."""
    held = state.__dict__.get("_grandir")
    if held is not None and (state.__dict__.get("_mid_step") or screen_held(state)):
        return held[1]
    key = _cle(state)
    if held is not None and held[0] == key:
        return held[1]
    if state.__dict__.get("_mid_step") or screen_held(state) or state.__dict__.get("_forecast_work") is not None:
        state.__dict__["_grandir_wanted"] = True
        return held[1] if held is not None and held[0][0] == key[0] else _sans_lieu(state)
    return systems.drive(gestes_steps(state))


def gestes_steps(state):
    """gestes en morceaux ; gardes si rien n'a change entre deux."""
    key = _cle(state)
    rows = yield from _gestes_steps(state)
    if _cle(state) == key:
        state.__dict__["_grandir"] = (key, rows)
    return rows


def _miens(state) -> list:
    return [b for b in state.bands.values() if b.tribe_id == state.viewer and b.population > 0 and b.kind != "armee"]


def _sans_lieu(state) -> list[dict]:
    """Les gestes qui ne vont nulle part : la faim d'abord, un village, et ce
    qui compte partout (COMPTE_D_ABORD)."""
    me, bands, out = state.viewer, _miens(state), []
    hungry = sorted((b for b in bands if terres.affame(state, b.id)), key=lambda b: (not b.village, -b.population, b.id))
    if hungry:
        out.append(f"nourrissez {terres.nom(state, hungry[0]) or 'vos gens'} (la faim réduit de moitié ce qu'il apporte)")
    settled = any(b.village for b in bands)
    if not settled and tech.bonuses(state.tribes[me]).villages > 0:
        out.append("fondez un village (une fois et demie un clan)")
    out.append("plus de gens nourris, plus de champs, et du temps (deux ans)" if settled else "restez deux ans sur un bon sol (vallée, plaine) : cela compte plus que le nombre de gens")
    return [{"text": text, "band": None, "tip": None} for text in out]


def _gestes_steps(state):
    world, bands = state.world, _miens(state)
    plain = _sans_lieu(state)
    out = plain[:-1]
    # (une bande qui a son conseil pour l'hiver : celui-la d'abord)
    free = [b for b in bands if not b.path and chiefs.obeys(state, b) and not terres.affame(state, b.id) and not situations.plan_of(state, b)]
    # Un clan qui vit sur les terres d'un autre des votres n'en ajoute guere.
    # Des deux, celui du chef reste : loin de lui, les autres se detachent.
    # Celui qui vient de s'installer aussi : le temps compte d'abord (2026-12-25,
    # le troisieme joueur neuf : 15 semaines apres avoir suivi le conseil, il
    # fallait deplacer le meme clan, et la bulle disait de rester deux ans).
    young = {f[terres.BANDE]: 2 * terres.AN - (state.tick_count - f[terres.DEPUIS]) for f in state.foyers.get(state.viewer, ()) if f[terres.JUSQU] < 0}
    young = {bid: left for bid, left in young.items() if left > 0}
    near = sorted((min(points.length(world, points.point_of(world, band), points.point_of(world, b)) for b in bands if b is not band), band.id, band)
                  for band in free if not band.village and band.id not in young and len(bands) > 1 and not chiefs.is_chief_band(state, band))
    for d, _id, band in near[:2]:
        if d >= SERRE * points.FINE:
            break
        yield
        got = yield from _lieu_steps(state, band, bands, False)
        if got is not None:
            out.append(_geste(state, band, got, f"envoyez {terres.nom(state, band) or 'un clan'}", "lieu"))
            break
    # (un clan plutot qu'un village : ses champs y perdraient la moitie des bras)
    big = max((b for b in free if b.population >= SCINDER and bandes.can_split(state, b.id)), key=lambda b: (not b.village, b.population, -b.id), default=None)
    if big is not None and _tiennent(state, bands):
        yield
        got = yield from _lieu_steps(state, big, bands, True)
        if got is not None:
            name = terres.nom(state, big)
            head = f"formez une bande{f' à {name}' if name else ''} et menez-la" if big.village else f"scindez {name or 'un clan'}, une moitié"
            out.append(_geste(state, big, got, head, "scinder"))
    if young and not any(g["tip"] for g in out):
        bid = max(young, key=lambda b: (young[b], -b))
        if bid in state.bands:
            name = terres.nom(state, state.bands[bid])
            out.append({"text": f"laissez le temps à {name or 'votre clan'} (ses terres grandissent encore {max(1, round(young[bid] / 4.33))} mois)", "band": None, "tip": None})
    return out + plain[-1:]


def _tiennent(state, bands) -> bool:
    """Un clan de plus (« Beaucoup de clans ») n'en detache-t-il aucun ?"""
    less = chiefs.CLAN_COST if chiefs.clans(state, state.viewer) >= chiefs.CLANS_FREE else 0.0
    there = [chiefs.steady(state, b) for b in bands if chiefs.gains_autonomy(state, b)]
    return not less or not any(chiefs.FAITHFUL <= v < chiefs.FAITHFUL + less for v in there)


def _geste(state, band, got: dict, head: str, kind: str) -> dict:
    """« envoyez Nera à 4 lieues à l'ouest (1 sem.) » ; son prix, s'il y en a un."""
    # Son prix : ce que le lieu change, pas ce qui l'attend s'il reste ; la
    # moitie d'un clan, elle, change aussi de chef.
    half = kind == "scinder"
    lost = (got["now"] if half else min(got["now"], got["stay"])) - got["then"]
    gone = f", départ en {chiefs.when_short(got['months'])}" if got["months"] is not None else ""
    price = f", attachement {got['now']:.0f} → {got['then']:.0f}{gone}" if lost >= PRIX else ""
    mark = {"hex": got["hex"], "weeks": got["weeks"], "dead": 0, "who": band.id, "half": half, "verdict": got["verdict"]}
    text = f"{head} {francais.a_lieues(got['lieues'])} {francais.au_cap(got['cap'])} ({got['weeks']} sem.{price})"
    tip = {"kind": kind, "band": band.id, "from": band.position, "until": state.tick_count + MONTRE, "marks": [mark], "goes": [1] if half else [],
           "short": text, "text": text}
    return {"text": text, "band": band.id, "tip": tip}


def _lieu_steps(state, band, bands, half: bool):
    """UN LIEU PROCHE POUR UN CLAN DE PLUS (2026-12-25, le deuxieme joueur
    neuf : « envoyez Nera vivre plus loin » suivi, le clan se detache du
    village et part dans l'annee). Connu, a personne, a ECART lieues des votres
    au moins, a portee d'un village s'il y en a un (villages.NEAR : dessous, un
    clan perd 36 points de plus), la ou il y a le plus de terres neuves, sur un
    bon sol. Puis essaye pour de vrai : il y reste fidele (chiefs.lives_at), il
    y arrive et passe l'hiver (la prevision de la fiche). half : la moitie qui
    part. None : aucun."""
    world, me = state.world, state.viewer
    homes = sites.of_tribe(state, me, "village")
    around = [points.point_of(world, b) for b in bands if half or b is not band]
    here, new = points.point_of(world, band), {}

    def land(h) -> float:
        """Ce que cette lieue vaudrait, neuve (0 : a vous, a un autre, l'eau)."""
        if h not in new:
            ground, value = world.terrain(h), 0.0
            if ground is not Terrain.EAU and is_explored(state, h, me):
                parts = influence.parts_au_point(world, points.center(h))
                if parts.get(me, 0.0) < ZONE_MIN and all(v < PARTAGE for t, v in parts.items() if t != me):
                    value = min(1.0, influence.AISE.get(ground, 1.0)) / influence.TENIR.get(ground, 1.0)
            new[h] = value
        return new[h]

    found = []
    for k, h in enumerate(world.hexes_in_radius(band.position, PRES)):
        if k % 40 == 39:
            yield
        if h == band.position or land(h) <= 0.1:
            continue
        at = points.center(h)
        if homes and min(points.lieux(world, s, h) for s in homes) > villages.NEAR:
            continue
        if min((points.length(world, at, p) for p in around), default=ECART * points.FINE) < ECART * points.FINE:
            continue
        gain = sum(land(x) for x in world.hexes_in_radius(h, 2))
        found.append((PAS * points.length(world, here, at) / points.FINE - gain, k, h))
    yield
    one, two = situations._walking(band, ()), situations._walking(band, ())
    if half:
        moved = band.population // 2
        share = band.stock * moved / band.population
        population.sized(one, band.population - moved).stock = band.stock - share
        population.sized(two, moved).stock = share
        # (comme chiefs.on_split : ni le village, ni le chef ne partent)
        two.id, two.village, two.leader, two.notables = -1 - band.id, 0, None, list(band.notables[1:])
        two.apart = state.tick_count if band.village else band.apart
        two.loyalty = chiefs.START_LOYALTY if chiefs.is_chief_band(state, band) else band.loyalty
    stay = chiefs.steady(state, two)
    tried = 0
    for _score, _k, h in sorted(found, key=lambda t: t[:2]):
        heart = chiefs.lives_at(state, two, h, more=1 if half else 0)
        # Fidele la-bas ; ou, s'il s'en ira de toute facon, ni plus tot ni bientot.
        if heart["then"] < min(chiefs.FAITHFUL, stay - 1) or (heart["leaves"] and (heart["months"] or chiefs.FORESEE) < DURE):
            continue
        tried += 1
        if tried > ESSAIS:
            break
        limit_cost, limit_nodes = search_limits(points.lieux(world, band, h), True)
        route = yield from astar_steps(world, band.position, h, max_cost=limit_cost, max_nodes=limit_nodes,
                                       water_ok=bandes._water_ok(state, me), costs=bandes.costs_of(state, me))
        if not route:
            continue
        walker = situations._walking(two, route[1:] if route[0] == band.position else route)
        there = yield from bandes.forecast_steps(situations._virtual(state, put=[one, walker] if half else [walker]), walker)
        yield
        if there is None or there.get("dead", 0) or not situations._safe(there):
            continue
        return {"hex": world.canonicalize(h), "lieues": points.lieux(world, band, h), "cap": points.heading8(world, band, h),
                "weeks": max(1, there.get("walk") or len(walker.path)), "verdict": bandes.food_verdict(there), "now": heart["now"], "then": heart["then"], "stay": stay,
                "months": heart["months"]}
    return None


def montrer(state) -> dict | None:
    """Le geste que dit la bulle, s'il a un lieu : son repere sur la carte (la
    souris sur la ligne ; un clic le garde, Play.show_grow)."""
    tip = next(iter(gestes(state)), {}).get("tip") if state.viewer in state.tribes else None
    return tip if tip is not None and tip["band"] in state.bands else None


def _agrandir(state) -> list[str]:
    return [g["text"] for g in gestes(state)]


def _comptes(state) -> list[tuple[int, str]]:
    """Les raisons, en lieues carrees entieres dont la somme est l'ecart que la
    ligne dit. Une seule raison : la ligne la dit deja, rien ici."""
    got = terres.bilan(state, state.viewer)
    moves = [(round(v), text) for v, text, _k in raisons(state, state.viewer, got) if abs(v) >= 1.0][:4] if got["sait"] else []
    if len(moves) < 2:
        return []
    left = round(got["surface"]) - round(got["avant"]) - sum(n for n, _text in moves)
    return moves + ([(left, "ailleurs, un peu partout")] if left else [])


def aide(state) -> list:
    """Les rangees de la bulle (theme.tooltip) : pourquoi il bouge, ce qu'il
    donne, ce qu'il risque, comment l'agrandir ; puis Alt."""
    me = state.viewer
    if me not in state.tribes:
        return []
    (gives, more), grow, risks = _dons(state), _agrandir(state), _risques(state)
    said = lambda moves: [(f"{'+' if n > 0 else '−'}{abs(n)} en 3 mois : {text}", C.bon if n > 0 else C.mauvais) for n, text in moves]
    # Ce qu'on lit sans Alt fait toujours le compte de la ligne : les raisons si
    # elles tiennent, sinon les plus grandes et le reste (2026-12-25 : « 10 de
    # plus », puis +6 et +2 : les 2 d'ailleurs etaient sous Alt).
    # Un pays stable n'a rien a expliquer : ses petits ecarts sont sous Alt.
    moves, room = _comptes(state), 2 if risks else 3
    still = pays(state, me)["sens"] == 0
    seen, hidden = ([], moves) if still else (moves, []) if len(moves) <= room else (moves[:room - 1], moves[room - 1:])
    left = 0 if still else sum(n for n, _text in hidden)
    seen = seen + ([(left, "ailleurs")] if left else [])
    show = " · clic : le montrer" if montrer(state) is not None else ""
    out = said(seen) + [(gives, C.os)] + [(line, C.alerte) for line in risks[:1]] + [(f"Pour l'agrandir : {grow[0]}{show}", C.braise)]
    rest = said(hidden) + [(line, C.os) for line in more] + [(line, C.alerte) for line in risks[1:]] + [(f"Ou : {line}", C.braise) for line in grow[1:]]
    rest.append((COMPTE_D_ABORD, C.cendre))
    if any(b.village for b in _miens(state)):
        rest.append((chiefs.FAR_RULE, C.cendre))
    rest.append((f"Le trait passe où {round(100 * ZONE_MIN)} personnes sur 100 vous suivent", C.cendre))
    return theme.more(out, rest)


def tip(surf, state, rect, mouse) -> None:
    """La bulle, la souris sur la ligne (rect)."""
    x, y, w, h = rect
    if x <= mouse[0] <= x + w and y <= mouse[1] <= y + h:
        theme.tooltip(surf, aide(state), x, y - 8, 380, avoid=rect, terms=False, most=None)
