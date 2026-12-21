"""LE JOURNAL du joueur : des lignes datees (annee, semaine), d'un genre
(LogKind : combat, survie, saison, decouverte, politique - "Peuples" a
l'ecran), avec la case ou elles se passent (un clic y emmene la camera).

GameLog garde les LOG_CAP dernieres lignes ; filtered les trie pour les
filtres de l'onglet Journal. season_fr / terrain_fr : les noms francais des
saisons et des sols dans les textes. Un message du jeu passe par
gamestate.note (jamais GameLog.add directement : un joueur, un journal).
N'importe pas pygame.
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from src.kora import francais
from src.kora.types import Season, Terrain


# LE GENRE D'UNE LIGNE (2026-12-08, le testeur : « La bande se scinde » sous
# le filtre Survie ; aucune regle n'etait ecrite). Le filtre que le joueur
# choisirait pour la retrouver :
#   COMBAT     : les combats, les raids, les sieges, les troupes et l'ost ;
#   SURVIE     : manger et tenir : vivres, faim, maladies, chasse, champs,
#                greniers, campements et caches, les lieux ou l'on vit ;
#   SAISON     : le temps qui passe (les saisons, l'hiver qui vient) ;
#   DECOUVERTE : les savoirs, les cartes a decider, le monde decouvert ;
#   POLITIQUE  : « Peuples » a l'ecran : qui l'on est et avec qui : vos clans
#                (se scinder, se reunir, chefs, attachement), les autres peuples.
KIND_RULE = {
    "combat": "les combats, les raids, les sièges, les troupes et l'ost",
    "survie": "manger et tenir : vivres, faim, maladies, chasse, champs, greniers, campements",
    "saison": "le temps qui passe : les saisons, l'hiver qui vient",
    "decouverte": "les savoirs, les cartes à décider, le monde découvert",
    "politique": "vos clans (se scinder, se réunir, chefs, attachement) et les autres peuples",
}


class LogKind(Enum):
    COMBAT = "combat"
    SURVIE = "survie"
    SAISON = "saison"
    DECOUVERTE = "decouverte"
    POLITIQUE = "politique"


LOG_CAP = 120

FILTER_ALL = "tous"
FILTERS = (
    FILTER_ALL,
    LogKind.COMBAT.value,
    LogKind.SURVIE.value,
    LogKind.SAISON.value,
    LogKind.DECOUVERTE.value,
    LogKind.POLITIQUE.value,
)


@dataclass
class LogEntry:
    year: int
    week: int
    kind: LogKind
    text: str
    seq: int = 0
    hex: object = None
    # LE DETAIL, DANS LA BULLE (2026-12-10, tour 7, le testeur : "Risque : la
    # disette..." en cinq lignes dans les nouvelles et le journal) : la ligne
    # dit un nombre et son sens ; le reste (le pourquoi, le conseil) se lit au
    # survol (render.draw_toasts, draw_journal). "" : pas de detail.
    detail: str = ""


@dataclass
class GameLog:
    entries: list[LogEntry] = field(default_factory=list)
    seq: int = 0

    def add(
        self, kind: LogKind, text: str, year: int, week: int, where=None, detail: str = ""
    ) -> LogEntry:
        self.seq += 1
        # La relecture (2026-12-02) : "Famine : 1 morts", "Le clan de Urraur"
        # ne s'ecrivent plus, d'ou que vienne la phrase (francais.relire).
        entry = LogEntry(
            year=year, week=week, kind=kind, text=francais.relire(text), seq=self.seq, hex=where,
            detail=francais.relire(detail) if detail else "",
        )
        self.entries.append(entry)
        if len(self.entries) > LOG_CAP:
            self.entries = self.entries[-LOG_CAP:]
        return entry

    def filtered(self, filt: str, newest_first: bool = True) -> list[LogEntry]:
        if filt == FILTER_ALL:
            # LE CALENDRIER N'EST PAS UNE NOUVELLE (2026-12-21, le troisieme
            # testeur : « L'hiver commence aux pôles ; il gagne l'équateur… »,
            # deux lignes a chaque saison, remplissaient le Journal) : la barre
            # dit la saison ; ses lignes restent sous leur filtre (Saisons).
            rows = [e for e in self.entries if e.kind.value not in CALENDAR_KINDS]
        else:
            rows = [e for e in self.entries if e.kind.value == filt]
        rows.sort(key=lambda e: e.seq, reverse=newest_first)
        return rows


# --- les repetitions (2026-11-19) --------------------------------------------------------
# Ses parties neuves : 18 lignes du journal sur 32 disaient "Famine : 1
# morts", une par semaine. A l'ecran (le journal, les nouvelles), les
# lignes qui se suivent et ne different que par leurs nombres n'en font
# qu'une : "Famine : 12 morts", de telle semaine a telle autre, 9 fois.
# L'ACCORD (2026-12-02, le testeur : "Famine : 1 morts") : "1 mort" et "3
# morts" se repetent (le nom qui suit le nombre compte sans son s), et la
# somme accorde ce nom (francais.accorde).
_DIGITS = re.compile(r"\d+")
_COUNTED = re.compile(r"(\d+)( )([^\W\d_]+)")


def _no_plural(match) -> str:
    word = match.group(3)
    return "# " + (word[:-1] if len(word) > 2 and word[-1] in "sx" else word)


# UNE LIGNE QUI SE SOMME (2026-12-11, tour 8 bis, le testeur A : deux
# scissions la meme semaine, « 24 et 23 » puis « 12 et 12 » ; la nouvelle
# disait « Le clan se scinde : 24 et 23 (2 fois) », le journal « semaines 17
# a 17 · 2 fois : Le clan se scinde : 12 et 12 » : deux textes differents
# regroupes, l'un des deux perdu) : un seul nombre, sans signe (un compte
# de ce qui est arrive : « Famine : 1 mort ») ; ses lignes se regroupent en
# additionnant. Les autres (deux nombres, ou un bilan signe comme « −25 en
# hiver », une prevision) ne se regroupent que si leur texte est le meme.
_SIGNED = re.compile(r"[−+\-]\s?\d")


# LA FAMINE COMPTE DEUX CHOSES (2026-12-21) : ceux qui meurent et ceux qui
# partent chercher a manger ; chacune s'additionne ("Famine : 5 morts dans le
# clan de Diar, 6 partis chercher a manger."), et une semaine sans depart
# rejoint le meme groupe.
_FAMINE = re.compile(r"^Famine : (\d+|aucun) morts? (\D.*?)(?:, (\d+) partis? chercher à manger)?\.$")


def famine_text(dead: int, gone: int, place: str) -> str:
    """LA LIGNE DE LA FAMINE : les morts, ou (place : "au village de Kora"),
    et ceux qui sont partis chercher a manger."""
    more = f", {francais.nombre(gone, 'parti')} chercher à manger" if gone > 0 else ""
    return f"Famine : {francais.nombre(dead, 'mort') if dead > 0 else 'aucun mort'} {place}{more}."


def summable(text: str) -> bool:
    """La ligne porte-t-elle UN compte a additionner (un seul nombre, sans
    signe ; ou celle de la famine, qui en porte deux) ?"""
    if _FAMINE.match(text):
        return True
    return len(_DIGITS.findall(text)) == 1 and _SIGNED.search(text) is None


def repeat_key(entry) -> tuple:
    """Ce qui fait que deux lignes se repetent : le genre et le texte : sans
    son nombre (ni l'accord du nom qui suit) si c'est un compte a additionner
    (summable), sinon le texte entier. Le lieu n'y est pas (une bande qui a
    faim marche) : UNE LIGNE QUI S'ADDITIONNE NOMME CE QU'ELLE COMPTE
    (2026-12-12, tour 8 quater ; le testeur A : « 498 de vivres mis au
    campement, en 2 fois », 246 puis 252, 246 repris entre les deux sans un
    mot ; et 252 et 258 de deux bandes dans deux campements, additionnes) :
    « Famine : 1 mort dans le clan d'Urraur » ; une reserve, elle, se dit
    avec ce qu'elle garde apres (« ... au campement (Vallée) : réserve
    246/600 » : deux nombres, elle ne s'additionne jamais)."""
    kind = getattr(entry.kind, "value", entry.kind)
    if not summable(entry.text):
        return (kind, entry.text)
    lost = _FAMINE.match(entry.text)
    if lost:
        return (kind, "famine", lost.group(2))
    text = _COUNTED.sub(_no_plural, entry.text)
    return (kind, _DIGITS.sub("#", text))


