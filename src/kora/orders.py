"""Ordres du joueur a une bande : ce qu'elle peut faire, et sinon pourquoi.

Chaque action rend "" si elle est possible, sinon la raison (affichee au
survol du bouton de la fiche de bande). Un clan indocile n'obeit plus :
seuls "honorer" et "le chef vient ici" restent possibles (c'est ainsi
qu'on le regagne). Une troupe (villages.py) ne campe pas, ne se scinde
pas, ne fonde rien : elle se bat, rentre au village ou y est rappelee ; son
bouton "camp" RAVAGE les champs d'un village ennemi a sa portee, ou cesse
(ravage.py) ; attack_preview le conseille quand les murs sont trop forts.
N'importe ni pygame ni render.
"""

from __future__ import annotations

from src.kora import ai_war, batiments, battle, chiefs, diplo, francais, ost, places, points, ravage, sites, villages
from src.kora.path import astar, travel_weeks
from src.kora.bands import (
    HOME_CALL,
    campaign_weeks,
    SPLIT_MIN_POP,
    can_split,
    civ_band_cap,
    civ_band_count,
    going_home,
    home_of,
    home_weeks,
    max_bands_of,
    merge_bands,
    merge_mates,
    merge_parts,
    merge_plan,
    merge_words,
    route_of,
    split_band,
    stock_max,
    tribe_band_count,
    unit_word,
    welded_left,
)
from src.kora.peoples import civ_of
from src.kora import troupes
from src.kora import guerre
from src.kora import situations

ACTIONS = ("split", "merge", "next", "chief", "village", "camp", "deposit", "withdraw", "honor", "army")
INDOCILE = "Ce clan n'obéit plus (attachement trop bas)"
GRANARY = "Au village, les vivres sont au grenier"
TROOP_CAMP = "Une troupe ne campe pas"


def obeys(state, band) -> bool:
    return chiefs.obeys(state, band)


def _mates(state, band) -> int:
    """Bandes que Reunir prendrait (proches, meme genre ; bands.merge_plan :
    pas celles qui marchent sur leur propre ordre)."""
    if not merge_mates(state, band) and home_of(state, band, HOME_CALL) is None:
        return 0
    _keep, near, far, _away = merge_plan(state, band)
    return len(near) + len(far)


# Toutes les bandes proches marchent sur leur ordre (bands.on_its_way).
MATES_AWAY = "Les bandes proches sont en marche : elles gardent leur ordre"


def _away_reason(state, band) -> str:
    """POURQUOI REUNIR NE FAIT RIEN, LA VRAIE RAISON (2026-12-21, le testeur :
    « Les bandes proches sont en marche » quand il n'y avait que son village) :
    la bande proche en marche sur son ordre, nommee ("Le clan de Diar est en
    marche : il garde son ordre") ; plusieurs, MATES_AWAY ; aucune, et un
    village plus loin : ou il est, et le geste qui y mene."""
    away = merge_plan(state, band)[3]
    if not away:
        home = home_of(state, band)
        if home is None:
            return "Aucune bande de votre peuple à 5 lieues"
        d = points.lieux(state.world, home, band)
        return f"Aucun clan à 5 lieues ; votre village est à {francais.lieues(d)} : Maj + clic dessus pour y vivre"
    if len(away) != 1:
        return MATES_AWAY
    m = away[0]
    lead = m.leader.name if m.leader is not None else ""
    chief = chiefs.is_chief_band(state, m)
    who = (("La bande " if chief else "Le clan ") + francais.de(lead)) if lead else "La bande proche"
    return f"{who} est en marche : {'elle' if chief or not lead else 'il'} garde son ordre"


HOMEBOUND = "Dissoute, la troupe rentre au village"


def _army_actions(state, band) -> dict[str, str]:
    own = sum(1 for b in state.bands.values() if b.tribe_id == band.tribe_id and b.population > 0)
    out = {
        "split": troupes.detach_block(state, band.id),
        "next": "" if own > 1 else "Une seule bande",
        "chief": chiefs.can_move_chief(state, band.id),
        "village": "Une troupe ne fonde pas de village",
        # Une troupe ne campe pas : ce bouton ravage les champs d'un village
        # ennemi (ravage.py), ou cesse de le faire.
        "camp": "" if band.ravage else ravage.block(state, band),
        "deposit": TROOP_CAMP,
        "withdraw": TROOP_CAMP,
        # Une troupe n'a pas a etre honoree : ce bouton appelle l'ost.
        "honor": ost.call_block(state, band.id),
        "army": troupes.dissolve_block(state, band.id),
    }
    if band.homebound:
        for key in ("split", "merge", "chief", "army", "honor", "camp"):
            out[key] = HOMEBOUND
        return out
    if band.retreating:
        out["merge"] = "La troupe est en repli"
    elif troupes.disband_block(state, band.id) == "" or _mates(state, band):
        out["merge"] = ""
    else:
        out["merge"] = "Aucune troupe ici (au village : rentrer)"
    return out


def band_actions(state, band_id: int) -> dict[str, str]:
    band = state.bands.get(band_id)
    if band is None:
        return {k: "Pas de bande" for k in ACTIONS}
    if battle.in_battle(state, band):
        # En bataille : rien d'autre que le repli (fenetre de la bataille).
        out = {k: "En bataille : ordonnez le repli d'abord" for k in ACTIONS}
        out["next"] = ""
        return out
    if band.kind == "armee":
        return _army_actions(state, band)
    own = sum(1 for b in state.bands.values() if b.tribe_id == band.tribe_id and b.population > 0)
    out: dict[str, str] = {}
    listens = obeys(state, band)
    retreat = f"{francais.maj(unit_word(state, band)[0])} est en repli" if band.retreating else ""
    if not listens:
        out["split"] = INDOCILE
    elif retreat:
        out["split"] = retreat
    elif can_split(state, band_id):
        out["split"] = ""
    else:
        if welded_left(state, band):
            out["split"] = f"Le groupe vient d'être réuni (encore {welded_left(state, band)} sem.)"
        elif band.population < SPLIT_MIN_POP:
            out["split"] = f"Il faut {SPLIT_MIN_POP} personnes"
        else:
            civ = civ_of(state, state.tribes[band.tribe_id])
            out["split"] = (
                f"Votre civilisation est au complet : {civ_band_count(state, civ)}/{civ_band_cap(state, civ)} "
                "bandes et villages (tous ses peuples)"
            )
    if not listens:
        out["merge"] = INDOCILE
    elif going_home(state, band):
        out["merge"] = "Il est déjà en route vers le village"
    else:
        out["merge"] = retreat or ("" if _mates(state, band) else _away_reason(state, band))
    tribe = state.tribes.get(band.tribe_id)
    if tribe is not None and tribe.flags.get("isoles", -1) > state.tick_count and not out["merge"]:
        # Le mal qui court (situations.py) : les malades vivent a part.
        out["merge"] = "Les malades sont isolés : pas de réunion pour l'instant"
    out["next"] = "" if own > 1 else "Une seule bande"
    out["chief"] = chiefs.can_move_chief(state, band_id)
    if not listens:
        out["village"] = INDOCILE
    elif band.village:
        out["village"] = ""
    else:
        out["village"] = villages.found_block(state, band_id)
    if not listens:
        out["army"] = INDOCILE
    elif band.village:
        out["army"] = troupes.army_block(state, band_id)
    else:
        out["army"] = "Seul un village lève des guerriers"
    here = sites.own_site_at(state, band)
    if not listens:
        out["camp"] = out["deposit"] = out["withdraw"] = INDOCILE
    elif band.village:
        out["camp"] = "Le village est fixé"
        out["deposit"] = out["withdraw"] = GRANARY
    else:
        if here is not None and here.kind == "camp":
            out["camp"] = ""
        else:
            out["camp"] = sites.camp_block(state, band_id)
        out["deposit"] = sites.deposit_block(state, band_id, shown=True)
        out["withdraw"] = sites.withdraw_block(state, band_id)
    out["honor"] = chiefs.can_honor(state, band_id)
    return out


def camp_label(state, band_id: int) -> str:
    band = state.bands.get(band_id)
    if band is not None:
        here = sites.own_site_at(state, band)
        if here is not None and here.kind == "camp":
            # La touche C leve aussi le camp (partie_carte : K_c -> "camp").
            return "Lever le camp [C]"
    return "Camper [C]"