def merged_text(texts: list[str]) -> str:
    """Le texte d'un groupe : un compte (summable), la somme, et le nom qui
    le suit accorde ("Famine : 1 mort" x 3 -> "Famine : 3 morts") ; sinon
    le premier de la liste (les textes d'un tel groupe sont les memes)."""
    first = texts[0]
    lost = [_FAMINE.match(t) for t in texts]
    if all(lost):
        return famine_text(sum(int(m.group(1)) for m in lost if m.group(1) != "aucun"), sum(int(m.group(3) or 0) for m in lost), lost[0].group(2))
    nums = [_DIGITS.findall(t) for t in texts]
    if not all(summable(t) for t in texts):
        return first
    total = sum(int(n[0]) for n in nums)
    # Un texte qui avait deja la bonne forme (singulier ou pluriel) la donne.
    for text, n in zip(texts, nums):
        if (int(n[0]) >= 2) == (total >= 2):
            return _DIGITS.sub(str(total), text, count=1)
    merged = _DIGITS.sub(str(total), first, count=1)
    if total < 2:
        return merged
    return _COUNTED.sub(lambda m: f"{m.group(1)} {francais.accorde(total, m.group(3))}", merged, count=1)


def repeat_text(texts: list[str]) -> str:
    """La dalle d'une nouvelle qui se repete (partie : la famine de chaque
    semaine), dite comme le journal la dit : la somme, et EN COMBIEN DE FOIS
    ("Famine : 2 morts dans la bande d'Ilta, en 2 fois." quand le journal
    dit deux fois "1 mort" ; 2026-12-08, le testeur lisait "2 morts... (2
    fois)" comme 4 morts) ; sans nombre a additionner, "(3 fois)"."""
    if len(texts) < 2:
        return texts[0] if texts else ""
    merged = merged_text(texts).rstrip()
    end = "." if merged.endswith(".") else ""
    base = merged[:-1] if end else merged
    if all(summable(t) for t in texts):
        return f"{base}, en {len(texts)} fois."
    return f"{base} ({len(texts)} fois){end}"