def hints(state, band_id: int) -> dict:
    """Ce que fait une action possible (au survol du bouton), quand son nom
    ne suffit pas. LES BOUTONS D'UN CLAN AUSSI (2026-12-08, troisieme tour, le
    testeur : "Reunir" survole ne disait rien, et la reunion d'un clan
    affame a la bande du chef l'a surpris) : Reunir dit QUI vient, et ce que
    deviennent les vivres et les chefs. SANS LE NOM DU BOUTON, ET COURT
    (2026-12-20 : la bulle fait deux lignes au plus ; render_fiche.button_tip
    ecrit le nom devant quand le bouton n'a que son icone) : l'essentiel
    d'abord, les precisions a la fin, qu'elle peut laisser (theme.fit_wrap)."""
    band = state.bands.get(band_id)
    if band is None:
        return {}
    if band.kind == "armee":
        return {
            "honor": f"Les troupes de vos tributaires à {ost.OST_RANGE} lieues rejoignent celle-ci (vous les menez, vous payez leur solde).",
            "split": "Une compagnie part en troupe à part.",
            "next": "Choisir la bande suivante de votre peuple.",
            "army": "Les guerriers rentrent au village et redeviennent des habitants.",
            "camp": "La troupe cesse de ravager : elle reste sur place" if band.ravage else ravage.hint(state, band),
        }
    out = {"merge": merge_hint(state, band)}
    if band.village:
        return out
    word, fem = unit_word(state, band)
    head = francais.maj(word)
    out.update({
        "split": "Deux moitiés, les vivres aussi : menez-en une ailleurs.",
        "next": "Choisir la bande suivante de votre peuple.",
        "chief": "Le chef de la tribu vient mener ce clan (les deux chefs échangent leur place).",
        "honor": chiefs.honor_text(state, band),
        "deposit": f"Laisse ici tout sauf {sites.KEEP_WEEKS} semaines de vivres.",
        "withdraw": f"Reprend les vivres d'ici, autant que la réserve {francais.de_le(word)} peut en garder.",
        "village": "Fonde un village ici : un grand tournant.",
    })
    # LE CONSEIL DIT OU (2026-12-12, tour 8 quater ; le testeur B : le survol
    # de Scinder disait « menez-en une ailleurs » sans dire ou, quand la
    # fiche conseillait « une moitie a chaque repere ») : le geste du plan
    # d'hiver (situations._split_steps), ses reperes sur la carte.
    tip = next(iter(situations.plan_of(state, band)), None)
    if tip is not None and tip.get("kind") == "scinder":
        out["split"] = f"Deux moitiés, les vivres aussi. Le conseil : {tip.get('line') or tip['short']} (les repères sont sur la carte)."
    granary = sites.granary_for(state, band)
    if granary is not None:
        # Pres du village, au grenier (sites.granary_for ; 2026-12-21).
        out["deposit"] = f"Verse au grenier {francais.de(villages.name(granary))} ce qu'{'elle' if fem else 'il'} a de trop pour passer l'hiver ({sites.surplus(state, band, shown=True):.0f} vivres)."
    here = sites.own_site_at(state, band)
    if here is not None and granary is None:
        # QUI MANGE AUSSI LA (2026-12-12, tour 8 quater, le testeur B : apres
        # Deposer, le plus bas de la bande tombait de 40 a 19 ; le clan voisin
        # mangeait aussi au campement, et rien ne le disait) : les vivres
        # deposes se partagent avec les bandes qui s'y tiennent (une bande
        # en marche s'en va : situations.sharers_words).
        mates = [
            b for b in sorted(state.bands.values(), key=lambda b: b.id)
            if b.id != band.id and b.tribe_id == band.tribe_id and b.population > 0 and not b.village
            and b.kind != "armee" and not b.path and sites.own_site_at(state, b) is here
        ]
        if mates:
            who = " et ".join(f"{unit_word(state, b)[0]} {francais.de(b.leader.name)}" if b.leader is not None else "une autre bande" for b in mates[:2])
            if len(mates) > 2:
                who = francais.nombre(len(mates), "autre bande", "autres bandes")
            verb = "mangent" if len(mates) > 1 else "mange"
            place = "au campement" if here.kind == "camp" else "à la cache"
            out["deposit"] += f" {who[:1].upper()}{who[1:]} y {verb} aussi : ce qui est {place} se partage."
    if here is not None and here.kind == "camp":
        out["camp"] = f"{head} reprend les vivres du campement, autant qu'{'elle' if fem else 'il'} peut en garder."
    else:
        out["camp"] = f"Un campement garde vos vivres quand {word} part (Déposer, Reprendre)."
    return out


def join_lines(state, band, target) -> list[str]:
    """MAJ TENU, LA SOURIS SUR UNE DE VOS BANDES : ce que fera Maj + clic, en
    trois lignes (2026-12-21, le deuxieme testeur : un clan envoye vivre au
    village sans un mot sur le grenier, 55 personnes perdues ; Reunir et la
    carte le disaient). La marche, les bouches, et au village ce qui manquera
    avant la recolte (_village_low : le meme texte partout) ; [] : ce n'est pas
    ce geste-la."""
    if band is None or target is None or band.id == target.id or band.tribe_id != target.tribe_id or band.village or band.population <= 0:
        return []
    if band.homebound:
        return [HOMEBOUND]
    if not obeys(state, band):
        return [INDOCILE]
    weeks = home_weeks(state, band, target)
    if weeks is None:
        return ["Aucun chemin n'y mène d'ici"]
    walk = f"{francais.nombre(weeks, 'semaine')} de marche"
    if not target.village:
        head = f"Maj + clic : rejoindre {francais.maj(unit_word(state, target)[0]).lower()}"
        if target.leader is not None:
            head += f" {francais.de(target.leader.name)}"
        return [head, f"{walk} · {band.population} et {target.population} personnes"]
    site = places.site_of(state, target)
    after = target.population + band.population
    if band.kind == "armee":
        return [f"Maj + clic : aller à {places.name(site)}", walk]
    lack = after - batiments.housing(site)
    rows = [f"Maj + clic : vivre à {places.name(site)}", f"{walk} · {target.population} → {after} habitants"]
    if lack > 0:
        rows[1] += f" · il manquera {francais.nombre(lack, 'toit')}"
    return rows + [francais.maj(_village_low(state, target, [band]))]


def _home_hint(state, band, home) -> str:
    """Reunir pres du village : y vivre (bands.home_of) ; ce que cela change :
    la marche, les habitants, les toits qui manqueront."""
    site = places.site_of(state, home)
    weeks = home_weeks(state, band, home)
    if weeks is None:
        return "Aucun chemin ne mène au village d'ici."
    after = home.population + band.population
    lack = after - batiments.housing(site)
    said = f"Il va vivre à {places.name(site)} : {francais.nombre(weeks, 'semaine')} de marche, {home.population} → {after} habitants"
    said += f" ; {_village_low(state, home, [band])}"
    return said + (f" ; il manquera {francais.nombre(lack, 'toit')}." if lack > 0 else ".")


def _village_low(state, home, guests) -> str:
    """ "avant la récolte, il manquera 6 sem. de vivres" : le grenier du
    village une fois ces clans arrives (villages.low_with)."""
    return "avant la récolte, " + villages.weeks_left(villages.low_with(state, places.site_of(state, home), home, guests))


def merge_hint(state, band) -> str:
    """Reunir [F], au survol : QUI REJOINT QUI, avec les memes mots que la
    nouvelle qui suivra (bands.merge_words ; vu en jouant le 2026-12-08 :
    "la bande d'Ilta rejoint celle-ci" au survol, puis "Le clan de Diar
    rejoint la bande d'Ilta" au journal), les vivres ensemble, et qui vient
    a pied (bands.merge_plan : les memes bandes que merge_bands)."""
    if not merge_mates(state, band) and home_of(state, band, HOME_CALL) is None:
        return ""
    keep, near, far, away = merge_plan(state, band)
    if keep.village and far == [band]:
        return _home_hint(state, band, keep)

    def who(b) -> str:
        lead = b.leader.name if b.leader is not None else ""
        what = "la bande" if chiefs.is_chief_band(state, b) else "le clan"
        return f"{what} {francais.de(lead)}" if lead else what

    parts = []
    if near:
        group = [keep, *near]
        people = sum(b.population for b in group)
        food = sum(b.stock for b in group)
        tribe = state.tribes.get(keep.tribe_id)
        chief = next((b for b in group if tribe is not None and b.id == tribe.chief_band), None)
        lead = chief.leader if chief is not None else keep.leader
        words = merge_words(keep, merge_parts(state, group), lead, chief is not None)
        if words is not None:
            joiners, verb, head, elders, become = words
            parts.append(f"{joiners} {verb} {head} tout de suite ({people} personnes, {food:.0f} vivres ensemble) ; {elders} {become}")
        else:
            n = len(near)
            parts.append(f"{n} bande{'s' if n > 1 else ''} rejoi{'gnent' if n > 1 else 'nt'} celle-ci tout de suite ({people} personnes, {food:.0f} vivres ensemble)")
    if far:
        parts.append(f"{', '.join(who(m) for m in far)} vien{'nent' if len(far) > 1 else 't'} à pied")
    for m in away:
        # QUI RESTE A PART, ET POURQUOI (2026-12-08, tour 5, le testeur : un
        # clan parti pour 5 semaines avale par Reunir, son ordre perdu).
        weeks = len(route_of(state, m))
        when = f", arrivée dans {francais.nombre(weeks, 'semaine')}" if weeks else ""
        il = "elle" if chiefs.is_chief_band(state, m) else "il"
        parts.append(f"{who(m)} reste à part : en marche, {il} garde son ordre{when}")
    if not parts:
        return ""
    if keep.village and near + far:
        parts.append(_village_low(state, keep, near + far))
    return francais.maj(" ; ".join(parts)) + "."