# LES NOUVELLES D'UNE MEME FAMINE SE REGROUPENT AUSSI QUAND ELLES ALTERNENT
# (2026-12-11, tour 8 bis ; le testeur A, sa_partie : six lignes « Famine :
# 1 mort dans le clan d'Urraur », « ... dans la bande d'Urar », l'une apres
# l'autre, semaine apres semaine, non regroupees : seules les lignes qui se
# suivaient se regroupaient). Une ligne rejoint un groupe d'au plus
# REPEAT_BACK groupes plus haut si tous ceux d'entre eux sont du meme genre
# qu'elle (une autre nouvelle de la meme famine) ; une ligne d'un autre genre
# entre les deux les garde a part.
REPEAT_BACK = 3
# LE CALENDRIER NE COUPE PAS UNE HISTOIRE (2026-12-12, tour 8 ter ; les deux
# testeurs : « an 9, sem. 50 à 52 : 14 morts » puis « an 10, sem. 1 à 3 : 12
# morts » pour un meme hiver, la nouvelle disant « 26 morts, en 6 fois » ; la
# ligne « Le printemps commence à l'équateur » de la semaine 1 etait entre
# les deux). Une ligne du calendrier (genre "saison") ne separe pas deux
# lignes d'un meme groupe si elles se suivent a CALENDAR_GAP semaines au plus
# (le meme hiver) ; deux famines d'hivers differents restent deux lignes.
CALENDAR_KINDS = ("saison",)
CALENDAR_GAP = 2
# UN GROUPE EST UN MEME MOMENT, FILTRE OU PAS (2026-12-13, le testeur de la
# 0.36.0 : au Journal filtre « Survie », les lignes du calendrier n'y sont
# pas ; rien ne separait deux hivers, et toutes les famines d'une bande
# tombaient en une ligne « an 5 sem. 48 à an 7 sem. 6 · 21 fois : Famine :
# 31 morts » ; on ne lisait plus combien etaient morts CET hiver). Une ligne
# ne rejoint un groupe que si elle tombe a REPEAT_GAP semaines au plus de
# lui (une famine qui marque une pause dans le meme hiver) ; un autre hiver
# fait une autre ligne, que le calendrier soit montre ou non.
REPEAT_GAP = 8


def _week_no(entry) -> int:
    return entry.year * 52 + entry.week


def _close(e, group, gap: int = CALENDAR_GAP) -> bool:
    """La ligne e touche-t-elle le groupe (a `gap` semaines au plus de sa
    premiere ou de sa derniere ligne) ?"""
    t = _week_no(e)
    return min(abs(t - _week_no(group["first"])), abs(t - _week_no(group["entry"]))) <= gap