def labels(state, band_id: int) -> dict:
    """Libelles qui changent selon la bande (village, troupe, campement)."""
    band = state.bands.get(band_id)
    out = {"camp": camp_label(state, band_id)}
    if band is not None and band.village:
        out["split"] = "Former bande"
        out["village"] = "Gérer [V]"
        out["army"] = "Lever [L]"
    elif band is not None and band.kind == "armee":
        out["split"] = "Détacher [S]"
        at_home = troupes.disband_block(state, band_id) == "" and not _mates(state, band)
        out["merge"] = "Rentrer [F]" if at_home else "Réunir [F]"
        out["army"] = "Dissoudre [L]"
        out["honor"] = "Ost [H]"
        out["camp"] = "Cesser [C]" if band.ravage else "Ravager [C]"
    return out


def perform(state, band_id: int, key: str):
    """Execute l'action ; rend (bande a selectionner, message ou "")."""
    if key == "leave":
        # Quitter le village (ecran du village), a confirmer dans l'app.
        band = state.bands.get(band_id)
        reason = villages.leave_block(state, band_id)
        if not reason and not obeys(state, band):
            reason = INDOCILE
    else:
        reason = band_actions(state, band_id).get(key, "?")
    if reason:
        return band_id, reason
    band = state.bands[band_id]

    if key == "split":
        if band.kind == "armee":
            part = troupes.detach(state, band_id)
            return (part.id if part is not None else band_id), ""
        nid = split_band(state, band_id)
        return (nid if nid is not None else band_id), ""
    if key == "merge":
        if band.kind == "armee" and troupes.disband_block(state, band_id) == "" and not _mates(state, band):
            site = troupes.village_near(state, band)
            troupes.disband(state, band_id)
            home = places.band_of(state, site) if site is not None else None
            return (home.id if home is not None else band_id), ""
        merge_bands(state, band_id)
        return band_id, ""
    if key == "chief":
        chiefs.move_chief(state, band_id)
        return band_id, ""
    if key == "camp" and band.kind == "armee":
        return band_id, ravage.toggle(state, band)
    if key == "camp":
        here = sites.own_site_at(state, band)
        if here is not None and here.kind == "camp":
            back = min(here.store, max(0.0, stock_max(band, state) - band.stock))
            band.stock += back
            sites.abandon(state, here.id, band, back)
            return band_id, ""
        sites.make_camp(state, band_id)
        return band_id, ""
    if key == "deposit":
        sites.deposit(state, band_id)
        return band_id, ""
    if key == "withdraw":
        sites.withdraw(state, band_id)
        return band_id, ""
    if key == "honor":
        if band.kind == "armee":
            n = ost.call(state, band_id)
            return band_id, "" if n else "Personne ne vient"
        chiefs.honor(state, band_id)
        return band_id, ""
    if key == "village":
        # Le village se gere dans son ecran (app) ; ici, fonder sans serment
        # (IA, tests : la fenetre de fondation passe par villages.found).
        if not band.village:
            villages.found(state, band_id)
        return band_id, ""
    if key == "army":
        if band.kind == "armee":
            site = troupes.village_near(state, band)
            troupes.dissolve(state, band_id)
            home = places.band_of(state, site) if site is not None and band_id not in state.bands else None
            return (home.id if home is not None else band_id), ""
        army = troupes.raise_army(state, band_id)
        return (army.id if army is not None else band_id), ""
    if key == "leave":
        villages.leave(state, band_id)
        return band_id, ""
    return band_id, ""


# --- avant l'attaque : le rapport de force (le survol d'un etranger) --------------------
# Une de vos bandes choisie, la souris sur une bande etrangere : ce que
# donnerait l'attaque (le clic droit), compte comme l'IA le compte
# (ai_war.odds_at), et ce qui l'empeche ou la rend risquee.


def _fmt(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def attack_preview(state, band_id: int, prey_id: int) -> dict | None:
    """{"title", "ratio", "word", "rows": [(texte, sorte)], "blocked"} ; sorte :
    "bon", "mauvais", "note", "alerte". None si ce n'est pas une attaque."""
    band, prey = state.bands.get(band_id), state.bands.get(prey_id)
    if band is None or prey is None or prey.population <= 0 or band.tribe_id == prey.tribe_id:
        return None
    me, them = band.tribe_id, prey.tribe_id
    tribe = state.tribes.get(them)
    who = tribe.name if tribe is not None else "?"
    what = places.name(places.site_of(state, prey)) if prey.village and places.site_of(state, prey) else (
        "leur troupe" if prey.kind == "armee" else "leur clan"
    )
    out = {"title": f"Attaquer les {who} ({what}) : clic droit", "rows": [], "blocked": ""}
    # Ce qui l'empeche (comme l'ordre de marche : commands._march).
    if not chiefs.obeys(state, band):
        out["blocked"] = INDOCILE
    elif band.village:
        out["blocked"] = "Un village ne bouge pas : formez une bande [S] pour attaquer"
    elif band.homebound:
        out["blocked"] = HOMEBOUND
    elif guerre.attack_block(state, me, them):
        # La regle de la bataille (battle._will_fight) : un motif ne suffit pas.
        out["blocked"] = guerre.attack_block(state, me, them)
    ratio, word = ai_war.odds_at(state, band, prey)
    out["ratio"], out["word"] = ratio, word
    rows = out["rows"]
    tone = "bon" if ratio >= 1.3 else "mauvais" if ratio < 0.85 else "alerte"
    rows.append((f"Rapport de force : {_fmt(ratio)} contre 1, {word}", tone))
    helpers = ai_war.helpers_at(state, [band], prey.position, them)
    mine = round(battle.fighters_now(band, True) + sum(battle.fighters_now(b, True) for b in helpers))
    rows.append((f"Vos combattants : {mine}" + (f" (dont {len(helpers)} bande{'s' if len(helpers) > 1 else ''} en renfort près d'eux)" if helpers else ""), "note"))
    guards = battle.helpers_of(state, prey, me)
    theirs = round(battle.fighters_now(prey, False) + sum(battle.fighters_now(b, False) for b in guards))
    rows.append((f"Les leurs : {theirs}" + (f" (dont {len(guards)} bande{'s' if len(guards) > 1 else ''} en renfort)" if guards else ""), "note"))
    cover = battle.cover_parts(state, prey, prey.position, me)
    if cover:
        rows.append(("Leur abri : " + " · ".join(f"{label} x{_fmt(m)}" for label, m in cover), "note"))
    m_me, _p = battle.start_morale(state, band, attacker=True, h=prey.position, spot=prey)
    m_them, _p2 = battle.start_morale(state, prey, attacker=False, h=prey.position)
    rows.append((f"Moral : le vôtre {m_me:.0f}, le leur {m_them:.0f}", "note"))
    # Le trajet et les vivres.
    water = bool(state.tribes[me].cabotage) if me in state.tribes else False
    path = astar(state.world, band.position, prey.position, max_nodes=4000, water_ok=water, costs=ai_war.costs_of(state, me))
    food = campaign_weeks(state, band)
    if path is None:
        rows.append(("Pas de chemin connu jusqu'à eux", "alerte"))
    else:
        weeks = travel_weeks(state.world, band.position, path, water_ok=water, costs=ai_war.costs_of(state, me))
        text = f"Trajet : environ {weeks} sem."
        if band.kind == "armee":
            back = troupes.weeks_home(state, band, prey.position)
            stock = f"{food:.0f} sem." if food >= 1 else "moins d'une semaine"
            text += f" ; vivres : {stock} ; retour au village : environ {back} sem."
            rows.append((text, "alerte" if food < weeks + back else "note"))
            if food < weeks + back:
                rows.append(("Vos vivres ne tiendront pas l'aller et le retour : la troupe aura faim", "mauvais"))
        else:
            rows.append((text, "note"))
    if prey.kind != "armee" and not prey.village:
        rows.append(("Un clan peut fuir avant votre arrivée", "note"))
    if prey.village and band.kind == "armee" and ratio < 1.3:
        rows.append((f"Ses murs sont trop forts ? Postez la troupe dans ses champs (à {ravage.RANGE} lieues) et ravagez-les [C] : la récolte brûle, votre avantage monte", "note"))
    if not out["blocked"] and diplo.peace_pact(state, me, them):
        rows.append(("Un pacte vous lie : attaquer serait une trahison (prestige -10)", "mauvais"))
    return out