def group_repeats(rows: list) -> list[dict]:
    """[{entry (la plus recente), first (la plus ancienne), count, text}],
    dans l'ordre des lignes : les lignes qui se repetent (repeat_key) n'en
    font qu'une, qu'elles se suivent ou qu'elles alternent avec d'autres du
    meme genre (REPEAT_BACK), par-dessus une ligne du calendrier si elles
    sont du meme moment (CALENDAR_KINDS, CALENDAR_GAP) ; jamais deux moments
    eloignes (REPEAT_GAP : un autre hiver, une autre ligne)."""
    out: list[dict] = []
    for e in rows:
        key = repeat_key(e)
        kind = getattr(e.kind, "value", e.kind)
        g = None
        i, back, crossed = len(out) - 1, 0, False
        while i >= 0 and back < REPEAT_BACK:
            cand = out[i]
            ckind = getattr(cand["entry"].kind, "value", cand["entry"].kind)
            if ckind in CALENDAR_KINDS and kind not in CALENDAR_KINDS:
                crossed, i = True, i - 1
                continue
            back += 1
            if cand["key"] == key:
                if _close(e, cand, REPEAT_GAP) and (not crossed or _close(e, cand)):
                    g = cand
                break
            if ckind != kind:
                break
            i -= 1
        if g is not None:
            g["texts"].append(e.text)
            g["count"] += 1
            if e.seq < g["first"].seq:
                g["first"] = e
            if e.seq > g["entry"].seq:
                g["entry"] = e
            continue
        out.append({"entry": e, "first": e, "count": 1, "texts": [e.text], "key": key})
    for g in out:
        g["text"] = francais.relire(merged_text(g["texts"]) if g["count"] > 1 else shown_text(g["entry"]))
        del g["texts"], g["key"]
    return out


def log_span(first, last) -> str:
    """Les dates d'un groupe de lignes (group_repeats) : « an 9, semaine 17 »
    quand elles sont toutes de la meme semaine (2026-12-11, tour 8 bis, le
    testeur A : « semaines 17 à 17 »), sinon « an 9, semaines 15 à 17 »,
    ou d'une annee a l'autre."""
    a, b = (first, last) if first.seq < last.seq else (last, first)
    if a.year == b.year and a.week == b.week:
        return f"an {a.year}, semaine {a.week}"
    if a.year == b.year:
        return f"an {a.year}, semaines {a.week} à {b.week}"
    return f"an {a.year} sem. {a.week} à an {b.year} sem. {b.week}"


def season_fr(season) -> str:
    names = {
        Season.PRINTEMPS: "Printemps",
        Season.ETE: "Été",
        Season.AUTOMNE: "Automne",
        Season.HIVER: "Hiver",
    }
    return names.get(season, getattr(season, "value", str(season)))


# LA SAISON, A L'ECRAN (2026-12-08, troisieme tour). La saison avance sur la
# planete (World.seed_season, spread_season) : l'automne et l'hiver partent
# des poles, le printemps et l'ete de l'equateur, et gagnent le reste semaine
# apres semaine ; les deux moities de la planete ont la meme saison (pas
# d'inversion au sud). La barre du haut dit la saison LA OU EST la bande ;
# la ligne du calendrier ("Hiver commence.", sim._week_steps) dit donc, a
# l'ecran, d'ou la saison part (shown_text). Le texte de la simulation ne
# change pas (l'empreinte).
SEASON_THE = {Season.PRINTEMPS: "le printemps", Season.ETE: "l'été", Season.AUTOMNE: "l'automne", Season.HIVER: "l'hiver"}
SEASON_FROM = {Season.PRINTEMPS: "à l'équateur", Season.ETE: "à l'équateur", Season.AUTOMNE: "aux pôles", Season.HIVER: "aux pôles"}
SEASON_TOWARD = {Season.PRINTEMPS: "les pôles", Season.ETE: "les pôles", Season.AUTOMNE: "l'équateur", Season.HIVER: "l'équateur"}
_SEASON_STARTS = {
    f"{season_fr(s)} commence.": f"{SEASON_THE[s][0].upper()}{SEASON_THE[s][1:]} commence {SEASON_FROM[s]} ; il gagne {SEASON_TOWARD[s]} semaine après semaine."
    for s in Season
}


def shown_text(entry) -> str:
    """Le texte d'une ligne du journal tel que l'ecran le dit (le journal,
    les nouvelles) : celui de la simulation, sauf le debut d'une saison au
    calendrier, qui dit d'ou elle part (SEASON_FROM)."""
    if getattr(entry.kind, "value", entry.kind) == "saison":
        return _SEASON_STARTS.get(entry.text, entry.text)
    return entry.text


def terrain_fr(terrain) -> str:
    names = {
        Terrain.PLAINE: "Plaine",
        Terrain.VALLEE: "Vallée",
        Terrain.STEPPE: "Steppe",
        Terrain.FORET: "Forêt",
        Terrain.COLLINE: "Colline",
        Terrain.MONTAGNE: "Montagne",
        Terrain.SOMMET: "Sommet",
        Terrain.EAU: "Eau",
        Terrain.COTE: "Côte",
        Terrain.DESERT: "Désert",
        Terrain.TOUNDRA: "Toundra",
        Terrain.GLACE: "Glace",
        Terrain.MARAIS: "Marais",
        Terrain.JUNGLE: "Jungle",
        Terrain.SAVANE: "Savane",
    }
    return names.get(terrain, terrain.value)
