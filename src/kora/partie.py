"""LA PARTIE A L'ECRAN : la classe Play (une partie qu'on joue, seul ou a
plusieurs) et la fenetre des reglages.

Play garde l'etat de l'ecran (camera, selection, panneaux, fenetres,
nouvelles) et a une methode par chose a faire. Ses methodes vivent en trois
endroits, selon ce qu'elles touchent :
  partie.py         le coeur : Play.issue (TOUT ordre au jeu passe par la :
                    commands.py ; en reseau il part a l'hote), persist (la
                    sauvegarde : Play.save_path, toutes les 8 semaines ; en
                    reseau, l'hote seul ; en morceaux entre deux semaines,
                    ecrite par un fil a part : l'image ne se fige pas),
                    toast, show_place, la boucle
                    (Play.run, 60 images par seconde), _on_event (un
                    evenement), _frame (une image : le temps ou l'hote, les
                    nouvelles, le survol, le dessin) ;
  partie_carte.py   la carte, la souris, le clavier (MapInput) ;
  partie_ecrans.py  les grands ecrans et les panneaux (ScreenClicks).
Une touche ou un clic nouveau = une methode de Play, dans celui des trois
qui lui ressemble. Settings : les reglages (volume de la musique), communs
au menu de demarrage et a la partie (reglages.json).
"""

from __future__ import annotations

import gc
import time

import pygame

from src.kora.cadence import Cadence

from src.kora import bands as _bands
from src.kora import (
    fenetres,
    glisse,
    tutoriel,
    commands,
    events,
    globe_gpu,
    learning,
    music,
    objectifs,
    partie_carte,
    partie_ecrans,
    render_decisions,
    render_menu,
    render_panels,
    render_tech,
    render_treasury,
    render_tutoriel,
    render_village,
    screens,
    situations,
    tech,
    theme,
)
from src.kora.clock import WEEKS_PER_SECOND, pace_shown, pace_text
from src.kora.gamestate import hold_screen, human_dead, log_of
from src.kora.globe import pixel_to_hex_globe, view_params
from src.kora.layout import (
    band_card_hit,
    card_covers,
    HUD_HEIGHT,
    hud_hit,
    MAP_MODES,
    menu_hit,
    pan,
    pawn_rect,
    people_top_at,
    side_hit,
    TREE_ZOOM_STEP,
    zoom_at,
)
from src.kora.log import FILTER_ALL, SEASON_THE, LogKind, repeat_key, repeat_text, shown_text
from src.kora.render import STOP_FLASH, band_place_fr, band_who_fr, shown_inspect
from src.kora.persist import (
    SaveWriter,
    default_save_path,
    load_prefs,
    multi_save_path,
    new_save_path,
    save_game,
    save_prefs,
    save_text,
    save_text_steps,
    write_error,
)
from src.kora.render_situations import window_hit
from src.kora.render_village import found_hit
from src.kora.sim import TickRunner, fight_at, hex_inspect
from src.kora.world import hex_distance_wrapped


TOAST_LIFE = 4.0
# Le temps d'arrivee d'une nouvelle (Renderer.draw_toasts : elle glisse 0,25 s) :
# en pause aussi, elle le finit.
TOAST_SETTLE = 0.3
# La nouvelle d'un savoir fini quand rien d'autre n'est a l'etude
# (Play._research_news) : elle reste plus longtemps, et se clique (l'arbre).
RESEARCH_TOAST_LIFE = 12.0
# Apres un ordre de marche, la bulle du lieu attend que la souris ait bouge
# de tant de pixels (2026-12-11, tour 8 bis : MapInput.click_map).
HOVER_QUIET_PX = 6
# UNE CARTE OUVERTE SEULE SOUS UNE SOURIS IMMOBILE (2026-12-12, tour 8 ter ;
# avant, 1,5 s seulement : les deux testeurs, 1 a 2 s puis 25 a 30 s apres,
# un clic sans bouger l'a remise « Plus tard ») : tant que la souris n'a pas
# bouge de plus de HOVER_QUIET_PX pixels depuis l'ouverture (ui["event_still"]),
# rien ne s'allume sous elle et un clic ne la touche pas (Play._on_event) ;
# une nouvelle dit de bouger la souris. Juge sur la position, jamais sur un
# evenement de mouvement (un mouvement de distance nulle ne la leve pas).
STILL_CARD_NOTE = "La carte s'est ouverte sous la souris : bougez-la un peu pour choisir."
MAX_TOASTS = 4
# Le debut de la nouvelle du risque de disette (situations._risks : "Risque :
# la disette. ...") : Play._live_news la tient a jour.
DISETTE_NEWS = situations.DISETTE_HEAD
# Avant le tour 7 (2026-12-10) : la nouvelle de la disette commencait ainsi.
OLD_DISETTE_NEWS = "Risque : la disette."
# LES NOUVELLES QUI DISENT UN ETAT (2026-12-08, cinquieme tour, le testeur :
# "À décider : Le grand troupeau" encore la apres la decision ; "Risque : la
# disette" a cote de "La crise est surmontée ... Tout redevient comme
# avant") : elles partent, ou se mettent a jour, des que l'etat change, a
# chaque image, en pause aussi (Play._news_truth ; news_live dit laquelle).
DECIDE_NEWS = "À décider : "
# LA DERNIERE SEMAINE D'UNE CARTE (Play._week_done ; 2026-12-08, cinquieme
# tour, en jouant : une carte vue, le temps relance, et deux secondes plus tard
# a la vitesse 3, seize semaines etaient passees : "Décidé d'office"). Avant la
# semaine ou elle se deciderait seule, le temps s'arrete une fois pour elle.
LAST_WEEK_NEWS = "Dernière semaine pour décider : "
RISK_NEWS = "Risque : "
CRISIS_OVER = "La crise est surmontée : "
CRISIS_OVER_TAIL = " est derrière vous"
BASE_NEWS = "Vos nombres attendent leur base"


def news_live(text: str):
    """Ce qu'une nouvelle du journal dit d'un etat qui dure (Play._news_truth),
    ou None (un evenement : il reste ce qu'il est)."""
    if text.startswith(DISETTE_NEWS) or text.startswith(OLD_DISETTE_NEWS):
        return "disette"
    for head, kind in ((RISK_NEWS, "risque"), (DECIDE_NEWS, "decider"), (LAST_WEEK_NEWS, "decider"), (CRISIS_OVER, "fin"), (BASE_NEWS, "base")):
        if text.startswith(head):
            return kind
    return None
# Au plus une sauvegarde automatique toutes ces secondes reelles.
AUTOSAVE_SECONDS = 30.0
# LE PLAN D'HIVER DU PEUPLE SE FAIT EN MORCEAUX (2026-12-09, tour 6 : 125 a
# 180 ms d'un coup, des images figees en pause apres un ordre et chaque mois
# a la vitesse 5) : par image (Play._plan_frame), ce qui reste sous
# PLAN_FRAME_TARGET apres le dessin (comme le temps : sim.TickRunner), entre
# PLAN_BUDGET_MIN et PLAN_BUDGET_MAX. Un morceau coute 6 ms au plus (la
# prevision : bands.FORECAST_SLICE ; un bout de chemin : path.astar_steps) ;
# en pause apres un ordre, le plan (100 a 180 ms) est pret en un quart de
# seconde, sans qu'une image depasse les 17 ms d'une image a 60 par seconde.
# UNE IMAGE DEJA LONGUE NE FAIT RIEN (2026-12-10 ; l'essai du joueur, un
# glisser de la carte en pause sur une machine chargee : le dessin seul 30 ms,
# un morceau de plus la passait au-dessus des 33 ms) : si le dessin a deja
# pris PLAN_REST_AFTER (33 ms moins un morceau), le plan attend l'image
# suivante, PLAN_REST_MAX images de suite au plus (sur une machine lente, il
# avance quand meme). En pause, un plan qui tarde ainsi plus de PLAN_STALE_S
# se tait (situations.hide_old_plan) : l'ancien conseil n'est plus faux a
# l'ecran, il n'y est plus, jusqu'au nouveau.
PLAN_FRAME_TARGET = 0.0155
PLAN_BUDGET_MIN = 0.003
PLAN_BUDGET_MAX = 0.012
PLAN_REST_AFTER = 0.027
PLAN_REST_MAX = 5
PLAN_STALE_S = 0.4
# LE JOUEUR TIENT LE TEMPS (2026-12-20, il a joue la 0.36.1 : « au final la
# pause par event c'est juste frustrant mieux vaux que les joueur quand ca va
# vite font la pause par eux meme ») : RIEN N'ARRETE LE TEMPS A SA PLACE, sauf
# s'il l'a demande. Ni une carte a decider (son arrivee, sa derniere semaine,
# trop de cartes), ni la faim, ni rien a l'etude, ni un grand ecran, une carte
# ou une fenetre ouverts ; et une carte ne s'ouvre jamais seule : a son
# echeance, le choix d'office se fait et le Journal le dit. Ce qui arrete
# encore le temps : lui (Espace, le bouton), une partie qu'on ouvre (app), le
# menu (Echap), et le tutoriel apres « Le temps » (une etape a lire).
# LES ARRETS QU'IL PEUT DEMANDER (Settings, la fenetre des Reglages ;
# reglages.json : PAUSE_PREFS), NON PAR DEFAUT (PAUSE_DEFAULT) : du 2026-12-08
# au 2026-12-13, ils etaient a oui ; ce que disent les notes plus bas (la
# garde, le cadre, les arrets groupes, la faim, la derniere semaine) vaut pour
# qui en remet un a oui. Jamais pour un combat (2026-11) ; en multijoueur,
# jamais : la pause y arrete tout le monde (l'hote tient le temps).
PAUSE_DEFAULT = False
PAUSE_PREFS = {"decision": "pause_decision", "famine": "pause_famine", "ecran": "pause_ecran", "recherche": "pause_recherche"}
# Dans reglages.json, a cote d'eux : ces arrets ont ete CHOISIS depuis qu'ils
# sont a non par defaut. Sans lui, un « oui » ecrit par une version d'avant
# (l'arret enleve, puis remis : son defaut) les aurait gardes malgre lui.
PAUSE_ASKED = "arrets_demandes"
# LA RECHERCHE QUI ATTEND ARRETE LE TEMPS (2026-12-12, tour 8 ter ; le testeur
# B : rien a l'etude un an entier, l'an 2 puis l'an 5, avec l'alerte de la
# colonne, le bouton de la barre et la nouvelle : a la vitesse 5, un an passe
# en cinq secondes, les yeux sur la carte). Chaque semaine sans savoir a
# l'etude est perdue (objectifs : « se perd ») et lui seul peut choisir : une
# decision qui attend le joueur, comme une carte. Rien a l'etude, la semaine
# ou s'ouvre un nouveau choix : un savoir s'acheve (ou s'arrete) sans suivant
# (_research_news), ou un savoir devient possible (_learnable_news ; joue :
# la partie de B chargee a l'an 6 sans etude, « Un savoir est à votre
# portée » ne disait qu'une nouvelle, la meme famille). Le temps s'arrete
# (« Pause : recherche ») ; un autre arret la meme semaine : elle vient apres
# lui (_pause_reason). Le clic sur l'etiquette ouvre l'arbre ; un savoir
# choisi, le temps reprend (l'arbre ouvert : en le fermant). Une fois par
# nouveau choix (laisse sans etude, il ne revient qu'au choix suivant) ; son
# reglage : « Rien à l'étude ». Play._week_pauses.
# UN GRAND ECRAN QUI CACHE LA CARTE ARRETE LE TEMPS (2026-12-11, tour 8 ; le
# testeur B : l'arbre des Savoirs ouvert a la vitesse 5, plus d'un an a passe
# pendant qu'il choisissait). L'arbre des savoirs et les grands ecrans
# (screens.SCREENS : le village, le commerce, le tresor, le pays, les
# guerres, les decisions) couvrent 93 % de la carte a 1536 x 864 ; Tribu,
# Peuples et le Journal (6 a 21 %) la laissent voir et ne l'arretent pas. En
# solo, le temps qui tournait s'arrete a l'ouverture (Play._screen_pause) et
# reprend a la fermeture ; une pause du joueur reste une pause, et celui qui
# relance le temps l'ecran ouvert (Espace, une vitesse, l'etiquette) le garde.
# Son reglage : « Un grand écran est ouvert » (PAUSE_PREFS "ecran"), qui vaut
# aussi pour lire une carte, une crise, fonder un village (Play.reading_stops).
# Le mot de l'etiquette : le nom de l'onglet (« Pause : savoirs »).
SCREEN_WORDS = {
    "savoirs": "savoirs", "village": "village", "commerce": "commerce", "tresor": "trésor",
    "pays": "pays", "guerres": "guerres", "decisions": "décisions",
}
# Ce que dit l'etiquette de la pause, dans la barre (Renderer._draw_pause_tag) :
# UN MOT par cause (2026-12-09, le joueur : "pas de paves d'information, un
# visuel et une UI clairs" ; le detail va dans sa bulle), deux causes a la
# fois jointes par " + " ("Pause : décision + famine" : Play._pause_reason).
# Le tutoriel arrete le temps sans cause a dire (tutoriel._hold_time) : une
# pause comme celle du joueur ; sa fiche dit ce qu'il y a a lire.
PAUSE_WHY = {"decision": "décision", "famine": "faim", "recherche": "recherche"}
# LA FAIM ARRETE LE TEMPS QUAND IL EST ENCORE TEMPS (2026-12-10, tour 7 ; le
# testeur : la pause « une famine commence » venait quand plus rien n'etait
# faisable, la bande deja mourante). Le temps s'arrete seul pour ce qui attend
# le joueur : la semaine ou LA FAIM QUI VA TUER s'annonce (objectifs.
# hunger_alarm : la regle de la pastille rouge de la fiche, de l'alerte de la
# colonne, de la pastille du jeton et de la barre du haut ; des morts prevues
# bientot, ou la faim qui tue deja), QU'UN GESTE LA SAUVE OU NON (2026-12-12,
# tour 8 quater ; le testeur de non-regression, partie_an6 : en 0.35.0 une
# faim « aucun geste sûr » arretait le temps a son annonce ; depuis le tour 8,
# seulement avec un geste du plan d'hiver, et 65 morts sont venus a la vitesse
# 5 sans un arret) : la bulle dit le geste (situations.plan_of : Reunir, une
# terre, Scinder, un savoir, un campement ; « gardez-la ici », le geste des
# autres, ne compte pas), sinon les morts a venir ; pour un village, rationner
# ou acheter du grain (objectifs.village_tips), sans quoi sa disette se dit
# autrement. UNE FOIS PAR FAIM :
# avertie, elle ne l'arrete plus tant que sa faim dure ; UNE FAIM QUI REVIENT
# EST UNE NOUVELLE FAIM (2026-12-12, tour 8 ter ; le testeur B, une partie
# neuve : la bande d'Ilta avertie l'ete de l'an 5, sauvee d'un Scinder, puis
# de nouveau « −2 au printemps » 22 semaines plus tard avec un geste a une
# semaine, et la vitesse 5 a file douze semaines jusqu'a la reserve vide ;
# l'avertissement ne se levait qu'apres un hiver puis un ete ou elle mange,
# ou un an) : la semaine montree ou son alarme n'est plus, l'avertissement se
# leve (HUNGER_GONE_WEEKS) ; toujours menacee (ou il n'y a pas d'hiver, un
# manque de toute l'annee), un an apres (HUNGER_REARM_WEEKS). Puis l'arret
# quand les morts commencent (geste ou non), et la nouvelle des morts au
# journal (sim : « Famine : ... »). Les troupes : jamais (leur
# faim se dit sur leur fiche). Play._hunger_warning.
HUNGER_REARM_WEEKS = 52
# Les semaines montrees sans alarme qui levent l'avertissement : une (la
# premiere semaine ou la colonne ne dit plus la faim, l'avertissement n'est
# plus ; quand l'alerte revient, le temps s'arrete de nouveau).
HUNGER_GONE_WEEKS = 1
# DES MORTS PREVUES, PAS UNE GENE (2026-12-11, tour 8 ; le testeur A : le temps
# s'arretait pour un clan « à la limite » qui, d'apres ses propres chiffres,
# ne perdait personne : « au plus bas 24 vivres ») : l'avertissement n'arrete
# le temps que si la prevision compte des morts (bands.provisions "dead"), ou
# si la faim tue deja (_hunger_rank).
# QUAND LES MORTS COMMENCENT (2026-12-11, tour 8 ; le testeur A : averti l'ete,
# il a relance d'un Espace, puis 30 morts sans un arret de plus) : une bande
# avertie dont la faim se met a tuer arrete le temps UNE fois de plus dans
# l'hiver (« la faim tue »). 2026-12-11, tour 8 bis (le testeur A, deux
# parties sur deux : 16 morts puis 7, sans un arret) : qu'un geste la sauve
# encore ou non (le plan d'hiver n'en avait plus quand les morts
# commencaient : 49 et 31 morts prevus dans les mesures), et meme jamais
# avertie ; la bulle dit le geste, sinon les morts a venir. Les bandes dont
# les morts viennent dans GROUP_LEFT semaines sont dites avec elle.
# Play._hunger_warning.
# UNE FAIM QUI S'AGGRAVE SE DIT DE NOUVEAU (2026-12-11, tour 8 bis ; la partie
# jouee, sa_partie : la bande d'Ilta avertie l'ete a « −3 au printemps », puis
# rien jusqu'a « −35 cette semaine », une semaine avant les morts) : une bande
# avertie dont les morts prevues ont au moins double, et d'au moins
# HUNGER_WORSE_MIN, arrete le temps une fois de plus, si un geste la sauve
# encore (sinon, l'arret des morts). L'avertissement garde les morts qu'il a
# dites ("dead").
HUNGER_WORSE_MIN = 5
# LES PREMIERS MORTS DE CHAQUE BANDE ARRETENT LE TEMPS, UNE FOIS PAR FAIM
# (2026-12-12, le testeur de non-regression 2, partie_an6 : le clan de Nearsen,
# nomme a l'arret de la faim d'un autre clan quatre semaines avant ses morts,
# a perdu 9 personnes en quatre semaines sans un arret ; les Reglages
# promettent « les premiers morts »). La cause : depuis le tour 8 bis, une
# bande dont les morts venaient dans GROUP_LEFT semaines (quatre) etait
# « dite » par l'arret du moment (le sien a l'annonce, celui d'une autre
# bande, celui d'une carte), et cet arret valait celui de ses morts. Ce qui
# reste du regroupement (pas deux arrets a une semaine d'ecart) : un arret
# nomme les bandes dont les morts viennent la semaine d'apres, et leurs
# premiers morts, cette semaine-la, sont deja dits ; tant de semaines entre
# l'arret qui l'a nommee (Play.hunger_warned « told ») et ses premiers morts.
# Plus loin, ses morts arretent le temps quand ils commencent.
HUNGER_TOLD_BEFORE = 1
# LES ARRETS SE REGROUPENT (2026-12-11, tour 8 ; le testeur A : trois arrets en
# douze semaines, « à la vitesse 5, on ne joue jamais plus de 4 à 8 semaines
# d'affilée ») : apres un arret venu seul, ce qui n'est pas presse attend
# PAUSE_GROUP_WEEKS semaines (une saison), puis vient en UN arret, avec tout ce
# qui a attendu. Pas presse : ce qui, a ce reveil, laissera encore
# GROUP_LEFT semaines au joueur : une carte qui ne sera pas encore a sa
# derniere semaine (celle-ci arrete toujours le temps et l'ouvre). Presse :
# la derniere semaine d'une carte. Un arret qui vient quand meme prend avec
# lui tout ce qui attendait. LA FAIM N'ATTEND PAS (tour 8 bis, le testeur B :
# l'alerte a la semaine 8, l'arret a la semaine 14, retenu ici) : elle arrete
# le temps la semaine ou son alerte vient (Play._hunger_warning).
PAUSE_GROUP_WEEKS = 13
GROUP_LEFT = 4
# LA GARDE : Espace, le bouton de la pause, une vitesse (sa touche ou son
# bouton) juste apres une pause venue seule ne font RIEN pendant tant de
# secondes, tous pareils (2026-12-08, quatrieme tour : le joueur qui
# appuyait au meme moment la defaisait sans l'avoir vue ; 2026-12-09,
# sixieme tour, le testeur : Espace attendait, une vitesse changeait). Elle
# se voit : une barre qui se vide au pied de l'etiquette, la ligne
# "Espace : reprendre" eteinte (Renderer._draw_pause_tag, pause_guard).
RESUME_GUARD = 0.5
# L'arbre peint d'avance (Play._tree_ahead) : tant de secondes le temps arrete
# et la souris posee.
TREE_AHEAD_AFTER = 0.25
# ESPACE SANS UN GESTE DEPUIS L'ARRET NE RELANCE PAS (2026-12-11, tour 8 bis ;
# le testeur B, trois fois sur trois : le temps s'arrete seul pendant qu'il
# lit, il ne le voit pas, et quelques secondes plus tard son Espace, pour
# « arrêter », le RELANCE ; a la vitesse 5, quatre semaines passent et le
# conseil n'est plus sous ses yeux). Espace bascule : son sens depend de ce
# que le joueur CROIT, et rien ne dit qu'il a vu l'arret. Donc, apres un arret
# venu seul (une carte, la faim), tant qu'il n'a rien fait depuis (ni clic, ni
# autre touche, ni la souris sur l'etiquette), Espace ou une vitesse au
# clavier ne relancent pas : ils REDISENT l'arret (le cadre bat de nouveau,
# l'etiquette dit « Espace encore : reprendre ») ; l'appui suivant relance. Un
# vrai geste depuis l'arret rend a Espace son sens. Bouger la souris n'en est
# pas un (la main bouge en regardant le temps tourner) ; un clic en est un (le
# bouton de la pause, une vitesse : on le voit en cliquant). Pas un grand
# ecran (ouvert par lui), ni le tutoriel (2026-12-20 : sa pause est une pause
# simple, ESPACE RELANCE DU PREMIER COUP, comme partout ou rien n'a ete
# demande dans les Reglages). Play.stop_acted, Play._stop_told.
STOP_TOLD = ("decision", "famine", "recherche")
# ... ET L'ARRET QUI DURE A ETE VU (2026-12-12, tour 8 quater ; le testeur de
# non-regression : « Pause : recherche », 40 s plus tard son Espace demandait
# encore un second appui). Le defaut d'origine : Espace une ou deux secondes
# apres l'arret. Le cadre de l'arret bat STOP_FLASH (1,6 s) puis reste
# orange, l'etiquette dit la cause : tant de secondes apres l'arret, il a eu
# le temps de le voir, et Espace reprend son sens (Play.stop_unseen).
STOP_SEEN_S = 5.0
# Les touches du temps (partie_carte.TIME_KEYS : Espace, Pause, les vitesses)
# ne comptent pas pour un geste depuis l'arret (Play.acted).
# La souris posee tant de secondes sur l'etiquette de l'arret : il a lu sa
# bulle (un geste, STOP_TOLD) ; en passant, non.
TAG_READ_S = 0.3
# EN PAUSE, CHOISIR UNE VITESSE RELANCE LE TEMPS A CETTE VITESSE, toujours,
# sa touche (1 a 5) comme son bouton (2026-12-09, le joueur : "si tu cliques
# sur le truc de vitesse ? je dirais oui") ; la garde seule l'en empeche.
# L'autre choix (False) : en pause, une vitesse se choisit sans relancer,
# Espace relance (Play.set_speed ; la bulle de l'etiquette suit).
SPEED_RESUMES = True
# QUI A DEMANDE L'ARRET DES CARTES (PAUSE_PREFS "decision"), UNE CARTE NE SE
# DECIDE JAMAIS D'OFFICE SANS AVOIR ETE OUVERTE (2026-12-09,
# sixieme tour ; le testeur : cinq "Décidé d'office" de cartes jamais
# ouvertes, son Espace relancant une pause venue seule qu'il n'avait pas vue
# venir). Sa derniere semaine arrete le temps (cards_called, cinquieme tour)
# et L'OUVRE (Play._open_unseen ; 2026-12-11, tour 8 : meme deja ouverte une
# fois, remise a « Plus tard » ; une fois, cards_due_shown). Une pause par cause : son arrivee, puis sa derniere semaine,
# jamais une seconde pause pour son arrivee (avant : CARD_SEEN, deux
# secondes de carte montree comptees en cachette, la rearretaient ou non
# selon le moment de l'appui).
# UNE CARTE OUVERTE PENDANT QUE LE TEMPS PASSE (2026-12-20) : sa lecture se
# refait a la fin de chaque semaine (Play._card_reread) ; celle qui cherche des
# marches promises (events.reading_heavy : 30 a 300 ms) se fait en morceaux, et
# au plus une fois toutes ces secondes.
CARD_REREAD_S = 2.0
# Un clic la ou etait montree, il y a moins de tant de secondes, une chose
# qui prenait le clic (une nouvelle, une carte, un panneau, un bouton, un
# repere) ne donne JAMAIS d'ordre sur la carte (Play.ghost_click ; 2026-12-08,
# quatrieme tour : une nouvelle qui s'effacait sous le clic, la bande partait
# pour quatre semaines).
GHOST_CLICK = 0.5
# La souris posee tant de secondes sur un lieu, une bande choisie : ce que
# couterait d'y aller (objectifs.march_chips) se cherche.
HOVER_GO_REST = 0.25


def keep_toasts(toasts: list) -> list:
    """Les MAX_TOASTS dernieres nouvelles ; celle qui appelle a choisir un
    savoir (elle a une action : Play._research_news) reste, meme quand
    d'autres arrivent en rafale (2026-12-08 : le tour d'un evenement en
    amene quatre d'un coup, elle s'en allait apres deux secondes)."""
    if len(toasts) <= MAX_TOASTS:
        return toasts
    held = [t for t in toasts if t.get("action")][-1:]
    rest = [t for t in toasts if not any(t is h for h in held)][len(held) - MAX_TOASTS:]
    kept = held + rest
    return [t for t in toasts if any(t is k for k in kept)]


# Le ramasse-miettes : toutes ces secondes, les objets qui ont dure sont mis
# a part (gc.freeze), apres un petit passage (gc.collect(1)). Sans cela, la
# partie qui grandit (les memoires bornees des cases, le monde) faisait des
# passages complets de 100 a 170 ms (sa partie, an 48, 2026-12-02) ; ainsi
# chaque passage ne voit que ce qui est ne depuis.
GC_SETTLE_SECONDS = 1.0


# La carte d'une partie neuve (layout.MAP_MODES) : Influence.
DEFAULT_MAP_MODE = "zones"


def view_dict(camera_x, camera_y, zoom, selected, globe_yaw=0.0, globe_pitch=0.0, map_mode=DEFAULT_MAP_MODE):
    """La vue gardee dans la sauvegarde (persist : "view") : la camera, la
    bande choisie, la carte choisie (2026-12-04 : revenue du menu titre, la
    partie repassait en Influence)."""
    return {
        "camera_x": camera_x,
        "camera_y": camera_y,
        "zoom": zoom,
        "selected": selected,
        "globe_yaw": globe_yaw,
        "globe_pitch": globe_pitch,
        "map_mode": map_mode,
    }


def fresh_ui() -> dict:
    # found : bande dont on fonde le village (fenetre de fondation) ;
    # village_open : lieu dont l'ecran est ouvert (render_village.py).
    return {
        "era": 0,
        "tribe_pick": None,
        "people_pick": None,
        "people_scroll": 0,
        "people_filter": "tous",
        "demolish_confirm": None,
        "people_drag": None,
        "event_open": None,
        # Situation (crise, conjoncture) dont la fenetre est ouverte (uid).
        "situation_open": None,
        "found": None,
        "found_oath": None,
        "village_open": None,
        "village_pick": None,
        "village_page": "village",
        "trade_open": False,
        "treasury_open": False,
        "trade_partner": None,
        "trade_good": None,
        "trade_sell": True,
        "trade_level": 1,
        "tech_cam": None,
        "tech_tab": "arbre",
        "base_confirm": None,
        "country_open": False,
        "country_tab": "lois",
        "law_confirm": None,
        "levy": "troupe",
        # L'ecran des decisions (render_decisions.py) : ouvert, la decision
        # choisie, le filtre, la cible de chacune.
        "decisions_open": False,
        "dec_pick": None,
        "dec_filter": "toutes",
        "dec_target": {},
        # Multijoueur : cartes deja repondues (la reponse est en route).
        "answered": set(),
    }


def pause_prefs(prefs: dict | None = None) -> dict:
    """Les arrets que le joueur a demandes : {"decision": bool, "famine":
    bool, "ecran": bool, "recherche": bool} (reglages.json, PAUSE_PREFS ; non
    par defaut, PAUSE_DEFAULT : il tient le temps ; ceux d'une version d'avant
    ne comptent pas : PAUSE_ASKED)."""
    prefs = load_prefs() if prefs is None else prefs
    if not prefs.get(PAUSE_ASKED):
        return dict.fromkeys(PAUSE_PREFS, PAUSE_DEFAULT)
    return {kind: bool(prefs.get(key, PAUSE_DEFAULT)) for kind, key in PAUSE_PREFS.items()}


class Settings:
    """La fenetre des Reglages (render_menu.draw_settings) : le volume de la
    musique (curseur, - et +), la couper, l'ecouter ; les arrets du temps
    que le joueur demande (pauses, tous a non par defaut) ; enregistres dans
    reglages.json a chaque changement. Commune au menu de demarrage et au
    menu de la partie (chacune relit le fichier en s'ouvrant)."""

    def __init__(self, director) -> None:
        self.director = director
        self.open = False
        self.drag = False
        self.pauses = pause_prefs()

    def show(self) -> None:
        self.open = True
        self.pauses = pause_prefs()
        # Ouverte sous la souris (le clic sur « Réglages » du menu) : rien ne
        # s'allume ni ne se prend avant qu'elle bouge (fenetres.hold_still ;
        # 2026-12-12, tour 8 quater).
        fenetres.hold_still("settings")

    def toggle_pause(self, kind: str) -> None:
        """Un arret du temps, demande ou non (et enregistre)."""
        self.pauses[kind] = not self.pauses[kind]
        save_prefs(load_prefs() | {PAUSE_PREFS[k]: on for k, on in self.pauses.items()} | {PAUSE_ASKED: True})

    def close(self) -> None:
        self.open = False
        self.drag = False
        self.director.listening = False
        fenetres.release_still("settings")

    def _set(self, volume: float, on: bool | None = None) -> None:
        self.director.set_volume(volume, on)
        save_prefs(load_prefs() | self.director.prefs())

    def handle(self, renderer, event) -> bool:
        """Traite l'evenement si la fenetre est ouverte (True : il est pris)."""
        if not self.open:
            return False
        lay = getattr(renderer, "settings_hits", None) or {}
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close()
        elif event.type == pygame.MOUSEBUTTONDOWN and fenetres.still("settings", event.pos):
            # Ouverte sous la souris immobile : ce clic ne l'a pas visee.
            theme.mouse_note(fenetres.STILL_NOTE, event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and lay:
            hit = render_menu.settings_hit(lay, *event.pos)
            d = self.director
            if hit in ("close", "dehors"):
                self.close()
            elif hit == "minus":
                self._set(round(d.volume - render_menu.VOLUME_STEP, 2))
            elif hit == "plus":
                self._set(round(d.volume + render_menu.VOLUME_STEP, 2))
            elif hit == "toggle":
                self._set(d.volume, not d.on)
            elif hit == "listen" and d.on:
                d.listening = not d.listening
            elif hit in ("pause_decision", "pause_famine", "pause_ecran", "pause_recherche"):
                self.toggle_pause(hit.split("_", 1)[1])
            elif hit == "track":
                self.drag = True
                self._set(render_menu.settings_value(lay, event.pos[0]))
        elif event.type == pygame.MOUSEMOTION and self.drag and lay:
            self.director.set_volume(render_menu.settings_value(lay, event.pos[0]))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.drag:
            self.drag = False
            self._set(self.director.volume)
        return True

    def draw(self, renderer) -> None:
        if self.open:
            d = self.director
            render_menu.draw_settings(renderer, d.volume, d.on, d.listening, self.pauses)


class Play(partie_carte.MapInput, partie_ecrans.ScreenClicks):
    """Une partie, jusqu'au retour au menu ("menu", message) ou au depart
    ("quit", ""). mp : la session multijoueur (session.py), sinon solo.

    L'etat de la partie a l'ecran (camera, selection, panneaux, fenetres)
    est dans self ; une methode par chose a faire (les clics de chaque
    ecran, les ordres) ; run() : la boucle, _on_event : un evenement,
    _frame : une image."""

    def __init__(self, renderer, clock, boot, mp=None, save_path=None, director=None, tuto: bool = False, map_mode: str | None = None) -> None:
        self.renderer, self.clock, self.boot, self.mp = renderer, clock, boot, mp
        # Les bulles retenues sous une souris immobile (theme.hold_tips) sont
        # celles d'une partie : une partie neuve repart sans (app.play les
        # retient de nouveau, still_start).
        theme.hold_tips(None)
        # De meme, ce qui s'etait ouvert sous la souris (fenetres.hold_still).
        fenetres.release_still()
        # 60 images par seconde pour de vrai (cadence.py : pas SDL_Delay).
        self.cadence = Cadence()
        self.frame_t0 = None
        # Le plan d'hiver en train de se faire ((partie, peuple, cle, morceaux) ;
        # _plan_frame).
        self._plan_job = None
        # Les deux moities d'une scission faite sur conseil, et le numero du
        # plan d'alors (MapInput.band_action ; _split_follow).
        self.split_follow = None
        # Les previsions que l'ecran a gardees d'avant pendant une image
        # (bands.SCREEN_FORECASTS) : _plan_frame les refait en morceaux.
        self._forecast_wanted: set = set()
        self._forecast_job = None
        # Ce que couterait d'y aller, en train de se chercher ((partie,
        # morceaux) ; objectifs.march_chips_steps, demande par le survol).
        self._go_job = None
        # La lecture d'une carte, d'avance ((partie, carte, morceaux, memo,
        # moment) ; _card_reading_frame).
        self._card_job = None
        # La carte qui s'ouvrira d'elle-meme des que sa lecture sera faite
        # ((carte, reprendre apres elle) ; _open_unseen, close_event).
        self.card_to_open = None
        # La carte demandee le temps tournant, dont la lecture se fait
        # (read_card_first) ; quand la carte ouverte a ete lue (_card_reread).
        self.card_asked = None
        self.card_read_at = -1.0
        # Les images de suite qui n'ont rien fait (leur dessin etait long).
        self._plan_rests = 0
        # Depuis quand (en pause) le plan du joueur est a refaire.
        self._plan_stale_t = None
        # La musique de guerre (music.py) et la fenetre des reglages.
        self.director = director or music.Director(load_prefs())
        self.settings = Settings(self.director)
        self.screen = self.renderer.screen
        # La taille de l'ecran, relue a chaque image par run() (une fenetre
        # redimensionnee) ; connue des la creation : la camera la lit des la
        # premiere image (camera_step), meme quand un essai appelle _frame.
        self.sw, self.sh = self.screen.get_size()
        self.state, self.selected, self.camera_x, self.camera_y, self.zoom, self.globe_yaw, self.globe_pitch = self.boot
        # La carte choisie : celle que la partie gardait (sa sauvegarde, app.
        # _continue_boot), sinon Influence ; la liste des cartes fermee.
        modes = {key for key, _label in MAP_MODES}
        self.renderer.map_mode = map_mode if map_mode in modes else DEFAULT_MAP_MODE
        self.renderer.mode_menu_open = False
        self.renderer._layer_key = None
        self.dragging = False
        self.drag_button = 0
        self.last_mouse = (0, 0)
        # Les gestes de la camera (partie_carte.MapInput.cam_init : le glisser
        # colle a la souris, le zoom doux vers elle, l'elan, les fleches).
        self.cam_init()
        # La toile des savoirs se deplace a la souris (layout.tech_panel_layout) :
        # on glisse depuis n'importe ou ; sans bouger, un clic choisit le savoir.
        self.tech_drag = 0
        self.tech_press = {"at": (0, 0), "moved": False, "pick": None}
        # Le curseur du budget qu'on glisse (render_treasury), le dernier ordre.
        self.slider_drag = None
        self.slider_sent = None
        # Le clic droit : glisser fait tourner la planete (le gauche aussi,
        # sur la carte, au-dela de partie_carte.CLICK_SLOP pixels) ; un clic sans
        # bouger sur une bande etrangere, avec une de vos bandes choisie,
        # l'attaque (au relachement).
        self.right_press = None
        # Le rapport de force au survol d'un etranger (orders.attack_preview).
        self.preview_cache: dict = {}
        # Le temps en solo : la partie avance par morceaux de pas, l'ecran ne
        # se fige jamais (sim.TickRunner) ; F3 montre ce que fait le moteur.
        self.runner = TickRunner(self.state)
        self.show_engine = False
        self.frame_ms = 0.0
        # les dernieres images (une seconde) : la moyenne et la pire, pour F3 ;
        # frame_gaps : le temps ENTRE deux images (ce que vit le joueur :
        # le calcul, le dessin, l'affichage, l'attente), frame_times : le
        # calcul et le dessin seuls.
        self.frame_times: list[float] = []
        self.frame_gaps: list[float] = []
        self.gc_settled = 0.0
        # La fiche de la case epinglee lue avant un geste de la camera (_frame).
        self._pin_seen = None
        # En multijoueur, seul l'hote sauvegarde (a part : la partie solo reste).
        self.save_path = multi_save_path() if self.mp is not None else (save_path or default_save_path())
        self.last_auto = -1
        # La sauvegarde automatique : toutes les 8 semaines de jeu, mais pas
        # plus d'une fois toutes les AUTOSAVE_SECONDS reelles (2026-11-27 : a la
        # vitesse 5, 80 a 95 ms figees plus d'une fois par seconde).
        self.last_auto_time = time.perf_counter()
        # La sauvegarde en cours (Play.persist : en morceaux, puis un fil a
        # part l'ecrit ; saving : un texte se prepare).
        self.saver = SaveWriter()
        self.saving = False
        # Multijoueur : le message qu'on ecrit (Entree), None sinon.
        self.chat_text = None
        self.menu_open = False
        self.side_panel = None
        self.tech_pick = None
        self.log_filter = FILTER_ALL
        self.log_newest = True
        self.pinned_hex = None
        self.open_fight = None
        self.toasts: list[dict] = []
        self.last_log_seq = log_of(self.state, self.state.viewer).seq
        # Le savoir a l'etude a l'image d'avant (_research_news).
        self.learning_seen = self._learning_now()
        # Un savoir vient de finir, rien a l'etude : l'arret de la recherche
        # attend la fin de la semaine (ou la cause d'avant : PAUSE_PREFS).
        self.research_due = False
        # L'arbre peint d'avance pour cette semaine et ces savoirs, le temps
        # arrete depuis (_tree_ahead).
        self.tree_ahead_key = None
        self.tree_paused_at = None
        self.tree_mouse = None
        self.ui: dict = fresh_ui()
        self.resume_after_event = False
        self.resume_after_found = False
        self.resume_after_situation = False
        # La pause venue seule (_week_done) : (sorte, de quoi) ; les cartes et
        # les famines deja vues (une partie chargee ne s'arrete pas d'emblee ;
        # une carte qui attend n'arrete le temps qu'une fois).
        self.pause_why = None
        # Le grand ecran ouvert qui cache la carte, vu a l'image d'avant, et
        # s'il a arrete le temps lui-meme (_screen_pause).
        self.screen_open = None
        self.screen_paused = False
        # Quand elle est venue (Play.now : RESUME_GUARD) et les cartes qui
        # attendaient deja (_pause_reason : une autre venue avec elle la garde).
        self.auto_paused_at = -1.0
        # ESPACE SANS UN GESTE DEPUIS L'ARRET (STOP_TOLD) : le joueur a-t-il agi
        # depuis que le temps s'est arrete seul (un clic, une autre touche, la
        # souris sur l'etiquette) ; l'arret redit par Espace ou une vitesse au
        # clavier (la touche, pour l'etiquette : « Espace encore : reprendre »),
        # et depuis quand le cadre bat (Renderer._draw_stop_frame).
        self.stop_acted = True
        self.stop_told = ""
        self.stop_flash_at = -1.0
        # Depuis quand la souris est posee sur l'etiquette (TAG_READ_S).
        self.tag_since: float | None = None
        self.cards_before_pause: set = set()
        # La saison de la bande de la barre a l'image d'avant (_season_news).
        self.season_seen = None
        self.cards_seen = self._cards_now()
        # Les cartes dont la derniere semaine a deja arrete le temps (_week_done).
        self.cards_called: set = set()
        # Les bandes deja averties de leur faim (_hunger_warning) : {bande :
        # {"tick" : la semaine, "dying" : ses morts ont commence, "dead" : les
        # morts dites, "calm" : les semaines sans alarme depuis}} ; et
        # l'avertissement venu la meme semaine qu'une carte (il arrete le temps
        # quand la carte est decidee : _pause_reason).
        self.hunger_warned: dict = {}
        self.hunger_places = {b.id: b.position for b in self.state.bands.values() if b.tribe_id == self.state.viewer}
        self.hunger_more = 0
        self.hunger_told: list = []
        self.famine_pending = None
        # La bande dont la faim a commence a tuer et qui a arrete le temps
        # pour cela (_hunger_warning : « la faim tue »), sinon None.
        self.hunger_dying = None
        # Les cartes ouvertes au moins une fois (partie_ecrans.open_event) ;
        # celles qui l'ont ete pendant leur derniere semaine (card_due) : les
        # autres s'ouvrent a leur derniere semaine (_open_unseen).
        self.cards_opened: set = set()
        self.cards_due_shown: set = set()
        # LES ARRETS SE REGROUPENT (PAUSE_GROUP_WEEKS) : la semaine montree du
        # dernier arret venu seul, et les cartes dont l'arrivee attend.
        self.stop_mark = -(10 ** 9)
        self.cards_waiting: set = set()
        self._other_stop = False
        self.week_mark = self.state.tick_count
        # Les savoirs qu'on peut apprendre a la fin de la derniere semaine
        # (_learnable_news).
        self.learnable_seen = self._learnable_now()
        # Ce qui prenait les clics ces dernieres images (ghost_click).
        self.shields: list = []
        # Les fenetres deplacees (fenetres.py) : leur ecart, celle qu'on
        # tient (partie_ecrans.WindowDrag).
        self.win_moves: dict = {}
        self.win_drag = None
        # Le journal a la fin de la derniere semaine finie (_week_done).
        self.week_seq = self.last_log_seq
        if self.mp is None:
            self.runner.on_week = self._week_done
            self.runner.tail = self._week_picture
            self.runner.on_undo = self._week_undone
        self.confirm = {"band": None, "until": 0.0}
        self.now = 0.0

        # Les clics de chaque grand ecran (screens.SCREENS).
        self.screen_clicks = {
            "village": self.village_click, "commerce": self.trade_click, "tresor": self.treasury_click, "pays": self.country_click,
            "guerres": self.wars_click, "decisions": self.decisions_click,
        }
        assert set(self.screen_clicks) == set(screens.BY_NAME)
        # Une partie guidee (le menu : Tutoriel) : la fiche du tutoriel s'ouvre.
        if tuto:
            tutoriel.guide_open(self, 0)

    def _autosave_due(self) -> bool:
        tick = self.state.tick_count
        return tick > 0 and tick >= self.last_auto + 8 and time.perf_counter() - self.last_auto_time >= AUTOSAVE_SECONDS

    def persist(self, now: bool = False, also=None, ok: str = "") -> None:
        """Sauvegarde la partie (Play.save_path ; also : un fichier de plus, la
        copie du menu ; ok : le mot a dire quand c'est ecrit). En jeu, sans
        figer l'image (2026-12-02 : 66 a 89 ms d'un bloc, plus la fin de la
        semaine en cours) : le texte se fait en morceaux ENTRE DEUX SEMAINES
        (sim.TickRunner.job : la partie ne bouge pas pendant ce temps, les
        ordres attendent), puis un fil a part l'ecrit (persist.SaveWriter :
        un .tmp renomme, jamais un fichier a moitie). now (quitter) : d'une
        traite. En reseau, l'hote seul : le texte d'un coup (la partie de
        l'hote avance entre deux images), ecrit a part."""
        if self.mp is not None and self.mp.role != "host":
            return
        self.last_auto_time = time.perf_counter()
        view = view_dict(self.camera_x, self.camera_y, self.zoom, self.selected, self.globe_yaw, self.globe_pitch, self.renderer.map_mode)
        paths = [self.save_path] + ([also] if also is not None else [])
        if now:
            # jamais une partie a moitie de sa semaine
            self.runner.finish()
            self.saver.wait()
            try:
                for path in paths:
                    save_game(self.state, path, view)
            except OSError as err:
                self._save_failed(err)
            return
        if self.mp is not None:
            self.saver.start(paths, save_text(self.state, view), ok)
            return
        if self.saving:
            # Une sauvegarde se prepare deja : elle lira la partie telle
            # qu'elle est (rien ne bouge avant sa fin).
            if ok:
                self.toast(ok)
            return
        self.saving = True

        def done(text) -> None:
            self.saving = False
            if text is not None:
                self.saver.start(paths, text, ok)

        self.runner.job(self._save_steps(view), done)

    def _save_steps(self, view):
        """Le texte de la sauvegarde, en morceaux (TickRunner.job) ; None si
        le calcul casse (le jeu continue, on le dit)."""
        try:
            return (yield from save_text_steps(self.state, view))
        except Exception as err:  # noqa: BLE001
            write_error(f"sauvegarde : {type(err).__name__} : {err}")
            self.toast("La partie n'a pas pu être sauvegardée. Réessayez avec F5.")
            return None

    def _save_failed(self, err) -> None:
        # Disque plein, fichier tenu par un antivirus... : le jeu continue,
        # l'ancienne sauvegarde reste entiere (write_save_text), on le dit.
        self.toast(f"La partie n'a pas pu être sauvegardée ({err.strerror or err}). Réessayez avec F5.")

    def _saved(self) -> None:
        """Ce que le fil de la sauvegarde a fini (SaveWriter.take)."""
        for ok, err in self.saver.take():
            if err is not None:
                self._save_failed(err)
            elif ok:
                self.toast(ok)

    def _settle_gc(self) -> None:
        """Le ramasse-miettes (GC_SETTLE_SECONDS) : un petit passage, puis ce
        qui a dure est mis a part. Un passage complet ne relit plus toute la
        partie (des millions d'objets) : 1 a 2 ms au lieu de 100 a 170."""
        if self.now - self.gc_settled < GC_SETTLE_SECONDS:
            return
        self.gc_settled = self.now
        gc.collect(1)
        gc.freeze()

    def leave(self) -> None:
        # (Le monde de cette partie reste mis a part par le ramasse-miettes
        # jusqu'a la partie suivante : app._settle_memory le libere.)
        self.persist(now=True)
        self.settings.close()
        self.director.stop(1.5)
        if self.mp is not None:
            self.mp.close()

    def say(self, res) -> None:
        if res.get("msg"):
            self.toast(res["msg"])

    def issue(self, cmd, then=None) -> None:
        """Un ordre du joueur (commands.py) : en solo, entre deux semaines
        (TickRunner.after : tout de suite si aucune ne se calcule, sinon a la
        fin de celle en cours, qui se finit alors au plus vite sans figer
        l'image ; 2026-12-02 : avant, la fin de la semaine d'un bloc, jusqu'a
        400 ms figees) ; par l'hote en multijoueur. then recoit la reponse
        quand il s'applique."""
        then = then or self.say
        decided = cmd[2] if len(cmd) > 2 and cmd[1] == "decide" else None

        def answer(res) -> None:
            # Les alertes et le chemin du premier village (objectifs.py), les
            # fiches des decisions (render_decisions) se gardent une semaine :
            # un ordre (honorer un clan, une decision prise en pause) les fait
            # relire, tout de suite.
            self.state.__dict__.pop("_objectifs", None)
            render_decisions.forget_rows(self.state, decided)
            then(res)
            # Un ordre change la prevision (scinder, partir) : le risque de
            # disette dit le delai du jour, ou s'en va (2026-12-08).
            self._live_news()

        if self.mp is None:
            state = self.state
            if not self.runner.waiting and commands.heavy(state, cmd):
                # Le choix d'une carte qui cherche une marche promise : en
                # morceaux, entre deux images (commands.apply_steps ; 2026-12-12,
                # tour 8 quater : 193 ms figees au clic), a la fin de la semaine
                # en cours si le temps passe (2026-12-20). Aucun ordre n'attend
                # devant lui : les ordres restent dans l'ordre.
                self.runner.job(commands.apply_steps(state, cmd), answer)
                return
            self.runner.after(lambda: answer(commands.apply(state, cmd)))
        else:
            self.mp.issue(cmd, answer)
            self.state.__dict__.pop("_objectifs", None)

    def engine_lines(self) -> list:
        """La fiche du moteur (F3) : ce que coutent l'image et la semaine, et
        la vitesse vraiment tenue (sim.TickRunner)."""
        r = self.runner
        clock = self.state.clock
        seen = self.frame_times or [self.frame_ms]
        mean, worst = sum(seen) / len(seen), max(seen)
        # Ce que vit le joueur : le temps entre deux images (2026-12-02 : la
        # fiche ne montrait que le calcul et le dessin, 14 ms, quand l'ecran
        # changeait toutes les 30 ms).
        gaps = self.frame_gaps or [0.0]
        gap_mean, gap_worst = sum(gaps) / len(gaps), max(gaps)
        fps = 1000.0 / gap_mean if gap_mean > 0 else 0.0
        out = [
            ("Le moteur (F3)", "titre"),
            (f"Entre deux images : {gap_mean:.0f} ms ({fps:.0f} par seconde), {gap_worst:.0f} ms au pire", "alerte" if gap_worst > 50 else ""),
            (f"dont calcul et dessin : {mean:.0f} ms en moyenne, {worst:.0f} ms au pire", "note"),
        ]
        if self.mp is None:
            out.append((f"Dernière semaine : {r.step_ms:.0f} ms de calcul", ""))
            want = 0 if clock.paused else clock.ticks_per_second()
            # Le meme nombre que la jauge et la bulle du bouton (sim.PACE_WEEKS ;
            # 2026-12-11, tour 8 : F3 disait 2, la jauge du bouton 5 la moitie).
            held = r.pace.get(clock.speed)
            if clock.paused:
                # EN PAUSE, LE PAS QU'ELLE TENAIT (2026-12-11, tour 8 bis ; le
                # testeur B : F3 disait « 0,0 (0 voulues) » quand la bulle du
                # bouton, en pause, disait ce que la vitesse tenait) : le meme
                # nombre que la bulle (clock.pace_shown, 2026-12-12, tour 8 ter :
                # F3 « 8,4 », la bulle « 10 »).
                wanted = WEEKS_PER_SECOND.get(clock.speed, 0)
                if held is not None:
                    out.append((f"Temps arrêté ; la vitesse {clock.speed} tenait {pace_text(pace_shown(held, clock.speed))} semaines par seconde ({wanted} voulues)", "note"))
                else:
                    out.append(("Temps arrêté", "note"))
            else:
                rate = pace_shown(held, clock.speed) if held is not None else r.weeks_per_s
                out.append((f"{pace_text(rate)} semaines par seconde ({want} voulues)", "alerte" if want and rate < want * 0.8 else ""))
            if r.busy:
                out.append(("Une semaine se calcule, image après image", "note"))
        else:
            out.append(("En réseau : l'hôte tient le temps", "note"))
        villages_n = sum(1 for s in self.state.sites.values() if s.kind == "village")
        out.append((f"{len(self.state.tribes)} peuples, {len(self.state.bands)} bandes, {villages_n} villages", "note"))
        # Qui dessine la planete (2026-12-03) : un testeur doit pouvoir le
        # voir a l'ecran, et pourquoi le processeur a pris le relais.
        gpu = getattr(self.renderer, "_gpu", None)
        if gpu is not None:
            why = (globe_gpu.REASON or "").strip()[:60]
            who = "la carte graphique" if gpu else "le processeur"
            out.append((f"La planète : {who}" + (f" ({why})" if why else ""), "note" if gpu else "alerte"))
        return out

    def me(self) -> int:
        return self.state.viewer

    def _guard_left(self) -> float:
        """LA GARDE (RESUME_GUARD) : la part qui en reste, juste apres une
        pause venue seule (1 : elle commence ; 0 : finie, ou pas de garde)."""
        if self.mp is not None or not self.state.clock.paused or self.pause_why is None:
            return 0.0
        if self.pause_why[0] == "ecran":
            # L'ecran, le joueur l'a ouvert lui-meme : rien a garder.
            return 0.0
        return max(0.0, 1.0 - (self.now - self.auto_paused_at) / RESUME_GUARD)

    def stop_wanted(self, kind: str) -> bool:
        """Le joueur a-t-il demande cet arret (PAUSE_PREFS) ? Jamais en
        multijoueur (l'hote tient le temps)."""
        return self.mp is None and bool(self.settings.pauses.get(kind, PAUSE_DEFAULT))

    def reading_stops(self, card: bool = False) -> bool:
        """Lire arrete-t-il le temps : une carte (card), une crise, la
        fondation d'un village (partie_ecrans.open_event, open_situation,
        open_found) ? Non, sauf s'il a demande l'arret des grands ecrans, ou
        celui des cartes pour une carte (2026-12-20 : « LE JOUEUR TIENT LE
        TEMPS »)."""
        return self.stop_wanted("ecran") or (card and self.stop_wanted("decision"))

    def window_time_free(self) -> bool:
        """Une fenetre est ouverte (une carte, une crise, la fondation d'un
        village) et la lire n'arrete pas le temps : Espace, les vitesses et les
        boutons du temps marchent donc PAR-DESSUS elle (2026-12-20 : le joueur
        tient le temps ; avant, la fenetre prenait toutes les touches, le temps
        y etant arrete)."""
        if self.menu_open:
            return False
        if self.ui["event_open"] is not None:
            return not self.reading_stops(card=True)
        return (self.ui["situation_open"] is not None or self.ui["found"] is not None) and not self.reading_stops()

    def bar_time_click(self, mx: int, my: int) -> bool:
        """Un clic sur les boutons du temps (la pause, son etiquette, une
        vitesse) pendant qu'une fenetre est ouverte (window_time_free)."""
        hit = hud_hit(self.renderer.hud_hits, mx, my) if self.renderer.hud_hits else None
        if hit in ("pause", "pause_tag"):
            self.toggle_pause()
        elif isinstance(hit, tuple) and hit[0] == "speed":
            self.set_speed(hit[1])
        else:
            return False
        return True

    def covering_screen(self):
        """Le grand ecran ouvert qui cache la carte (SCREEN_WORDS : l'arbre
        des savoirs, un ecran de screens.SCREENS), ou None."""
        if self.side_panel == "savoirs":
            return "savoirs"
        opened = screens.opened(self.ui)
        return opened.name if opened is not None else None

    def _screen_pause(self) -> None:
        """UN GRAND ECRAN QUI CACHE LA CARTE ARRETE LE TEMPS (SCREEN_WORDS ;
        2026-12-11, tour 8). Chaque image, avant le temps (_frame_body) : par
        ou qu'il s'ouvre (T, un onglet, un bouton, une alerte, une nouvelle),
        l'ecran qui vient de s'ouvrir arrete le temps s'il tournait (et si son
        reglage le veut : PAUSE_PREFS "ecran") ; la barre dit pourquoi
        (« Pause : savoirs »). A sa fermeture, le temps reprend s'il est encore
        arrete pour lui ; une pause du joueur (avant, ou Espace deux fois
        pendant) reste, et le temps relance l'ecran ouvert continue."""
        if self.mp is not None:
            return
        cover = self.covering_screen()
        clock = self.state.clock
        why = self.pause_why
        if cover is not None:
            if self.screen_open is None:
                self.screen_open = cover
                self.screen_paused = False
                if not clock.paused and not human_dead(self.state, self.state.viewer) and self.stop_wanted("ecran"):
                    clock.paused = True
                    self.pause_why = ("ecran", cover)
                    self.auto_paused_at = self.now
                    self.screen_paused = True
            else:
                # D'un ecran a l'autre (l'arbre, puis les decisions) : le meme arret.
                self.screen_open = cover
                if why is not None and why[0] == "ecran":
                    self.pause_why = ("ecran", cover)
            return
        if self.screen_open is None:
            return
        self.screen_open = None
        paused_here, self.screen_paused = self.screen_paused, False
        if paused_here and clock.paused and why is not None and why[0] == "ecran":
            self.pause_why = None
            clock.paused = False

    def _resume_held(self) -> bool:
        """Pendant la garde, Espace, le bouton et une vitesse ne font rien
        (l'etiquette le montre : Renderer.pause_guard)."""
        return self._guard_left() > 0.0

    def _stop_arrives(self) -> None:
        """Une cause d'arret ARRIVE pour le joueur (le temps s'arrete seul, ou
        la cause suivante prend la place de celle qu'il vient de regler) : la
        garde compte d'ici (RESUME_GUARD), le cadre bat, et Espace attend un
        geste (STOP_TOLD)."""
        self.auto_paused_at = self.now
        self.stop_flash_at = self.now
        self.stop_acted = False
        self.stop_told = ""

    def stop_unseen(self) -> bool:
        """Le temps est arrete seul (STOP_TOLD), depuis moins de STOP_SEEN_S
        secondes, et le joueur n'a rien fait depuis : Espace ou une vitesse
        au clavier redisent l'arret."""
        why = self.pause_why
        return (
            self.mp is None and self.state.clock.paused and why is not None and why[0] in STOP_TOLD
            and not self.stop_acted and self.now - self.auto_paused_at < STOP_SEEN_S
        )

    def acted(self, event) -> None:
        """UN GESTE DEPUIS L'ARRET (STOP_TOLD) : un clic gauche, une touche
        qui n'est ni Espace ni une vitesse. La molette, le bouton droit (la
        carte qui glisse) et la souris qui bouge n'en sont pas : on les fait
        en regardant le temps tourner."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.stop_acted = True
        elif event.type == pygame.KEYDOWN and event.key not in partie_carte.TIME_KEYS:
            self.stop_acted = True

    def _stop_told(self, key: str) -> None:
        """Espace (ou une vitesse au clavier) sans un geste depuis l'arret :
        l'arret se redit (le cadre bat de nouveau, l'etiquette : « Espace
        encore : reprendre ») ; l'appui suivant relance (STOP_TOLD)."""
        self.stop_told = key
        self.stop_flash_at = self.now
        self.stop_acted = True

    def toggle_pause(self, key: str = "") -> None:
        """Pause ou reprise. key : la touche qui le demande (« Espace »), ""
        pour un clic (le bouton, l'etiquette)."""
        if self.mp is None:
            if self._resume_held():
                return
            if key and self.stop_unseen():
                self._stop_told(key)
                return
            self.state.clock.toggle_pause()
        else:
            self.mp.toggle_pause()

    def set_speed(self, n: int, key: bool = False) -> None:
        """Une vitesse (sa touche, son bouton) : en marche, elle change ; en
        pause, elle relance le temps a cette vitesse (SPEED_RESUMES ; la
        garde seule l'en empeche, et rien ne change alors). key : sa touche
        (apres un arret que le joueur n'a pas vu : STOP_TOLD)."""
        if self.mp is None:
            if n not in (1, 2, 3, 4, 5) or self._resume_held():
                return
            if key and self.stop_unseen():
                self._stop_told(str(n))
                return
            if self.state.clock.paused and not SPEED_RESUMES:
                self.state.clock.speed = n
                return
            self.state.clock.set_speed(n)
        else:
            self.mp.set_speed(n)

    def _show_cause(self) -> None:
        """La cause de la pause venue seule se montre : la carte a decider
        s'ouvre (le temps reste arrete ; y repondre le relance) ; la camera
        va sur la bande affamee, choisie."""
        why = self.pause_why
        if why is None:
            return
        if why[0] == "decision" and events.find(self.state, why[1]) is not None:
            self.open_event(why[1])
            return
        if why[0] == "recherche":
            # L'arbre des savoirs (le temps reste arrete : la recherche).
            self.open_savoirs()
            return
        if why[0] == "famine":
            band = self.state.bands.get(why[1])
            if band is None or band.population <= 0 or band.tribe_id != self.state.viewer:
                # Reunie ou morte : la bande du peuple qui a eu faim en dernier.
                mine = [b for b in self.state.bands.values() if b.tribe_id == self.state.viewer and b.population > 0]
                band = max(mine, key=lambda b: (b.famine_tick, -b.id), default=None)
            if band is not None:
                self.find_band(band.id)

    def card_due(self, uid) -> bool:
        """La semaine qui vient deciderait cette carte d'office (sa derniere
        semaine, ou la plus ancienne quand elles sont trop : cards_called)."""
        inst = events.find(self.state, uid)
        return inst is not None and (inst.deadline - self.state.tick_count <= 1 or uid in self.cards_called)

    def _open_unseen(self, uid) -> None:
        """La DERNIERE SEMAINE d'une carte arrete le temps : ELLE S'OUVRE,
        qu'elle ait deja ete ouverte ou non (2026-12-11, tour 8 ; le testeur
        A : remise a « Plus tard », a sa derniere semaine le temps s'arretait,
        une nouvelle prevenait, mais la carte restait fermee, alors que le
        reglage disait « elle s'ouvre »). Une fois par carte : ouverte pendant
        sa derniere semaine (cards_due_shown), puis fermee (« Plus tard »),
        elle se decide d'office a la reprise. Une carte deja ouverte a
        l'ecran reste : l'autre s'ouvre quand elle se ferme (next_unseen,
        partie_ecrans.close_event)."""
        if self.ui["event_open"] is not None:
            return
        if uid in self.cards_called and uid not in self.cards_due_shown and events.find(self.state, uid) is not None:
            self.open_card_read(uid)

    def open_card_read(self, uid, resume: bool | None = None) -> bool:
        """Ouvrir une carte qui s'ouvre d'elle-meme (sa derniere semaine, la
        suivante d'une chaine) ; sa lecture cherche des marches promises
        (events.reading_heavy) et n'est pas faite : elle se fait d'abord, en
        morceaux (_card_reading_frame, le temps arrete), et la carte s'ouvre
        a sa fin (2026-12-11, tour 8 : sinon 100 a 300 ms d'image figee). Rend
        True si elle s'est ouverte tout de suite. resume : la reprise apres
        elle (une chaine de cartes : celle de la premiere)."""
        inst = events.find(self.state, uid)
        if inst is None:
            return False
        ready = render_panels.event_reading_ready(self.renderer, self.state, inst)
        if self.mp is None and self.state.clock.paused and not ready and events.reading_heavy(self.state, inst):
            self.card_to_open = (uid, resume)
            return False
        self.open_event(uid)
        if resume is not None:
            self.resume_after_event = resume
        return True

    def read_card_first(self, uid) -> bool:
        """LE TEMPS TOURNE ET LE JOUEUR OUVRE UNE CARTE QUI CHERCHE DES MARCHES
        PROMISES (events.reading_heavy ; 2026-12-20 : la lire n'arrete plus le
        temps) : sa lecture se fait d'abord, en morceaux, a la fin de la
        semaine en cours (un travail du moteur : la partie ne bouge pas), puis
        elle s'ouvre (partie_ecrans.open_event). Lue d'un bloc a sa premiere
        image, elle figeait l'ecran (30 a 300 ms). True : elle s'ouvrira."""
        state = self.state
        inst = events.find(state, uid)
        if inst is None or not events.reading_heavy(state, inst) or render_panels.event_reading_ready(self.renderer, state, inst):
            return False
        if self.card_asked == uid:
            return True
        self.card_asked = uid

        def ready(_result, memo) -> None:
            if self.card_asked != uid:
                return  # une autre carte demandee depuis
            self.card_asked = None
            if self.ui["event_open"] is not None or events.find(self.state, uid) is None:
                return
            self._card_read(uid, memo)
            self.open_event(uid)

        memo: dict = {}
        self.runner.job(events.reading_steps(state, inst, memo), lambda result: ready(result, memo))
        return True

    def _card_read(self, uid, memo: dict) -> None:
        """La lecture d'une carte, refaite maintenant (memo : ses marches
        promises deja cherchees)."""
        inst = events.find(self.state, uid)
        if inst is not None:
            self.card_read_at = self.now
            events.read_with(memo, render_panels.read_event, self.renderer, self.state, inst)

    def _card_reread(self) -> None:
        """LA FENETRE OUVERTE SUIT LE TEMPS QUI PASSE : a la fin d'une semaine
        (_week_done), la lecture de la carte se refait ; jamais au milieu
        (Renderer.card_held : la dalle garde l'ancienne), et celle qui cherche
        des marches en morceaux, toutes les CARD_REREAD_S secondes au plus. La
        fondation d'un village, de meme (render_village.found_info)."""
        if self.ui["found"] in self.state.bands:
            render_village.found_info(self.state, self.ui["found"])
        uid = self.ui["event_open"]
        inst = events.find(self.state, uid) if uid is not None else None
        if inst is None:
            return
        render_panels.event_words(self.state, inst)
        if not events.reading_heavy(self.state, inst):
            self._card_read(uid, {})
        elif self.now - self.card_read_at >= CARD_REREAD_S:
            memo: dict = {}
            self.card_read_at = self.now
            self.runner.job(events.reading_steps(self.state, inst, memo), lambda _result: self._card_read(uid, memo))

    def _card_held(self) -> bool:
        """La dalle garde-t-elle la lecture qu'elle a, meme d'un moment passe
        (render_panels._event_reading) ? Le temps tourne : _card_reread la
        refait ; arrete, seulement celle qui coute (_card_reading_frame)."""
        uid = self.ui["event_open"]
        inst = events.find(self.state, uid) if self.mp is None and uid is not None else None
        return inst is not None and (not self.state.clock.paused or events.reading_heavy(self.state, inst))

    def next_unseen(self):
        """Une carte que la semaine qui vient deciderait d'office (card_due)
        et qui n'a pas ete montree pendant sa derniere semaine, ou None. Sans
        l'arret des cartes (PAUSE_PREFS "decision"), aucune ne s'ouvre seule."""
        if not self.stop_wanted("decision"):
            return None
        for p in events.pending(self.state, self.state.viewer):
            if p.uid not in self.cards_due_shown and p.uid != self.ui["event_open"] and self.card_due(p.uid):
                return p.uid
        return None

    def _unseen_guard(self) -> None:
        """LE TEMPS NE REPART PAS SUR UNE CARTE JAMAIS MONTREE (2026-12-10,
        tour 7), pour qui a demande l'arret des cartes (next_unseen) : relance
        (Espace, une vitesse, une carte fermee par « Voir »...) avec une carte que la semaine qui vient deciderait d'office sans
        qu'elle ait jamais ete ouverte, il s'arrete avant la semaine, et elle
        s'ouvre (solo)."""
        if self.mp is not None or self.state.clock.paused or self.ui["event_open"] is not None:
            return
        uid = self.next_unseen()
        if uid is None:
            return
        self.cards_called.add(uid)
        self._auto_pause(("decision", uid), self._cards_now() - {uid})
        self.open_card_read(uid)

    def pause_tag_click(self) -> None:
        """UN CLIC SUR L'ETIQUETTE DE LA PAUSE (2026-12-08, quatrieme tour) :
        venue seule, elle mene a sa cause (_show_cause : la carte a decider
        s'ouvre ; la camera va sur la bande affamee, choisie) ; le temps
        reste arrete, Espace le relance. Arretee par le joueur (ou par le
        tutoriel) : le clic relance le temps, comme le bouton."""
        why = self.pause_why if self.state.clock.paused and self.mp is None else None
        if why is not None and why[0] != "ecran":
            self._show_cause()
            return
        # Un grand ecran ouvert (sa cause est sous les yeux) : le clic relance
        # le temps, comme le bouton.
        self.toggle_pause()

    def _cards_now(self) -> set:
        return {inst.uid for inst in events.pending(self.state, self.state.viewer)}

    def _famine_ticks(self) -> dict:
        """La derniere semaine de faim de chacune de vos bandes (Band.famine_tick)."""
        me = self.state.viewer
        return {b.id: b.famine_tick for b in self.state.bands.values() if b.tribe_id == me and b.population > 0}

    def _learnable_now(self) -> set:
        """Les savoirs que le peuple peut apprendre maintenant."""
        if self.state.viewer not in self.state.tribes:
            return set()
        return set(learning.available(self.state, self.state.viewer))

    def _auto_pause(self, why: tuple, before: set) -> None:
        """Le temps s'arrete seul (_week_done) : pourquoi, quand, et les
        cartes qui attendaient deja."""
        self.state.clock.paused = True
        self.pause_why = why
        self._stop_arrives()
        self.cards_before_pause = set(before)
        # Ce qui n'est pas presse attend une saison (PAUSE_GROUP_WEEKS).
        self.stop_mark = self.week_mark

    def _week_done(self) -> None:
        """LA FIN D'UNE SEMAINE, en solo (sim.TickRunner.on_week : entre deux
        semaines, avant la suivante). PAR DEFAUT, RIEN N'ARRETE LE TEMPS ICI
        (2026-12-20 : PAUSE_DEFAULT). Qui l'a demande (Settings.pauses) : une
        carte a decider vient d'arriver, la faim s'annonce, empire, ou ses
        premiers morts tombent (_hunger_warning : une fois par bande et par
        faim) : le temps s'arrete, et la barre dit pourquoi (pause_why) ; la
        derniere semaine d'une carte l'arrete et l'ouvre. Deja en pause
        (une carte ouverte, le joueur) : la faim de cette semaine le dit
        quand meme (« Pause : faim » ; 2026-12-12 : elle etait dite avertie et
        se taisait), rien d'autre. Une carte deja vue n'arrete
        plus le temps (le joueur relance, la carte encore la : pas de boucle).
        Puis le tutoriel (tutoriel.guide_update) : une etape qui attend des
        semaines se fait ici, a la fin de la semaine montree, avant que la
        suivante ne commence (2026-12-09 : quand la machine peinait, les
        semaines s'enchainaient sans moment « entre deux » ou l'etape se
        voyait, et « Le temps » se faisait des semaines trop tard). La carte
        prend la semaine montree d'abord (Renderer.week_shown : les unites,
        leurs glissements, le brouillard, le chemin ; au milieu de la
        suivante, elle la garde). Le temps arrete ici (une pause venue seule) :
        les glissements de la semaine montree vont jusqu'au bout (glisse.
        play_out ; Espace, lui, les fige ou ils sont)."""
        running = not self.state.clock.paused
        self.renderer.week_shown(self.state, self.selected)
        # Le lieu sous la souris, refait pour la semaine montree (objectifs.
        # march_redo_steps) : un travail du moteur, avant la semaine suivante.
        redo = objectifs.march_redo_steps(self.state)
        if redo is not None:
            self.runner.job(redo)
        self._week_pauses()
        self._card_reread()
        tutoriel.guide_update(self, 0.0)
        if running and self.state.clock.paused:
            glisse.play_out(self.state)

    def _week_pauses(self) -> None:
        """Les pauses de la fin d'une semaine (_week_done)."""
        cards = self._cards_now()
        before_cards = self.cards_seen
        new_cards = sorted(u for u in cards if u not in before_cards)
        self.cards_seen = cards
        # Les cartes que la semaine qui vient deciderait d'office
        # (events.weekly : deadline <= tick_count), pas encore rappelees.
        self.cards_called &= cards
        self.cards_opened &= cards
        self.cards_due_shown &= cards
        self.cards_waiting &= cards
        clock = self.state.clock
        want = {kind: self.stop_wanted(kind) for kind in PAUSE_PREFS}
        # Sans l'arret des cartes, aucune ne s'ouvre ni n'arrete le temps : sa
        # derniere semaine passe, le choix d'office se fait, le Journal le dit
        # (events.decide_default : une nouvelle, une seule).
        pend = events.pending(self.state, self.state.viewer) if want["decision"] else []
        last = [p for p in pend if p.deadline - self.state.tick_count <= 1 and p.uid not in self.cards_called]
        # TROP DE CARTES (events.MAX_PENDING) : la prochaine qui arrive fait
        # decider d'office la plus ancienne (events.fire) ; jamais ouverte,
        # elle se montre maintenant, comme a sa derniere semaine.
        crowd = [pend[0]] if len(pend) >= events.MAX_PENDING and pend[0].uid not in self.cards_opened and pend[0].uid not in self.cards_called and pend[0] not in last else []
        self.week_mark = self.state.tick_count
        # LES ARRETS SE REGROUPENT (PAUSE_GROUP_WEEKS) : moins d'une saison
        # apres le dernier arret venu seul, ce qui n'est pas presse attend.
        quiet = self.week_mark - self.stop_mark < PAUSE_GROUP_WEEKS
        arriving = new_cards if want["decision"] else []
        # Ouverte par le joueur en attendant : il l'a vue, elle n'attend plus.
        self.cards_waiting -= self.cards_opened if want["decision"] else self.cards_waiting
        if quiet and arriving and not clock.paused and self.mp is None:
            wake = self.stop_mark + PAUSE_GROUP_WEEKS
            later = {u for u in arriving if (inst := events.find(self.state, u)) is not None and inst.deadline - wake >= GROUP_LEFT}
            self.cards_waiting |= later
            arriving = [u for u in arriving if u not in later]
        must = last + crowd
        # Un arret vient cette semaine quoi qu'il arrive : les morts toutes
        # proches viennent avec lui (_hunger_warning).
        self._other_stop = bool(must or arriving or (self.cards_waiting and not quiet)) and not clock.paused
        started = self._hunger_warning() if want["famine"] else None
        # L'image de la semaine finie est prise (_week_picture, avant) : la
        # saison qui gagne la bande, les savoirs, les nouvelles d'etat.
        self._research_news()
        self._season_news()
        self._learnable_news()
        self._deposit_news()
        self._live_news()
        if self.mp is not None:
            return
        # QUI A DEMANDE L'ARRET DES CARTES : la derniere semaine d'une carte
        # (et la plus ancienne quand elles sont trop) arrete le temps, et
        # L'OUVRE (2026-12-11, tour 8 : meme deja ouverte une fois). Du
        # 2026-12-10 au 2026-12-20, elle le faisait meme le reglage a non :
        # c'est lui qui tient le temps (PAUSE_DEFAULT).
        if clock.paused:
            # Deja arrete (le joueur, au meme moment) : elle s'ouvre quand meme.
            if must:
                self.cards_called |= {p.uid for p in must}
                if last:
                    self._last_week_news(last)
                self._open_unseen(must[-1].uid)
            if started is not None:
                # LA FAIM N'EST PAS MANGEE PAR UNE PAUSE DE LA MEME SEMAINE
                # (2026-12-12, la famille du defaut du testeur de non-regression
                # 2 : un arret promis qui se perd quand deux causes arrivent
                # ensemble). Un ordre donne pendant la semaine la fait finir
                # meme le temps arrete (sim.TickRunner : elle ne se defait
                # plus) : _hunger_warning a deja dit ces bandes averties, et
                # la pause du joueur (ou celle d'un grand ecran, de la
                # recherche) les taisait ; a la reprise, leur arret etait
                # perdu. Elle devient « Pause : faim » ; une carte la garde, la
                # faim attend son tour (famine_pending).
                why = self.pause_why
                if why is not None and why[0] == "decision":
                    self.famine_pending = started
                else:
                    if why is not None and why[0] == "recherche":
                        # La recherche qui attendait revient apres la faim.
                        self.research_due = True
                    self._auto_pause(("famine", started), cards)
            return
        stopping = bool(must or arriving or started is not None)
        if self.cards_waiting and (stopping or not quiet):
            # Les cartes qui attendaient viennent avec cet arret, ou a la fin
            # de la saison d'attente (PAUSE_GROUP_WEEKS).
            arriving = sorted(set(arriving) | self.cards_waiting)
            self.cards_waiting = set()
        if arriving or must:
            # Une carte arrive, ou la derniere semaine d'une carte vient
            # (LAST_WEEK_NEWS : le temps s'arrete une fois pour elle ; relance,
            # elle se decide d'office). Les deux la meme semaine : la nouvelle
            # carte est la cause, l'autre attend son tour (_pause_reason).
            called = {p.uid for p in must}
            self.cards_called |= called
            cause = arriving[-1] if arriving else must[-1].uid
            self._auto_pause(("decision", cause), cards - set(arriving) - called)
            if last:
                self._last_week_news(last)
            if not arriving:
                # Sa derniere semaine : elle s'ouvre.
                self._open_unseen(cause)
            if started is not None:
                # La meme semaine qu'une carte : la faim attend qu'elle soit
                # decidee, elle ne se perd pas (_pause_reason).
                self.famine_pending = started
        elif started is not None:
            self._auto_pause(("famine", started), cards)
        elif self._research_waits():
            # LA RECHERCHE QUI ATTEND (PAUSE_PREFS « recherche »).
            self.research_due = False
            self._auto_pause(("recherche", None), cards)

    def _research_waits(self) -> bool:
        """Un savoir vient de finir et rien n'est a l'etude, et son arret est
        voulu (PAUSE_PREFS « recherche »)."""
        return (
            self.research_due and self.stop_wanted("recherche")
            and objectifs.research_idle(self.state, self.state.viewer)
        )

    def _last_week_news(self, last: list) -> None:
        """La nouvelle de la derniere semaine d'une carte : ce qui sera fait
        d'office (events.default_index) ; elle s'en va des que la carte est
        decidee (_news_truth, "decider"). Ce choix demande la lecture de la
        carte (ses marches promises : 80 a 240 ms d'un bloc) : elle se fait
        en morceaux, un travail du temps (runner.job : la partie ne bouge pas
        pendant ce temps), puis la nouvelle vient ; la carte qui s'ouvre a sa
        derniere semaine trouve sa lecture faite (2026-12-11, tour 8 : la
        meme famille que l'ouverture d'une carte, une image figee a la fin
        de la semaine)."""
        for inst in last:
            if events.EVENTS.get(inst.event_id) is None:
                continue
            if events.reading_heavy(self.state, inst) and not render_panels.event_reading_ready(self.renderer, self.state, inst):
                memo: dict = {}
                self.runner.job(events.reading_steps(self.state, inst, memo), lambda _r, uid=inst.uid, memo=memo: self._post_last_week_news(uid, memo))
            else:
                self._post_last_week_news(inst.uid, None)

    def _post_last_week_news(self, uid, memo: dict | None) -> None:
        """La nouvelle de la derniere semaine (_last_week_news), sa lecture
        faite (memo : les marches promises cherchees en morceaux)."""
        state = self.state
        inst = events.find(state, uid)
        ev = events.EVENTS.get(inst.event_id) if inst is not None else None
        if ev is None:
            return
        opts, index = events.read_with(memo if memo is not None else {}, render_panels._event_reading, self.renderer, state, inst)
        label = opts[index]["label"] if 0 <= index < len(opts) else ""
        text = f"{LAST_WEEK_NEWS}{ev.title}. Sinon, d'office : {label}." if label else f"{LAST_WEEK_NEWS}{ev.title}."
        self.toasts.append({
            "text": text, "age": 0.0, "seq": -1, "hex": events.place_of(state, inst)[1], "combat": False,
            "kind": LogKind.DECOUVERTE.value, "key": None, "texts": [text], "live": "decider", "title": ev.title,
        })
        self.toasts = keep_toasts(self.toasts)

    def _hunger_warning(self):
        """L'AVERTISSEMENT DE LA FAIM QUI ARRETE LE TEMPS (_week_done, la
        semaine finie montree) : la bande (ou le village) qui en est la cause,
        ou None. Parmi celles qu'on n'a pas encore averties de cette faim, celles
        que LA FAIM QUI VA TUER menace (objectifs.hunger_alarm : la regle de la
        fiche, de la colonne de gauche, du jeton et de la barre ; la meme
        semaine qu'eux), qu'un geste la sauve ou non (la bulle dit le geste
        du plan d'hiver, celui que la fiche montre : situations.plan_of, ou
        les morts a venir ; 2026-12-12, tour 8 quater) : la plus pressee (la
        faim qui tue, puis la reserve qui se vide le plus tot) ; toutes
        celles-la sont averties d'un coup (l'etiquette dit combien :
        hunger_more). Une bande avertie le redevient quand sa faim est partie
        puis revenue (HUNGER_GONE_WEEKS), ou un an plus tard (HUNGER_REARM_WEEKS).
        Un autre arret vient cette semaine (une carte : _other_stop) : les
        bandes dont les morts commencent dans GROUP_LEFT semaines sont nommees
        avec lui ; LES PREMIERS MORTS DE CHAQUE BANDE ARRETENT LE TEMPS, une
        fois par faim, sauf si un arret l'a nommee la semaine juste avant
        (HUNGER_TOLD_BEFORE ; 2026-12-12, le testeur de non-regression 2)."""
        state = self.state
        now = state.tick_count
        mine = [b for b in sorted(state.bands.values(), key=lambda b: b.id) if b.tribe_id == state.viewer and b.population > 0 and b.kind != "armee"]
        alive = {b.id for b in mine}
        warned = self.hunger_warned
        world = state.world
        near = lambda a, b: hex_distance_wrapped(a, b, world.width, world.wrap_x) <= 1  # noqa: E731
        # LA MEME FAIM, DEJA DITE (2026-12-08, quatrieme tour : une pause pour
        # le clan qu'il venait de scinder pour le sauver) : le clan ne d'une
        # bande avertie (Scinder : a cote d'elle) l'est aussi ; une bande
        # avertie qui s'en va (reunie a une autre, la ou elle etait) passe son
        # avertissement a celle qui la recoit.
        places = self.hunger_places
        for bid in list(warned):
            if bid not in alive:
                entry = warned.pop(bid)
                at = places.get(bid)
                heir = next((b for b in mine if at is not None and b.id not in warned and near(b.position, at)), None)
                if heir is not None:
                    # SA FAIM, PAS SES MORTS (2026-12-12, tour 8 quater ; le
                    # testeur de non-regression, partie_an6 : le clan de Diar
                    # averti a deux semaines de ses morts, « −1 au printemps »,
                    # Reunir a la bande d'Ilta ; elle heritait « ses morts sont
                    # dites », et les siennes, 65, ont commence vingt semaines
                    # plus tard sans un arret, comme son « −50 avant l'hiver »
                    # n'avait jamais arrete le temps) : la bande reunie garde
                    # l'avertissement si sa faim est la meme ; bien pire (le
                    # double des morts dites, et HUNGER_WORSE_MIN de plus),
                    # c'est une nouvelle faim, annoncee (un arret, geste ou
                    # non). Ses morts a elle arretent le temps quand elles
                    # commencent, sauf si elles viennent dans GROUP_LEFT
                    # semaines (ou ont commence) et que l'arret les a dites.
                    said = entry.get("dead") or 0
                    dead = self._hunger_dead(heir)
                    if dead < max(2 * said, said + HUNGER_WORSE_MIN):
                        prov = (objectifs.band_food(state, heir) or {}).get("prov") or {}
                        soon = heir.famine_tick >= now - 1 or (prov.get("out") is not None and prov["out"] <= HUNGER_TOLD_BEFORE)
                        warned[heir.id] = {"tick": entry["tick"], "dead": max(said, dead), "dying": bool(entry.get("dying")) and soon}
                        if "told" in entry:
                            warned[heir.id]["told"] = entry["told"]
        for b in mine:
            if b.id not in places and b.id not in warned:
                parent = next((o for o in mine if o.id in warned and near(o.position, b.position)), None)
                if parent is not None:
                    warned[b.id] = dict(warned[parent.id])
        self.hunger_places = {b.id: b.position for b in mine}
        found = []
        dying = []
        for band in mine:
            seen = warned.get(band.id)
            hungry = self._hungry(band)
            # Ses morts commencent, et la faim la menace encore (des morts
            # finies cette semaine, la collecte suffisant de nouveau : rien a
            # dire de plus que la nouvelle des morts).
            dies = band.famine_tick >= now - 1 and hungry
            if seen is not None:
                if not hungry:
                    if seen.get("sinon") and self._hunger_dead(band) > 0:
                        # Dite avec les morts d'une autre, sans alarme a elle
                        # (elle passe si les autres suivent leur fiche) : ses
                        # morts « sinon » sont toujours prevues, deja dites.
                        continue
                    # SA FAIM EST PARTIE (la colonne ne la dit plus) : quand
                    # elle revient, c'est une nouvelle faim (HUNGER_GONE_WEEKS).
                    seen["calm"] = seen.get("calm", 0) + 1
                    if seen["calm"] >= HUNGER_GONE_WEEKS:
                        del warned[band.id]
                    continue
                seen["calm"] = 0
                seen.pop("sinon", None)
                if now - seen["tick"] >= HUNGER_REARM_WEEKS:
                    # Toujours menacee depuis un an (un manque de toute
                    # l'annee) : avertie de nouveau, cette semaine meme.
                    del warned[band.id]
                    seen = None
            if seen is not None:
                if dies and not seen.get("dying"):
                    # LES MORTS COMMENCENT (2026-12-11, tour 8) : une fois dans
                    # l'hiver. QU'UN GESTE LA SAUVE OU NON (tour 8 bis ; le
                    # testeur A, deux parties sur deux : 16 morts, puis 7, sans
                    # un arret ; le plan d'hiver n'avait plus de geste qui la
                    # sauve TOUTE quand les morts ont commence : 2 sur 2 dans
                    # les mesures, 49 et 31 morts prevus) : le joueur sait que
                    # les siens meurent, la bulle dit combien. SAUF si un arret
                    # l'a nommee la semaine juste avant (ses morts etaient pour
                    # la semaine qui suivait : HUNGER_TOLD_BEFORE) : pas deux
                    # arrets a une semaine d'ecart.
                    seen["dying"] = True
                    if seen.get("told", -10 ** 6) < now - HUNGER_TOLD_BEFORE:
                        dying.append(band.id)
                if not seen.get("dying"):
                    # UNE FAIM QUI S'AGGRAVE (HUNGER_WORSE_MIN) : avertie de
                    # nouveau, si un geste la sauve encore.
                    dead = self._hunger_dead(band)
                    said = seen.setdefault("dead", dead)
                    if dead >= max(2 * said, said + HUNGER_WORSE_MIN) and self.hunger_gestures(band):
                        rank = self._hunger_rank(band)
                        if rank is not None:
                            found.append((rank, band.id))
                continue
            rank = self._hunger_rank(band)
            if dies and not self.hunger_gestures(band):
                # Jamais avertie, ses morts commencent, et aucun geste ne la
                # sauve : c'est l'arret des morts (« la faim tue », tour 8
                # bis), pas une annonce ; la bulle dit les morts a venir.
                warned[band.id] = {"tick": now, "dying": True, "dead": self._hunger_dead(band)}
                dying.append(band.id)
            elif rank is not None:
                found.append((rank, band.id))
        other = getattr(self, "_other_stop", False)
        self.hunger_dying = None
        if not found and not dying and not other:
            return None
        found.sort()
        if found or dying or other:
            # LES MORTS QUI COMMENCENT SE DISENT ENSEMBLE (2026-12-12, tour 8
            # ter : une bande avertie a trois semaines de ses morts arretait le
            # temps seule, l'autre clan deux semaines apres) : cet arret (la
            # faim, ou une carte cette semaine) nomme aussi les bandes dont les
            # morts viennent LA SEMAINE D'APRES (HUNGER_TOLD_BEFORE : leur
            # premier mort n'arretera pas le temps une semaine apres celui-ci),
            # et annonce celles, jamais averties, dont les morts viennent dans
            # GROUP_LEFT semaines. MAIS IL NE PREND PAS L'ARRET DE LEURS MORTS
            # (2026-12-12, le testeur de non-regression 2, partie_an6 : le clan
            # de Nearsen nomme avec la faim d'un autre clan a quatre semaines
            # de ses morts, puis 9 morts en quatre semaines sans un arret, alors
            # que les Reglages promettent « les premiers morts ») : des morts
            # plus loin que la semaine d'apres arretent le temps quand elles
            # commencent. Sans alarme a elle (elle passe si les autres suivent
            # leur fiche : objectifs.waiting_on), ses morts « sinon » ; tant
            # qu'elles restent prevues, l'avertissement tient (« sinon »).
            for band in mine:
                seen = warned.get(band.id)
                if (seen is not None and seen.get("dying")) or band.id in dying or band.village or band.id in {f[1] for f in found}:
                    continue
                view = objectifs.band_food(state, band)
                prov = (view or {}).get("prov") or {}
                out = prov.get("out")
                if not prov.get("dead") or out is None:
                    continue
                if out <= HUNGER_TOLD_BEFORE or (seen is None and out <= GROUP_LEFT):
                    if seen is None:
                        warned[band.id] = seen = {"tick": now}
                    if not self._hungry(band):
                        seen["sinon"] = True
                    dying.append(band.id)
        if not found and not dying:
            return None
        # LA FAIM N'ATTEND PAS (2026-12-11, tour 8 bis ; le testeur B : l'alerte
        # et la nouvelle a la semaine 8, l'arret a la semaine 14, retenu par le
        # regroupement des arrets) : elle arrete le temps LA SEMAINE OU SON
        # ALERTE VIENT (objectifs.hunger_alarm), meme moins d'une saison apres
        # un autre arret. « Loin » (le temps d'y penser) n'est pas une alarme :
        # ni la colonne, ni le jeton, ni l'arret ne le disent (2026-12-12,
        # tour 8 ter : l'arret qui avertissait ces bandes-la d'avance taisait
        # leur alerte, venue plus tard).
        for _rank, bid in found:
            # Deja mourante quand elle est avertie : cet arret est celui des
            # morts. Ses morts plus loin (meme dans GROUP_LEFT semaines :
            # 2026-12-12, le testeur de non-regression 2) arreteront le temps
            # quand elles commencent, sauf la semaine d'apres (« told »).
            dead_now = state.bands[bid].famine_tick >= now - 1
            warned[bid] = {"tick": now, "dying": dead_now, "dead": self._hunger_dead(state.bands[bid])}
        # LES BANDES NOMMEES A CET ARRET, et quand (« told ») : leurs morts qui
        # commencent la semaine d'apres sont deja dites (HUNGER_TOLD_BEFORE).
        for bid in dying + [b for _rank, b in found]:
            warned[bid]["told"] = now
        self.hunger_more = len(found) + len(dying) - 1
        # LA CAUSE : celle dont les morts ont commence cette semaine (« la faim
        # tue »), sinon une dont les premiers morts viennent la semaine
        # d'apres (cet arret est celui de ses morts : la bulle le dit, « premiers
        # morts dans 1 sem. », et le clic y mene ; 2026-12-12, joue sur
        # partie_an6 : l'arret de l'an 6 sem. 49 menait au clan de Nearsen,
        # quatre semaines de ses morts, et taisait le clan de Nemaemae, dont
        # les 7 morts commencaient la semaine d'apres), sinon la plus pressee
        # de celles qu'un geste sauve, sinon une dont les morts viennent
        # (2026-12-12 : une bande dite avec une autre, sans alarme a elle,
        # devenait la cause de l'arret).
        begun = [bid for bid in dying if state.bands[bid].famine_tick >= now - 1]
        soon = [bid for bid in [b for _rank, b in found] + dying if self._deaths_next_week(bid)]
        cause = begun[0] if begun else soon[0] if soon else found[0][1] if found else dying[0]
        # Les bandes dites a cet arret, la cause d'abord (_famine_still).
        self.hunger_told = [cause] + [bid for bid in dying + [b for _rank, b in found] if bid != cause]
        if begun:
            self.hunger_dying = cause
        return cause

    def _deaths_next_week(self, bid) -> bool:
        """Les premiers morts de cette bande viennent la semaine d'apres (sa
        prevision : des morts, vide dans HUNGER_TOLD_BEFORE semaine au plus),
        ils n'ont pas commence : l'arret de maintenant est celui de ses morts
        (_hunger_warning, « told »)."""
        band = self.state.bands.get(bid)
        if band is None or band.village or band.famine_tick >= self.state.tick_count - 1:
            return False
        prov = (objectifs.band_food(self.state, band) or {}).get("prov") or {}
        out = prov.get("out")
        return bool(prov.get("dead")) and out is not None and out <= HUNGER_TOLD_BEFORE

    def _hunger_dead(self, band) -> int:
        """Les morts que prevoit la fiche de la bande (objectifs.band_food :
        la meme prevision que la colonne de gauche), 0 sans prevision ; un
        village : 0 (sa disette se dit autrement)."""
        if band.village:
            return 0
        view = objectifs.band_food(self.state, band)
        return int(((view or {}).get("prov") or {}).get("dead") or 0)

    def _hungry(self, band) -> bool:
        """LA FAIM QUI VA TUER la menace (objectifs.hunger_alarm ; un village :
        sa disette), geste ou non."""
        return bool(objectifs.hunger_alarm(self.state, band))

    def _hunger_rank(self, band):
        """(le rang, la semaine ou la reserve se vide) d'une bande que la faim
        qui va tuer menace (objectifs.hunger_alarm), qu'un geste la sauve ou
        non (2026-12-12, tour 8 quater) ; None sinon (_hunger_warning). « À la
        limite » sans un mort prevu n'est pas une alarme (une gene : l'alerte
        orange de la colonne le dit ; 2026-12-11, tour 8)."""
        state = self.state
        if not self._hungry(band):
            return None
        alarm = objectifs.hunger_alarm(state, band)
        if band.village:
            if not objectifs.village_tips(state, band.tribe_id):
                return None
            return (0 if alarm == "tue" else 1, 0.0)
        # L'ANNONCE, GESTE OU NON (2026-12-12, tour 8 quater ; le testeur de
        # non-regression, partie_an6 : en 0.35.0, une faim « aucun geste
        # sûr » arretait le temps a son annonce ; depuis le tour 8, jamais :
        # 65 morts a la vitesse 5 sans un arret) : le joueur sait, et peut
        # chercher (scinder a la main, marcher) ; la bulle dit le geste, ou
        # les morts a venir (_pause_hint).
        prov = (objectifs.band_food(state, band) or {}).get("prov") or {}
        out = prov.get("out")
        return (0 if alarm == "tue" else 1, float(out) if out is not None else 999.0)

    def hunger_gestures(self, band) -> list:
        """Les gestes du plan d'hiver qui sauvent cette bande (situations.
        plan_of, sans « gardez-la ici » : le geste des autres)."""
        return [tip for tip in situations.plan_of(self.state, band) if tip.get("kind") != "rester"]

    def _week_picture(self):
        """L'IMAGE DE LA SEMAINE FINIE (sim.TickRunner.tail : elle fait
        partie de la semaine, avant _week_done) : la barre, la fiche, la
        colonne de gauche et les nouvelles de la semaine finie. Elle se prend
        EN MORCEAUX, dans le budget du calcul des images qui suivent
        (Renderer.remember_week_steps ; d'un coup, elle faisait la saccade de
        chaque fin de semaine, 2026-12-08, cinquieme tour) ; en attendant,
        l'ecran garde ses dernieres valeurs (screen_held). Les nouvelles de la
        semaine finie viennent avec son image (_week_taken)."""
        self._seq_taking = log_of(self.state, self.state.viewer).seq
        hold_screen(self.state)
        return self.renderer.remember_week_steps(self.state, self.selected), self._week_taken

    def _week_taken(self, _result=None) -> None:
        """L'image de la semaine finie est prise (remember_week_steps) :
        l'ecran la montre toute a la fois, et ses nouvelles avec elle."""
        self.state.__dict__.pop("_screen_hold", None)
        self.week_seq = getattr(self, "_seq_taking", self.week_seq)

    def _week_undone(self) -> None:
        """La semaine commencee s'est defaite (le temps arrete au milieu :
        sim.TickRunner._undo) : l'ecran montrait la semaine d'avant, il la
        garde ; son image a moitie prise s'oublie ; ce qu'elle avait
        decouvert attend qu'elle se refasse (Renderer.week_undone)."""
        self.state.__dict__.pop("_screen_hold", None)
        self.renderer.week_undone()

    def _learnable_news(self) -> None:
        """UN SAVOIR A PORTEE SE DIT (2026-12-08, quatrieme tour : une partie
        neuve n'a aucun savoir possible ; le premier le devient vers la
        semaine 7 et rien ne le disait fort : le testeur a perdu 38 semaines).
        Un savoir devient possible et rien n'est a l'etude : une nouvelle,
        tout de suite ("Un savoir est à votre portée : Cueillette..."), qui
        ouvre l'arbre d'un clic, et l'alerte de la colonne de gauche ("Aucun
        savoir à l'étude", prise a la meme fin de semaine). Le temps ne
        s'arrete pas (il n'a dit oui que pour les decisions et la famine). Un
        savoir qui vient de finir le dit deja (_research_news)."""
        now = self._learnable_now()
        fresh, self.learnable_seen = now - self.learnable_seen, now
        viewer = self.state.viewer
        if not fresh or not objectifs.research_idle(self.state, viewer):
            return
        if self.learning_seen and self._learning_now() != self.learning_seen:
            return
        if any(t.get("action") == "tab_savoirs" for t in self.toasts):
            return
        order = [t for t in objectifs.next_techs(self.state, viewer, n=len(now)) if t in fresh]
        names = [tech.TECHS[t].name for t in order if t in tech.TECHS][:3]
        if not names:
            return
        text = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " ou " + names[-1]
        more = len(fresh) - len(names)
        head = (f"Un savoir est à votre portée : {text}." if len(names) == 1 else f"Des savoirs sont à votre portée : {text}")
        if len(names) > 1:
            head += f" (et {more} autre{'s' if more > 1 else ''})." if more > 0 else "."
        said = f"{head} Rien n'est à l'étude : choisissez-en un (T, ou clic ici)."
        # Un nouveau choix, rien a l'etude : l'arret de la recherche (PAUSE_PREFS).
        self.research_due = True
        self.toasts.append({"text": said, "age": 0.0, "seq": -1, "hex": None, "combat": False, "kind": LogKind.DECOUVERTE.value,
                            "key": None, "texts": [said], "life": RESEARCH_TOAST_LIFE, "action": "tab_savoirs"})
        self.toasts = keep_toasts(self.toasts)

    def _deposit_news(self) -> None:
        """LE MOMENT DE DEPOSER SE DIT (2026-12-11, tour 8 bis, le testeur A :
        le conseil « sa réserve pleine, déposez le reste » ne disait pas quand
        elle l'etait). A la fin d'une semaine, une bande dont le conseil dit
        Deposer vient d'avoir sa reserve pleine (objectifs.deposit_now) : une
        nouvelle, une fois, qui y mene d'un clic ; le bouton de la fiche
        s'allume (render). Le temps ne s'arrete pas."""
        ready = set()
        for band in self.state.bands.values():
            if band.tribe_id == self.state.viewer and band.population > 0 and not band.village and band.kind != "armee":
                if objectifs.deposit_now(self.state, band):
                    ready.add(band.id)
        seen = getattr(self, "deposit_seen", None)
        self.deposit_seen = ready
        if seen is None:
            return
        for bid in sorted(ready - seen):
            band = self.state.bands[bid]
            who = band.leader.name if band.leader is not None else f"bande {band.id}"
            said = f"Réserve pleine ({who}) : Déposer (K) garde le reste pour l'hiver."
            self.toasts.append({"text": said, "age": 0.0, "seq": -1, "hex": band.position, "combat": False,
                                "kind": LogKind.SURVIE.value, "key": None, "texts": [said]})
        self.toasts = keep_toasts(self.toasts)

    def _split_follow(self) -> None:
        """APRES SCINDER SUR CONSEIL, LA MOITIE QUI PART (2026-12-10, tour 7) :
        la moitie choisie est celle que le conseil envoyait (MapInput.
        band_action) ; le plan refait apres la scission la confirme. S'il
        envoie l'autre (la partie a change entre les deux), la fiche passe a
        celle qui part, une fois, si le joueur n'a rien choisi d'autre."""
        got = self.split_follow
        if got is None or situations.plan_rev(self.state) == got[1]:
            return
        self.split_follow = None
        pair, bands = got[0], self.state.bands
        if self.selected not in pair or any(i not in bands for i in pair):
            return
        other = pair[1] if self.selected == pair[0] else pair[0]
        if bands[self.selected].path:
            # Elle marche deja a son repere (le geste du conseil :
            # situations.split_orders, 2026-12-12, tour 8 ter) : c'est elle.
            return
        going = ("lieu", "site")
        mine = next(iter(situations.plan_of(self.state, bands[self.selected])), None)
        theirs = next(iter(situations.plan_of(self.state, bands[other])), None)
        if (mine is None or mine.get("kind") not in going) and theirs is not None and theirs.get("kind") in going:
            self.selected = other

    def _live_news(self) -> None:
        """LA NOUVELLE D'UN RISQUE QUI COMPTE LES SEMAINES (2026-12-08,
        troisieme tour, le testeur : "Risque : la disette... epuises dans
        environ 34 semaines", ecrite a la semaine 17, encore a l'ecran a la
        semaine 32, quand la fiche disait 19 ; a la vitesse 5, quinze semaines
        passent pendant qu'une nouvelle se lit). A la fin de chaque semaine,
        elle dit le delai du jour (situations.disette_shown : la prevision de
        l'ecran, celle de la fiche), ou elle s'en va si le risque n'y est
        plus. Le journal garde la ligne datee : c'est l'histoire."""
        for toast in [t for t in self.toasts if t.get("live") == "disette"]:
            if not self._disette_words(toast):
                self.toasts = [t for t in self.toasts if t is not toast]

    def _disette_words(self, toast) -> bool:
        """La nouvelle « Disette » en une ligne qui tient (situations.
        disette_news : ses formes, la plus courte « Disette : 2 bandes, −24 » ;
        Renderer.draw_toasts prend la premiere qui tient), le detail bande par
        bande dans la bulle (2026-12-10, tour 7 ; 2026-12-12, le testeur de
        non-regression 2 : coupee par « … » des deux bandes). False : plus de
        risque."""
        forms, text = situations.disette_news(self.state, self.state.viewer)
        if not text:
            return False
        toast["text"] = forms[0]
        toast["forms"] = forms
        toast["texts"] = [forms[0]]
        toast["tip"] = text
        return True

    def _news_truth(self) -> None:
        """UNE NOUVELLE QUI DIT UN ETAT NE MENT PAS (2026-12-08, cinquieme
        tour, le testeur : "À décider : Le grand troupeau" restait apres la
        decision, en pause, ou les nouvelles ne vieillissent pas ; "Risque :
        la disette" a cote de "La crise est surmontée ... Tout redevient comme
        avant"). A chaque image, en pause aussi : la carte decidee (ou decidee
        d'office), "À décider" s'en va ; le risque passe (situations.risks_of),
        "Risque" s'en va ; la base des nombres choisie, son rappel s'en va ; la
        crise surmontee dont le risque revient ne dit plus "Tout redevient
        comme avant". Le journal garde les lignes datees : c'est l'histoire."""
        st, me = self.state, self.state.viewer
        live = [t for t in self.toasts if t.get("live") in ("decider", "risque", "fin", "base")]
        if not live:
            return
        titles = {ev.title for p in events.pending(st, me) if (ev := events.EVENTS.get(p.event_id)) is not None}
        risks = {situations.SPECS[sid].name.lower() for sid, _text in situations.risks_of(st, me) if sid in situations.SPECS}
        tribe = st.tribes.get(me)
        gone = []
        for toast in live:
            text, kind = toast["text"], toast["live"]
            if kind == "decider" and toast.get("title", text[len(DECIDE_NEWS):].rstrip(".")) not in titles:
                gone.append(toast)
            elif kind == "risque" and text[len(RISK_NEWS):].split(".", 1)[0] not in risks:
                gone.append(toast)
            elif kind == "base" and (tribe is None or tribe.base):
                gone.append(toast)
            elif kind == "fin" and CRISIS_OVER_TAIL in text:
                name = text[len(CRISIS_OVER):text.index(CRISIS_OVER_TAIL)]
                if name in risks or any(t.get("live") == "disette" for t in self.toasts if name in t["text"]):
                    toast["text"] = f"{CRISIS_OVER}{name}{CRISIS_OVER_TAIL} pour un temps ; son risque revient déjà."
                    toast["texts"] = [toast["text"]]
                    toast["live"] = None
        if gone:
            self.toasts = [t for t in self.toasts if not any(t is g for g in gone)]

    def _season_news(self) -> None:
        """LA SAISON QUI ARRIVE LA OU EST LA BANDE (2026-12-08, troisieme
        tour). La barre dit la saison de la bande (render.Renderer.hud_season :
        la bande choisie, sinon celle du chef) ; quand elle change pour la
        MEME bande (la saison l'a gagnee, ou elle a marche jusqu'a elle), une
        nouvelle le dit, et un clic y mene. Choisir une autre bande ne dit
        rien. Entre deux semaines seulement, comme la barre et le journal."""
        if "_mid_step" in self.state.__dict__:
            return
        band = self.renderer.finder_band(self.state, self.selected)
        if band is None:
            self.season_seen = None
            return
        here = self.state.world.hex_season(band.position)
        seen = self.season_seen
        self.season_seen = (band.id, here)
        if seen is None or seen[0] != band.id or seen[1] is here:
            return
        # "C'est l'hiver la ou est la bande d'Ilta" : vrai quand la saison
        # arrive comme quand la bande marche jusqu'a elle (ou en revient).
        text = f"C'est {SEASON_THE[here]} {band_place_fr(self.state, band)}."
        self.toasts.append({"text": text, "age": 0.0, "seq": -1, "hex": band.position, "combat": False, "kind": "saison", "key": None, "texts": [text]})
        self.toasts = keep_toasts(self.toasts)

    def _pause_reason(self) -> str:
        """Ce que dit l'etiquette de la pause : pourquoi le temps s'est
        arrete seul ("décision", "faim", "décision + faim"), sinon "" (le joueur l'a
        arrete ; ou la carte qui l'avait arrete est decidee)."""
        mid = "_mid_step" in self.state.__dict__ or "_screen_hold" in self.state.__dict__
        if self.state.clock.paused and self.mp is None and not mid:
            # Une carte venue le temps arrete (un ordre, une decision du
            # joueur) : il l'a vue venir, elle n'arretera pas le temps. Pas
            # celle d'une semaine pas encore montree (sixieme tour).
            self.cards_seen = self._cards_now()
        why = self.pause_why
        if why is not None and not self.stop_wanted(why[0]):
            # L'arret qu'il vient d'enlever dans les Reglages : une pause
            # comme une autre, sans cause.
            why = self.pause_why = None
        if why is None or not self.state.clock.paused:
            self.pause_why = None
            if not self.state.clock.paused:
                # Le temps repart : la famine venue avec la carte a ete dite
                # (« décision + faim ») ; elle n'arretera pas le temps une
                # seconde fois (une pause par cause ; 2026-12-09).
                self.famine_pending = None
            return ""
        if why[0] == "decision" and events.find(self.state, why[1]) is None:
            # La carte qui avait arrete le temps est decidee (2026-12-08,
            # quatrieme tour : le temps restait arrete, sans le dire) : il
            # repart, sauf si une autre carte est venue avec elle (elle garde
            # la pause) ou si une fenetre est ouverte. Une pause du joueur
            # (pause_why None) reste.
            waiting = sorted(self._cards_now() - self.cards_before_pause)
            if waiting:
                # La carte suivante devient la cause : pour le joueur, elle
                # ARRIVE maintenant ; la garde contre la reprise compte d'ici
                # (2026-12-08, cinquieme tour) ; sa derniere semaine, jamais
                # ouverte : elle s'ouvre (_open_unseen).
                self.pause_why = ("decision", waiting[-1])
                self._stop_arrives()
                self._open_unseen(waiting[-1])
                return self._pause_words()
            pending, self.famine_pending = self.famine_pending, None
            pending = self._famine_still(pending) if pending is not None and not mid else pending
            if pending is not None and self.mp is None:
                # Une famine venue avec la carte (_week_done) : a son tour.
                self.pause_why = ("famine", pending)
                self._stop_arrives()
                return self._pause_words()
            if self._research_waits():
                # La recherche qui attendait la carte : a son tour.
                self.research_due = False
                self.pause_why = ("recherche", None)
                self._stop_arrives()
                return self._pause_words()
            self.pause_why = None
            if self.mp is None and self.ui["event_open"] is None and self.ui["situation_open"] is None and not self.menu_open:
                self.state.clock.paused = False
            return ""
        if not mid and self.mp is None:
            # L'ETIQUETTE NE SURVIT PAS A SA CAUSE (2026-12-12, tour 8 ter ; le
            # testeur B : « Pause : faim » restait apres qu'un Scinder avait
            # fait partir l'alerte, jusqu'a la reprise). La faim qui avait
            # arrete le temps est partie (objectifs.hunger_alarm, la regle de
            # l'alerte) : la cause devient une autre bande dite a cet arret et
            # toujours menacee, sinon c'est une pause comme une autre (le
            # temps reste arrete : le joueur a peut-etre un autre ordre a
            # donner ; Espace relance). La faim qui attend une carte, pareil.
            if why[0] == "famine":
                cause = self._famine_still(why[1])
                if cause is None:
                    if self._research_waits():
                        # La recherche qui attendait : a son tour.
                        self.research_due = False
                        self.pause_why = ("recherche", None)
                        self._stop_arrives()
                        return self._pause_words()
                    self.pause_why = None
                    return ""
                if cause != why[1]:
                    self.pause_why = ("famine", cause)
            if self.famine_pending is not None:
                self.famine_pending = self._famine_still(self.famine_pending)
            if why[0] == "recherche" and not objectifs.research_idle(self.state, self.state.viewer):
                # UN SAVOIR CHOISI, comme une carte decidee : le temps reprend ;
                # l'arbre encore ouvert le garde arrete, et le fermer le relance
                # (_screen_pause, « Pause : savoirs »).
                cover = self.covering_screen()
                if cover is not None and self.stop_wanted("ecran"):
                    self.pause_why = ("ecran", cover)
                    self.screen_open, self.screen_paused = cover, True
                    return self._pause_words()
                self.pause_why = None
                if self.ui["event_open"] is None and self.ui["situation_open"] is None and not self.menu_open:
                    self.state.clock.paused = False
                return ""
        return self._pause_words()

    def _famine_still(self, bid):
        """La bande dont la faim arrete encore le temps : bid si sa faim la
        menace toujours (objectifs.hunger_alarm : celle de l'alerte et de la
        fiche), sinon une autre bande dite au meme arret (hunger_told) et
        toujours menacee ; None quand aucune ne l'est plus. Le nombre des
        autres (hunger_more : la bulle) suit."""
        told = [bid] + [b for b in self.hunger_told if b != bid]
        still = [b for b in told if (band := self.state.bands.get(b)) is not None and band.population > 0 and self._hungry(band)]
        self.hunger_more = max(0, len(still) - 1)
        if not still:
            return None
        if still[0] != bid and self.hunger_dying == bid:
            # Celle dont les morts commencaient n'est plus menacee.
            self.hunger_dying = None
        return still[0]

    def _pause_words(self) -> str:
        """Les mots de l'etiquette : la cause ; une famine qui attend la carte
        (famine_pending) s'y joint : "décision + faim" (2026-12-09, sixieme
        tour, le testeur : la famine de la meme semaine ne se disait pas)."""
        why = self.pause_why
        if why[0] == "ecran":
            return SCREEN_WORDS.get(why[1], "écran")
        words = PAUSE_WHY[why[0]]
        if why[0] == "decision" and self.famine_pending is not None:
            words += " + " + PAUSE_WHY["famine"]
        return words

    def _pause_who(self) -> str:
        """La bande dont la faim a arrete le temps, en mots ("Le clan de
        Nearsen"), pour la bulle de l'etiquette ; "" sinon."""
        why = self.pause_why
        if why is None or why[0] != "famine":
            return ""
        band = self.state.bands.get(why[1])
        return band_who_fr(self.state, band) if band is not None else ""

    def _pause_hint(self) -> str:
        """Le geste qui la sauve, en peu de mots (le premier du plan d'hiver :
        celui de sa fiche ; un village : rationner, acheter du grain), pour
        la bulle de l'etiquette ; "" sinon (_hunger_warning)."""
        why = self.pause_why
        if why is None or why[0] != "famine":
            return ""
        band = self.state.bands.get(why[1])
        if band is None:
            return ""
        if band.village:
            tips = objectifs.village_tips(self.state, band.tribe_id)
            return tips[0] if tips else ""
        tips = self.hunger_gestures(band)
        if tips:
            return tips[0].get("short") or situations.tip_head(tips[0]["text"])
        # Aucun geste ne la sauve toute (les morts commencent : tour 8 bis) :
        # combien la prevision en compte encore, une donnee.
        view = objectifs.band_food(self.state, band)
        prov = (view or {}).get("prov") or {}
        dead = prov.get("dead") or 0
        # Le meme moment que la pastille de la fiche (objectifs.food_chips) :
        # une bande qui meurt deja de faim, situations.starving_moment ; une
        # faim annoncee, situations.dead_moment (2026-12-12, tour 8 quater,
        # joue : l'annonce sans geste disait « −84 à venir », la fiche « −84
        # avant l'hiver »).
        starving = (view or {}).get("verdict") == "faim" or band.famine_tick >= self.state.tick_count - 1
        moment = situations.starving_moment(prov) if starving else situations.dead_moment(prov)
        return f"−{dead} {moment or 'à venir'}" if dead else ""

    def toast(self, text: str, combat: bool = False) -> None:
        self.toasts.append({"text": text, "age": 0.0, "seq": -1, "hex": None, "combat": combat})
        self.toasts = keep_toasts(self.toasts)

    def _learning_now(self):
        tribe = self.state.tribes.get(self.state.viewer)
        return tribe.learning if tribe is not None else None

    def _research_news(self) -> None:
        """LA RECHERCHE QUI S'ARRETE SE DIT (2026-12-08, deuxieme tour : un
        savoir fini, seul le bouton de la barre s'allumait ; le peuple perdait
        des dizaines de semaines de points). Le savoir a l'etude vient de
        finir (ou de s'arreter) et rien d'autre n'est choisi : sa nouvelle
        (celle du journal) dit que la recherche attend et ce qu'on peut
        apprendre, reste RESEARCH_TOAST_LIFE secondes et ouvre l'arbre d'un
        clic ; la colonne de gauche le garde tant que rien n'est choisi
        (objectifs : "Aucun savoir a l'etude"). Le temps ne s'arrete pas
        (une question posee au joueur). Un savoir choisi : la nouvelle qui
        appelait a choisir s'en va (elle a fait son oeuvre). Seulement entre
        deux semaines montrees (2026-12-09, sixieme tour : au milieu d'une
        semaine, "Savoir appris" venait avant que la barre ne dise la semaine,
        et une semaine defaite (sim.TickRunner._undo) le reprenait)."""
        if "_mid_step" in self.state.__dict__ or "_screen_hold" in self.state.__dict__:
            return
        before, now = self.learning_seen, self._learning_now()
        self.learning_seen = now
        if now and now != before:
            self.toasts = [t for t in self.toasts if t.get("action") != "tab_savoirs"]
            self.research_due = False
            return
        if not before or now == before or not objectifs.research_idle(self.state, self.state.viewer):
            return
        # L'arret de la recherche (PAUSE_PREFS « recherche ») : a cette fin de
        # semaine, ou apres l'arret qui la prend (_week_pauses, _pause_reason).
        self.research_due = True
        tribe = self.state.tribes[self.state.viewer]
        name = tech.TECHS[before].name if before in tech.TECHS else ""
        head = f"Savoir appris : {name}." if before in tribe.knowledge else f"{name} n'est plus à l'étude."
        call = "Rien n'est à l'étude : choisissez le suivant (T, ou clic ici). " + objectifs.next_line(self.state, self.state.viewer)
        # La nouvelle du journal qui nomme ce savoir (learning : "Nouveau
        # savoir : ..."), sinon une nouvelle a elle.
        toast = next((t for t in reversed(self.toasts) if t.get("kind") == LogKind.DECOUVERTE.value and name and name in t["text"]), None)
        if toast is None:
            toast = {"text": head, "age": 0.0, "seq": -1, "hex": None, "combat": False, "kind": LogKind.DECOUVERTE.value, "key": None, "texts": [head]}
            self.toasts.append(toast)
            self.toasts = keep_toasts(self.toasts)
        said = toast["text"].rstrip()
        said += "" if said.endswith((".", "!", "?", ")")) else "."
        toast.update(text=f"{said} {call}", age=0.0, life=RESEARCH_TOAST_LIFE, action="tab_savoirs", key=None)

    def _march_hover(self, hx, aim=None) -> list:
        band = self.state.bands.get(self.selected) if self.selected is not None else None
        if hx is None or band is None or band.tribe_id != self.state.viewer:
            self._go_seen = None
            # Plus de lieu sous la souris : l'image de la semaine ne le refait
            # plus (Renderer.remember_week_steps).
            self.state.__dict__.pop("_march_last", None)
            return []
        seen = getattr(self, "_go_seen", None)
        if seen is None or seen[0] != (band.id, hx):
            self._go_seen = ((band.id, hx), self.now)
            return []
        if self.now - seen[1] < HOVER_GO_REST:
            return []
        return objectifs.march_chips(self.state, band, hx, aim)

    def show_place(self, where) -> None:
        """Montrer un lieu (une nouvelle, une alerte, une bataille) : la camera
        y glisse, sans saut, et le pose dans la carte libre, jamais sous un
        panneau (partie_ecrans.ScreenClicks.look_hex_free)."""
        if where is None:
            return
        self.look_hex_free(where)
        mark = fight_at(self.state, where)
        if mark is not None:
            self.open_fight = mark
        else:
            self.pinned_hex = where if hex_inspect(self.state, where) is not None else None

    def warm_screens(self) -> None:
        """L'ARBRE DES SAVOIRS PEINT D'AVANCE, SOUS L'ECRAN DE CHARGEMENT
        (2026-12-11, tour 8 bis ; les deux testeurs : une image de 127 et de
        165 ms a l'ouverture des Savoirs, 84 ms ici : la toile de l'arbre et
        tous ses textes, d'un bloc, render_tech._canvas). app.play l'appelle
        une fois, avant la premiere image : l'arbre se dessine sur une surface
        a part, comme a sa premiere ouverture. Ouvert la meme semaine, il pose
        la toile deja peinte ; plus tard, il ne refait que ses dessins (ses
        textes sont gardes : theme.render). Rien ne change a l'ecran ni a la
        partie (side_hits rendu tel quel ; ui copie)."""
        r = self.renderer
        screen, hits = r.screen, getattr(r, "side_hits", None)
        ui = {k: v for k, v in self.ui.items() if k != "tech_cam"}
        # Comme open_savoirs l'ouvrira : sur le savoir qui attend, s'il y en a.
        ready = objectifs.next_techs(self.state) if objectifs.research_idle(self.state) else []
        pick = ready[0] if ready else self.tech_pick
        if ready:
            w, _h = screen.get_size()
            ui["tech_tab"] = "arbre"
            ui["tech_cam"] = render_tech.focus_cam(self.state, w, screen.get_height(), focus=pick, aside=render_tutoriel.aside_width(self.ui, w))
        try:
            r.screen = pygame.Surface(screen.get_size(), 0, screen)
            r.draw_side(self.state, "savoirs", tech_pick=pick, ui=ui)
        finally:
            r.screen = screen
            r.side_hits = hits

    def run(self) -> tuple[str, str]:
        while True:
            dt = self.cadence.tick(self.clock) / 1000.0
            # Le debut du travail de l'image (les evenements compris) : la
            # simulation prend ce qui reste apres le dessin (_frame).
            self.frame_t0 = time.perf_counter()
            self.now += dt
            self.sw, self.sh = self.screen.get_size()
            # L'ecran ne fait jamais le plan d'hiver d'un coup (_plan_frame).
            self.state.__dict__["_plan_later"] = True
            for event in pygame.event.get():
                out = self._on_event(event)
                if out is not None:
                    return out
            # La musique de guerre : elle monte quand la guerre vous touche.
            self.director.update(self.state, dt)
            out = self._frame(dt)
            if out is not None:
                return out

    def still_start(self, pos) -> None:
        """La partie s'ouvre sous une souris restee la (app.play) : ni la bulle
        du lieu (hover_quiet) ni celle d'une chose de l'interface
        (theme.hold_tips) avant qu'elle bouge de HOVER_QUIET_PX pixels."""
        self.hover_quiet = tuple(pos)
        self._hover_was = (tuple(pos), True)
        theme.hold_tips(tuple(pos), HOVER_QUIET_PX)
        # Tout l'ecran s'est ouvert sous elle (2026-12-12, tour 8 quater, joue :
        # la souris laissee sur « Continuer » allumait l'alerte de la colonne
        # dessous, et un second clic par reflexe la prenait) : rien ne
        # s'allume, aucun clic n'est pris avant qu'elle bouge (fenetres).
        fenetres.hold_still("start", pos)

    def event_still_click(self, event) -> bool:
        """LA CARTE OUVERTE SEULE SOUS UNE SOURIS IMMOBILE (ui["event_still"] :
        la souris a son ouverture, partie_ecrans.open_event ; 2026-12-12, tour
        8 ter). La souris qui s'en eloigne de plus de HOVER_QUIET_PX pixels la
        libere pour de bon (sa position, pas un evenement de mouvement : un
        mouvement de distance nulle ne compte pas). Un clic gauche sur la
        carte avant cela n'a pas vise la carte : True (il ne fait rien ; une
        nouvelle, une fois, dit de bouger la souris)."""
        still = self.ui.get("event_still")
        if still is None or not hasattr(event, "pos"):
            return False
        if abs(event.pos[0] - still[0]) + abs(event.pos[1] - still[1]) > HOVER_QUIET_PX:
            self.ui["event_still"] = None
            return False
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return False
        lay = self.renderer.event_hits.get("modal") if isinstance(self.renderer.event_hits, dict) else None
        if lay is None or not partie_carte.in_rect(lay["box"], *event.pos):
            return False
        # LA OU ON REGARDE (2026-12-12, tour 8 quater, le testeur A : la
        # nouvelle arrivait en bas a droite, a 500 pixels de la carte) : une
        # note collee a la souris (theme.mouse_note), a chaque clic perdu.
        self.ui["event_still_told"] = True
        theme.mouse_note(STILL_CARD_NOTE, event.pos)
        return True

    def _on_event(self, event):
        """Un evenement (touche, souris, fenetre) ; rend ("menu"|"quit", message)
        pour quitter la partie, sinon None."""
        if event.type == pygame.QUIT:
            self.leave()
            return "quit", ""
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN, pygame.MOUSEWHEEL):
            self.tuto_other(event)
            # Un geste depuis l'arret venu seul (STOP_TOLD) : avant le clic
            # lui-meme (le bouton de la pause relance alors).
            self.acted(event)
        if event.type == pygame.KEYUP:
            # Une fleche relachee : la vue s'arrete (partie_carte.PAN_KEYS).
            self.held.discard(event.key)
            return None
        if event.type == pygame.WINDOWFOCUSLOST:
            # La fenetre perd la main (Alt+Tab) : on ne recoit plus les
            # relachements ; rien ne reste tenu.
            self.held.clear()
            self.end_drag(fling=False)
            self.end_window_drag()
            self.left_press = None
            self.right_press = None
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3) and not self.settings.open and fenetres.still_click(event.pos):
            # CE QUI S'EST OUVERT SOUS LA SOURIS IMMOBILE (une fenetre, une
            # carte, la fiche de la bande, le menu ; fenetres.hold_still ;
            # 2026-12-12, tour 8 quater, le testeur A : la carte ouverte par
            # E, un choix allume, le clic sans bouger pris) : ce clic ne l'a
            # pas visee ; la note, a la souris, dit de la bouger.
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # UN CLIC FAIT, LA BULLE DE CE QU'IL A CLIQUE SE TAIT jusqu'a ce que
            # la souris bouge (2026-12-12, tour 8 quater ; joue en 1920 x 1080 :
            # « Choisir un savoir » clique, sa bulle « Clic : l'arbre des
            # savoirs » revenait sur le haut de l'arbre qu'il venait d'ouvrir) :
            # elle disait ce qui vient d'etre fait (theme.hold_tips). Une bulle
            # qui dit autre chose apres le clic (le repere d'une bande qu'il a
            # choisie : « Clic ou Tab : y aller ») s'ouvre : same.
            theme.hold_tips(event.pos, same=[lines for _r, lines in theme.tips_seen()])
        if self.window_grab(event):
            # La barre d'une fenetre (fenetres.py) : la saisir, la promener,
            # la poser ; rien d'autre (ni la carte, ni un ordre).
            return None
        if event.type == pygame.MOUSEBUTTONUP and (self.menu_open or self.ui["event_open"] is not None or self.ui["found"] is not None):
            # Une fenetre s'est ouverte pendant un glissement (Echap, E, V) :
            # elle avale le relachement ; la carte ne doit pas rester collee a
            # la souris (2026-11-27).
            if event.button == self.drag_button:
                self.end_drag(fling=False)
            if event.button == 3:
                self.right_press = None
            if event.button == 1:
                self.slider_drag = None
                self.left_press = None
            if event.button == self.tech_drag:
                self.tech_drag = 0
        if self.settings.handle(self.renderer, event):
            return None
        elif event.type == pygame.KEYDOWN and self.chat_text is not None:
            # La discussion (multijoueur) : Entree envoie, Echap renonce.
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.chat_text.strip():
                    self.mp.say(self.chat_text)
                self.chat_text = None
            elif event.key == pygame.K_ESCAPE:
                self.chat_text = None
            elif event.key == pygame.K_BACKSPACE:
                self.chat_text = self.chat_text[:-1]
            elif event.unicode and event.unicode.isprintable() and len(self.chat_text) < 160:
                self.chat_text += event.unicode
            return None
        elif event.type == pygame.KEYDOWN and self.mp is not None and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and not self.menu_open:
            self.chat_text = ""
            return None
        elif event.type == pygame.KEYDOWN:
            return self._on_key(event)
        elif event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
            self.renderer.screen = self.screen
        elif self.menu_open:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                choice = menu_hit(self.renderer.menu_hits, event.pos[0], event.pos[1])
                if choice == "reprendre":
                    self.menu_open = False
                elif choice == "sauvegarder":
                    if self.mp is not None and self.mp.role != "host":
                        self.toast("C'est l'hôte qui sauvegarde la partie.")
                    else:
                        self.persist(ok="Partie sauvegardée.")
                elif choice == "copie":
                    if self.mp is not None:
                        self.toast("À plusieurs, c'est l'hôte qui garde la partie : pas de copie.")
                    else:
                        # Une copie a cote (Charger une partie) ; on continue
                        # de jouer dans la sauvegarde de cette partie (le
                        # meme texte, ecrit dans les deux fichiers).
                        self.persist(also=new_save_path(), ok=f"Copie enregistrée (an {self.state.clock.year}) : menu principal, Charger une partie.")
                elif choice == "reglages":
                    self.settings.show()
                elif choice == "principal":
                    self.leave()
                    return "menu", ""
                elif choice == "quitter":
                    self.leave()
                    return "quit", ""
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.window_time_free() and self.bar_time_click(*event.pos):
            return None
        elif self.ui["event_open"] is not None:
            if self.event_still_click(event):
                # La carte s'est ouverte seule sous la souris, et la souris n'a
                # pas bouge depuis (partie_ecrans.open_event) : ce clic n'a pas
                # vise la carte (une carte remise « Plus tard » qui se rouvre,
                # son bouton sous la souris). Ouverte par le joueur (E, sa
                # pastille), rien ne l'arrete.
                return None
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                lay = self.renderer.event_hits.get("modal") if isinstance(self.renderer.event_hits, dict) else None
                if lay is None:
                    self.close_event()
                    return None
                mx, my = event.pos
                cx, cy, cw, ch = lay["close"]
                if cx <= mx <= cx + cw and cy <= my <= cy + ch:
                    self.close_event()
                    return None
                see = lay.get("see")
                if see and see[0] <= mx <= see[0] + see[2] and see[1] <= my <= see[1] + see[3]:
                    self.see_event(self.ui["event_open"])
                    return None
                for i, (ox, oy, ow, oh) in lay["options"].items():
                    if ox <= mx <= ox + ow and oy <= my <= oy + oh:
                        uid = self.ui["event_open"]

                        def chosen(res, uid=uid):
                            if events.find(self.state, uid) is None:
                                if self.ui["event_open"] == uid:
                                    self.close_event()
                            else:
                                self.ui["answered"].discard(uid)
                                self.say(res)

                        if self.mp is not None:
                            # La reponse part chez l'hote : la carte se ferme deja.
                            self.ui["answered"].add(uid)
                            self.close_event()
                        self.issue(commands.make(self.me(), "event", uid, i), chosen)
                        break
        elif self.ui["situation_open"] is not None:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                hit = window_hit(self.renderer.situation_window, event.pos[0], event.pos[1])
                if hit != "box":
                    self.situation_click(hit)
        elif self.ui["found"] is not None:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.found_click(found_hit(self.renderer.found_hits, event.pos[0], event.pos[1]))
        elif event.type == pygame.MOUSEWHEEL:
            tlay = self.renderer.side_hits.get("tech") if self.side_panel == "savoirs" else None
            wx_, wy_ = pygame.mouse.get_pos()
            if tlay and tlay.get("numbers") is None and partie_carte.in_rect(tlay["view"], wx_, wy_):
                # La molette zoome l'arbre des savoirs, autour du curseur ; un
                # pave tactile donne des fractions de cran (precise_y).
                notches = getattr(event, "precise_y", 0.0) or event.y
                factor = TREE_ZOOM_STEP ** notches
                self.ui["tech_cam"] = zoom_at(tlay["cam"], tlay["view"], tlay["world"], wx_, wy_, factor)
                return None
            # Un pave tactile donne des fractions de cran (precise_y). Sur un
            # panneau, un ecran, une fiche : la molette fait defiler ce qui
            # defile (le journal, la liste des peuples) et ne touche JAMAIS la
            # carte (partie_ecrans.ScreenClicks.wheel_ui). Sinon elle zoome
            # VERS la souris, en douceur (partie_carte.MapInput.wheel_zoom).
            notches = getattr(event, "precise_y", 0.0) or event.y
            if self.wheel_ui(notches, wx_, wy_):
                return None
            self.wheel_zoom(notches, (wx_, wy_))
        elif event.type == pygame.MOUSEBUTTONDOWN:
            return self._on_click(event, defer=True)
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                self.slider_drag = None
                self.slider_sent = None
                self.ui["people_drag"] = None
            if event.button == 3 and self.right_press is not None:
                press, self.right_press = self.right_press, None
                ax, ay = press["at"]
                moved = abs(event.pos[0] - ax) + abs(event.pos[1] - ay)
                target = self.state.bands.get(press["target"]) if press["target"] else None
                if target is not None and moved <= partie_carte.CLICK_SLOP and target.population > 0:
                    self.order_raid(target)
            if event.button == self.drag_button:
                self.end_drag()
            if event.button == 1:
                # Un clic gauche sur la carte qui n'a pas glisse : son ordre.
                self.release_left()
            if event.button == self.tech_drag:
                if self.tech_drag == 1 and not self.tech_press["moved"] and self.tech_press["pick"]:
                    self.side_click(self.tech_press["pick"])
                self.tech_drag = 0
        elif event.type == pygame.MOUSEMOTION and self.ui.get("people_drag") is not None:
            # La poignee de la liste des peuples (render_peuples) suit la souris.
            info = getattr(self.renderer, "people_scroll_info", None)
            if info is not None and self.side_panel == "peuples":
                lay, n = info
                self.ui["people_scroll"] = people_top_at(lay, n, event.pos[1] - self.ui["people_drag"])
            else:
                self.ui["people_drag"] = None
        elif event.type == pygame.MOUSEMOTION and self.slider_drag:
            if self.renderer.treasury_hits:
                self.set_slider(self.slider_drag, render_treasury.slider_value(self.renderer.treasury_hits, self.slider_drag, event.pos[0]))
            else:
                self.slider_drag = None
        elif event.type == pygame.MOUSEMOTION and self.tech_drag:
            tlay = self.renderer.side_hits.get("tech")
            if tlay and self.side_panel == "savoirs":
                mx, my = event.pos
                ax, ay = self.tech_press["at"]
                if self.tech_drag != 1 or self.tech_press["moved"] or abs(mx - ax) + abs(my - ay) > 4:
                    self.tech_press["moved"] = True
                    self.ui["tech_cam"] = pan(tlay["cam"], tlay["view"], tlay["world"], mx - self.last_mouse[0], my - self.last_mouse[1])
                    self.renderer.side_hits["tech"]["cam"] = self.ui["tech_cam"]
                    self.last_mouse = (mx, my)
            else:
                self.tech_drag = 0
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            # Le point saisi reste sous la souris (globe.camera_holding).
            self.drag_to(event.pos)
        elif event.type == pygame.MOUSEMOTION and self.left_press is not None:
            # Le bouton gauche tenu sur la carte : un clic, ou un glisser ?
            self.press_moved(event.pos)

    def _frame(self, dt: float):
        """Une image (_frame_body). Pendant l'image, l'ecran ne fait jamais
        le plan d'hiver d'un coup : il garde l'ancien et le demande
        (situations.winter_plan "_plan_later") ; _plan_frame le fait en
        morceaux."""
        state = self.state
        later = state.__dict__.get("_plan_later")
        state.__dict__["_plan_later"] = True
        try:
            return self._frame_body(dt)
        finally:
            self._forecasts_held()
            if not later:
                state.__dict__.pop("_plan_later", None)

    def _forecasts_held(self) -> None:
        """La fin du dessin : les previsions gardees d'avant
        (bands.provisions) sont a refaire (_plan_frame) ; le temps du monde
        qui suit ne voit jamais "_forecast_work"."""
        work = self.state.__dict__.pop("_forecast_work", None)
        if work is not None:
            self._forecast_wanted |= work[1]

    def _plan_frame(self) -> None:
        """LE PLAN D'HIVER, EN MORCEAUX ENTRE DEUX IMAGES (2026-12-09, tour 6) :
        celui que l'ecran a demande (situations "_plan_wanted"), ce qui reste
        de l'image (PLAN_FRAME_TARGET), jamais pendant une semaine ni un travail du
        temps (sim.TickRunner.busy : la partie y bouge, et l'image de la
        semaine finie fait le plan elle-meme) ; si la partie a change entre
        deux morceaux (un ordre, une semaine : situations.plan_keys), il
        recommence. Fini, il est garde
        (situations.plan_steps) et l'ecran le montre a l'image suivante
        (situations.plan_rev). En pause apres un ordre : quelques images.
        D'ABORD LES PREVISIONS que le dessin a gardees d'avant (bands.
        SCREEN_FORECASTS : apres un ordre, celles de tout le peuple), une
        bande apres l'autre, en morceaux (bands.provisions_steps), CELLE DE LA
        BANDE CHOISIE D'ABORD (sa fiche ; 2026-12-10, tour 6 ter). PUIS CE QUE
        COUTERAIT D'Y ALLER, le lieu sous la souris (objectifs.
        march_chips_steps : un chemin et une prevision, 15 ms d'un bloc apres
        un clic sur la carte, la souris posee la)."""
        state = self.state
        self._plan_watch()
        if self.runner.busy:
            return
        start = time.perf_counter()
        spent = start - self.frame_t0 if self.frame_t0 is not None else 0.0
        if spent >= PLAN_REST_AFTER and self._plan_rests < PLAN_REST_MAX:
            self._plan_rests += 1
            return
        self._plan_rests = 0
        budget = min(PLAN_BUDGET_MAX, max(PLAN_BUDGET_MIN, PLAN_FRAME_TARGET - spent))
        while self._forecast_wanted or self._forecast_job is not None:
            if time.perf_counter() - start >= budget:
                return
            job = self._forecast_job
            if job is not None and job[0] is not state:
                # Une autre partie (chargee) : sa prevision ne sert plus.
                self._forecast_job = None
                continue
            if job is not None and job[3] != self._job_moment():
                # LA PARTIE A BOUGE ENTRE DEUX MORCEAUX (2026-12-10, tour 7 :
                # une semaine ou un ordre entre deux images ; Scinder, une
                # bande morte : « dictionary changed size during iteration »
                # dans bands.movers_steps) : elle se refait.
                self._forecast_wanted.add(job[2])
                self._forecast_job = None
                continue
            if job is None:
                bid = self.selected if self.selected in self._forecast_wanted else min(self._forecast_wanted)
                self._forecast_wanted.discard(bid)
                band = state.bands.get(bid)
                if band is None:
                    self._forecast_job = None
                    continue
                job = (state, _bands.provisions_steps(state, band), bid, self._job_moment())
            try:
                next(job[1])
                self._forecast_job = job
            except StopIteration:
                self._forecast_job = None
        while self._go_job is not None or state.__dict__.get("_march_wanted") is not None:
            if time.perf_counter() - start >= budget:
                return
            job = self._go_job
            if job is not None and job[0] is not state:
                self._go_job = None
                continue
            if job is not None and job[3] != self._job_moment():
                # La partie a bouge entre deux morceaux : il se refait.
                state.__dict__.setdefault("_march_wanted", job[2])
                self._go_job = None
                continue
            if job is None:
                bid, goal, aim = state.__dict__.pop("_march_wanted")
                band = state.bands.get(bid)
                if band is None:
                    continue
                job = (state, objectifs.march_chips_steps(state, band, goal, aim), (bid, goal, aim), self._job_moment())
            try:
                next(job[1])
                self._go_job = job
            except StopIteration:
                self._go_job = None
        if not self._card_reading_frame(start, budget):
            return
        job = self._plan_job
        if job is not None and job[0] is not state:
            job = None
        if job is None:
            wanted = state.__dict__.get("_plan_wanted")
            if not wanted:
                self._plan_job = None
                return
            tid = min(wanted)
            wanted.discard(tid)
            job = (state, tid, None, None)
        _st, tid, key, steps = job
        now = situations.plan_keys(state, tid)[0]
        if steps is None or now != key:
            if not situations.plan_due(state, tid):
                self._plan_job = None
                return
            steps = situations.plan_steps(state, tid, steady=True)
            job = (state, tid, now, steps)
        while time.perf_counter() - start < budget:
            try:
                next(steps)
            except StopIteration:
                job = None
                break
        self._plan_job = job

    def _card_reading_frame(self, start: float, budget: float) -> bool:
        """LA CARTE SE LIT D'AVANCE, EN MORCEAUX (2026-12-11, tour 8 ; le
        testeur A : 100 a 500 ms d'image figee a l'ouverture d'une carte, sa
        premiere image cherchant ses marches promises d'un bloc). Le temps
        arrete (une carte qui l'a arrete, ou le joueur) et aucune carte
        ouverte : la carte qui l'a arrete, sinon la plus pressee, se lit
        (events.reading_steps, puis render_panels._event_reading, que la
        fenetre relira sans rien refaire) ; la partie bouge entre deux
        morceaux (_job_moment) : on recommence. Rend False si le budget de
        l'image est pris. Une carte ouverte, le temps arrete : la sienne, si
        elle date d'avant (2026-12-20 : ouverte le temps tournant, puis
        Espace ; un ordre applique)."""
        state = self.state
        opened = self.ui["event_open"]
        if self.mp is not None or not state.clock.paused or (opened is not None and not self._card_held()):
            self._card_job = None
            if self.card_to_open is not None and (self.ui["event_open"] is not None or not state.clock.paused):
                self.card_to_open = None
            return True
        moment = self._job_moment()
        if opened is not None:
            self.card_to_open = None
        waiting = self.card_to_open
        if waiting is not None and events.find(state, waiting[0]) is None:
            waiting = self.card_to_open = None
        if waiting is not None and (not events.reading_heavy(state, events.find(state, waiting[0])) or render_panels.event_reading_ready(self.renderer, state, events.find(state, waiting[0]))):
            # Sa lecture est faite (ou n'a plus rien a chercher) : elle s'ouvre.
            self.card_to_open = None
            self.open_card_read(*waiting)
            return True
        job = self._card_job
        if job is not None and (job[0] is not state or job[4] != moment or events.find(state, job[1]) is None):
            job = self._card_job = None
        if job is not None and waiting is not None and job[1] != waiting[0]:
            job = self._card_job = None
        if job is not None and opened is not None and job[1] != opened:
            job = self._card_job = None
        if job is None:
            pend = events.pending(state, state.viewer)
            if not pend:
                return True
            why = self.pause_why
            cause = waiting[0] if waiting is not None else why[1] if why is not None and why[0] == "decision" else None
            if opened is not None:
                pend = [p for p in pend if p.uid == opened]
                if not pend:
                    return True
            order = sorted(pend, key=lambda p: (p.uid != cause, p.deadline, p.uid))
            inst = order[0]
            if not events.reading_heavy(state, inst) or render_panels.event_reading_ready(self.renderer, state, inst):
                return True
            memo: dict = {}
            job = self._card_job = (state, inst.uid, events.reading_steps(state, inst, memo), memo, moment)
        while time.perf_counter() - start < budget:
            try:
                next(job[2])
            except StopIteration:
                inst = events.find(state, job[1])
                if inst is not None:
                    self._card_read(inst.uid, job[3])
                self._card_job = None
                if waiting is not None and waiting[0] == job[1]:
                    self.card_to_open = None
                    self.open_card_read(*waiting)
                return True
        return False

    def _job_moment(self) -> tuple:
        """Ce qui, change entre deux morceaux d'une prevision ou d'un prix de
        marche, les defait (_plan_frame) : la semaine, ses pas, les bandes
        (Scinder, Reunir, une morte), leurs lieux et leurs marches."""
        st = self.state
        return (st.step, st.tick_count, len(st.sites), tuple((b.id, b.position, len(b.path)) for b in st.bands.values()))

    def _plan_watch(self) -> None:
        """En pause, le plan du joueur a refaire depuis PLAN_STALE_S : l'ancien
        se tait (situations.hide_old_plan)."""
        state = self.state
        tid = state.viewer
        held = (state.__dict__.get("_winter_plan") or {}).get(tid)
        if not state.clock.paused or held is None or not situations.plan_due(state, tid):
            self._plan_stale_t = None
            return
        now = time.perf_counter()
        if self._plan_stale_t is None:
            self._plan_stale_t = now
        elif now - self._plan_stale_t >= PLAN_STALE_S:
            situations.hide_old_plan(state, tid)

    def _frame_body(self, dt: float):
        """Une image : le temps (solo) ou l'hote (multijoueur), les nouvelles,
        ce que survole la souris, le dessin ; rend ("menu", message) pour
        quitter la partie, sinon None."""
        frame_start = time.perf_counter()
        if not self.menu_open:
            # Le menu ferme : sa garde de souris immobile s'en va avec lui
            # (fenetres.hold_still ; les fenetres oublient la leur d'elles-memes).
            fenetres.release_still("menu")
        # La camera : le zoom doux, l'elan, les fleches, le lieu demande.
        self.camera_step(dt)
        if self.state.last_trace:
            # Une erreur de la simulation (sim.tick_steps) : sa trace va dans
            # kora_erreur.txt, pour qu'on sache ou elle est nee.
            write_error(f"an {self.state.clock.year}, semaine {self.state.clock.week}\n\n{self.state.last_trace}")
            self.state.last_trace = None
        if self.mp is not None:
            # Le temps est a l'hote : il annonce les semaines, chacun les calcule.
            self.mp.pump(dt)
            if self.mp.state is not self.state:
                # Partie recopiee depuis l'hote (un ecart, un retour).
                self.state = self.mp.state
                self.last_log_seq = log_of(self.state, self.state.viewer).seq
                self.learning_seen = self._learning_now()
                self.renderer._layer_key = None
                if self.selected not in self.state.bands:
                    self.selected = None
            for then, res in self.mp.take_results():
                (then or self.say)(res)
            for text in self.mp.take_notes():
                self.toast(text)
            self.ui["answered"] = {u for u in self.ui["answered"] if events.find(self.state, u) is not None}
            if self.mp.ended:
                self.leave()
                return "menu", self.mp.ended
            if self.mp.role == "host" and self._autosave_due():
                self.persist()
                self.last_auto = self.state.tick_count
        else:
            # Le temps (sim.TickRunner) avance a la FIN de l'image, apres le
            # dessin (_advance_time). Arrete au milieu d'une semaine (Espace,
            # une carte ouverte) : elle se defait ici, avant que l'image ne
            # lise la partie (TickRunner.settle ; 2026-12-09, sixieme tour).
            # La sauvegarde automatique passe entre deux semaines (persist).
            # Un grand ecran ouvert a cette image arrete le temps d'abord.
            self._screen_pause()
            self.runner.settle()
            if self._autosave_due():
                self.persist()
                self.last_auto = self.state.tick_count
            self.selected = partie_carte.refresh_selection(self.state, self.selected)
        # LE DESSIN refait une prevision des vivres au plus (bands.
        # SCREEN_FORECASTS) ; pose apres le temps de l'hote (mp.pump) et
        # retire avant le notre (_forecasts_held, puis _advance_time) : la
        # partie ne le voit jamais.
        self.state.__dict__["_forecast_work"] = [0, set()]
        self._saved()
        self._settle_gc()
        if self.ui["event_open"] is not None and events.find(self.state, self.ui["event_open"]) is None:
            self.close_event()
        if self.ui["found"] is not None and self.ui["found"] not in self.state.bands:
            # Le temps passe pendant qu'on choisit (2026-12-20) : la bande qui
            # allait fonder n'est plus la (reunie, morte).
            self.close_found()
        self.selected = partie_carte.refresh_selection(self.state, self.selected)
        self._split_follow()
        # Une nouvelle sous la souris ne s'efface pas (2026-12-08, le testeur :
        # une nouvelle longue, ou coupee avec sa bulle, partait avant d'etre
        # lue) : elle reste entiere tant qu'on la lit.
        mx, my = pygame.mouse.get_pos()
        held = [t for (x, y, w, h), t, _lines in getattr(self.renderer, "toast_rects", []) if x <= mx < x + w and y <= my < y + h]
        # EN PAUSE, LES NOUVELLES NE VIEILLISSENT PAS (2026-12-08, quatrieme
        # tour : elles s'effacaient en moins de dix secondes, temps arrete,
        # et la bulle de "Pause : famine" y renvoyait). Les reponses a un
        # geste du joueur (Play.toast : "Partie sauvegardée.") vieillissent.
        # Elles finissent pourtant d'ARRIVER (2026-12-08, cinquieme tour, en
        # jouant : la nouvelle venue avec la pause restait decalee de 30
        # pixels, a mi-glissement, tout le temps de la pause) : TOAST_SETTLE.
        frozen = self.state.clock.paused or self.menu_open
        # Sans place pour elles (un panneau qui prend l'ecran, un grand ecran
        # dessus, le bloc plein : Renderer.draw_toasts), elles attendent.
        waiting = getattr(self.renderer, "toast_waiting", ())
        # LA PILE TENUE (la souris dessus, ou il y a un instant : render.
        # draw_toasts, layout.StackHold) : aucune nouvelle ne part, elles
        # s'arretent avant de s'effacer (2026-12-11, tour 8 bis, le testeur B :
        # la souris posee sur la pile, celles qui partaient laissaient des
        # trous, puis la pile redescendait d'un coup).
        stack_held = bool(getattr(self.renderer, "toasts_held", False))
        for t in self.toasts:
            if any(t is w for w in waiting):
                continue
            # Le glissement de son arrivee (Renderer.draw_toasts) : toujours.
            t["seen"] = t.get("seen", 0.0) + dt
            if any(t is k for k in held):
                t["age"] = min(t["age"], 3.0)
            elif stack_held:
                t["age"] = min(t["age"] + dt, max(0.0, t.get("life", TOAST_LIFE) - 1.05))
            elif not (frozen and t.get("kind")):
                t["age"] += dt
            elif t["age"] < TOAST_SETTLE:
                t["age"] = min(TOAST_SETTLE, t["age"] + dt)
        self.toasts = [t for t in self.toasts if t["age"] < t.get("life", TOAST_LIFE)]
        # Les nouvelles du journal des semaines FINIES seulement (2026-12-08) :
        # au milieu d'une semaine, la dalle "Famine : 1 mort" venait avant
        # que la fiche et la barre ne disent la semaine qui l'a amenee. Au
        # milieu d'une semaine, celles des semaines finies (week_seq, pris a
        # la fin de chaque semaine : _week_done) : a la vitesse 5, l'ecran ne
        # dessine presque jamais entre deux semaines, et les nouvelles
        # arrivaient dix semaines en retard (sa partie : "L'automne commence"
        # a la semaine 37 ; la barre et la fiche montrent alors la semaine
        # finie : Renderer.remember_week).
        news_log = log_of(self.state, self.state.viewer)
        # Pendant que l'image de la semaine finie se prend (screen_held), ses
        # nouvelles attendent avec elle (_week_taken).
        held = "_mid_step" in self.state.__dict__ or "_screen_hold" in self.state.__dict__
        upto = min(news_log.seq, self.week_seq) if held else news_log.seq
        if upto > self.last_log_seq:
            fresh = [e for e in news_log.entries if self.last_log_seq < e.seq <= upto]
            for entry in fresh:
                # Une nouvelle qui se repete (la famine de chaque semaine) :
                # la meme dalle se met a jour, elle ne s'empile pas.
                key = repeat_key(entry)
                same = next((t for t in self.toasts if t.get("key") == key), None)
                if same is not None:
                    same["texts"].append(shown_text(entry))
                    same.update(text=repeat_text(same["texts"]), age=0.0, seq=entry.seq, hex=entry.hex, tip=getattr(entry, "detail", ""))
                    if same.get("live") == "disette":
                        self._disette_words(same)
                    continue
                self.toasts.append(
                    {
                        "text": shown_text(entry),
                        "age": 0.0,
                        "seq": entry.seq,
                        "hex": entry.hex,
                        "combat": entry.kind is LogKind.COMBAT,
                        "kind": entry.kind.value,
                        "key": key,
                        "texts": [shown_text(entry)],
                        # Le detail, dans la bulle (log.LogEntry "detail").
                        "tip": getattr(entry, "detail", ""),
                        # Un etat qui dure (un risque, une carte a decider) : la
                        # nouvelle se tient a jour (_live_news, _news_truth).
                        "live": news_live(entry.text),
                    }
                )
                if self.toasts[-1]["live"] == "disette":
                    # Des sa venue, la ligne qui tient (la ligne du journal
                    # nomme chaque bande : coupee en bas a droite ; 2026-12-12).
                    self._disette_words(self.toasts[-1])
            self.last_log_seq = upto
            self.toasts = keep_toasts(self.toasts)
        self._research_news()
        self._season_news()
        # Une etape du chemin du premier village defaite (objectifs.take_news).
        for text, where in objectifs.take_news(self.state):
            self.toasts.append({"text": text, "age": 0.0, "seq": -1, "hex": where, "combat": False, "kind": LogKind.SURVIE.value, "key": None, "texts": [text], "life": 9.0})
            self.toasts = keep_toasts(self.toasts)
        self._news_truth()
        mx, my = pygame.mouse.get_pos()
        hover_info = None
        # Pendant un geste de la camera (glisser, zoom, elan), la case sous la
        # souris change a chaque image : on ne la lit pas (hex_inspect, plusieurs
        # ms), et la fiche epinglee garde sa lecture d'avant le geste.
        gesture = self.camera_busy()
        if self.pinned_hex is None:
            pin_info = None
        elif gesture and self._pin_seen is not None and self._pin_seen[0] == self.pinned_hex:
            pin_info = self._pin_seen[1]
        else:
            pin_info = shown_inspect(self.state, self.pinned_hex)
            self._pin_seen = (self.pinned_hex, pin_info)
        if self.ui["village_open"] is not None:
            vsite = self.state.sites.get(self.ui["village_open"])
            if vsite is None or vsite.kind != "village":
                self.ui["village_open"] = None
        blocked = (
            self.menu_open
            or self.ui["event_open"] is not None
            or self.ui["found"] is not None
            or self.ui["situation_open"] is not None
            or screens.under_mouse(self.renderer, self.ui, mx, my)
            or my < HUD_HEIGHT
            or band_card_hit(self.renderer.band_hits, mx, my) is not None
            or self.renderer.covered(mx, my)
        )
        # CE QUI PART DE SOUS UNE SOURIS IMMOBILE (2026-12-12, tour 8 ter, le
        # testeur B : une alerte partie de sous la souris, la bulle du lieu
        # s'ouvrait aussitot, sur les alertes de gauche) : la souris n'a pas
        # bouge, l'interface qu'elle survolait est partie ; il ne visait pas
        # la carte dessous : pas de bulle du lieu avant qu'elle bouge
        # (hover_quiet ; la regle d'une carte ouverte seule : event_still_click).
        on_ui = bool(blocked) or side_hit(self.renderer.side_hits, mx, my) is not None
        was = getattr(self, "_hover_was", None)
        if was is not None and was[0] == (mx, my) and was[1] and not on_ui:
            self.hover_quiet = (mx, my)
        self._hover_was = ((mx, my), on_ui)
        if not blocked and not gesture and side_hit(self.renderer.side_hits, mx, my) is None:
            gcx, gcy, focal, dist = view_params(self.zoom, self.sw, self.sh, HUD_HEIGHT)
            hx = pixel_to_hex_globe(mx, my, self.state.world, *self.cam(), gcx, gcy, focal, dist)
            # La souris sur le jeton d'une bande : la fiche dit SA case, et
            # le sol sous son point (2026-12-03, le testeur : un jeton se
            # dessine a son point, parfois pres du bord de sa case, et deux
            # jetons serres s'ecartent ; la fiche du chef decrivait la case
            # voisine, sans "Vous").
            token = partie_carte.token_at_pixel(self.state, mx, my, self.zoom, *self.cam(), self.sw, self.sh)
            go_hex, go_aim = hx, None
            if token is not None:
                hx = token[0].position
            elif hx is not None:
                # LE LIEU SOUS LA SOURIS (partie_carte.place_under : celui du
                # sol dessine ; 2026-12-11, tour 8 bis, le testeur B : la
                # bulle disait « Vallée », le clan envoye au meme pixel
                # arrivait sur la savane voisine). La bulle le decrit (son
                # nom, ses vivres), le clic y mene, la fiche le nommera.
                # Sous un jeton, SA case (tour 8 : le jeton cache le sol ;
                # la bulle, la fiche et ce qu'elles disent parlent du meme
                # lieu).
                go_hex, go_aim = self.aim_at(mx, my, hx)
                hx = go_hex
            if hx is not None:
                hover_info = shown_inspect(self.state, hx)
            if hover_info is not None:
                # CE QUE COUTERAIT D'Y ALLER (objectifs.march_chips ; 2026-12-09,
                # tour 6) : une de vos bandes choisie, la souris sur un lieu ;
                # cherche une fois la souris posee (HOVER_GO_REST : un chemin et
                # une prevision, pas a chaque case traversee).
                hover_info["go"] = self._march_hover(go_hex if token is None else None, go_aim)
                if hover_info["go"] and objectifs.advice_mark(self.state, self.state.bands[self.selected], go_hex) is not None:
                    hover_info["go_head"] = "Une moitié"
        quiet = getattr(self, "hover_quiet", None)
        if quiet is not None:
            # Apres un ordre de marche, la souris restee sur le but : pas de
            # bulle du lieu avant qu'elle bouge (MapInput.click_map).
            if abs(mx - quiet[0]) + abs(my - quiet[1]) > HOVER_QUIET_PX:
                self.hover_quiet = None
            else:
                hover_info = None
        # Une de vos bandes choisie, la souris sur un etranger : ce que
        # donnerait l'attaque (orders.attack_preview), a la place de la case.
        self.ui["attack_preview"] = None
        foe = self._foe_under(mx, my) if not blocked and side_hit(self.renderer.side_hits, mx, my) is None else None
        if foe is not None:
            self.ui["attack_preview"] = self._attack_preview(foe)
            if self.ui["attack_preview"] is not None:
                hover_info = None
        if self.ui["situation_open"] is not None and situations.find(self.state, self.ui["situation_open"]) is None:
            self.close_situation()
        # Le tutoriel : le geste de l'etape est-il fait ?
        tutoriel.guide_update(self, dt)
        # La camera tenue ou en route : la carte reste en image rapide (pas de
        # repeinture nette au milieu d'un geste ; Renderer._draw_sphere).
        self.renderer.camera_busy = gesture
        self.renderer.card_held = self._card_held()
        # Le temps passe sous une fenetre (une carte, une crise, la fondation) :
        # la barre du haut reste claire, et ses boutons du temps se cliquent.
        self.renderer.bar_free = self.window_time_free()
        # Pourquoi le temps s'est arrete seul (l'etiquette de la pause), et
        # quelle bande a faim (sa bulle).
        self.renderer.pause_why = self._pause_reason()
        # Arrete pour un grand ecran ouvert : sa bulle a elle (le mot de
        # l'etiquette, « décisions », n'est pas la cause « décision »).
        self.renderer.pause_screen = self.renderer.pause_why if self.pause_why is not None and self.pause_why[0] == "ecran" else ""
        self.renderer.pause_who = self._pause_who()
        self.renderer.pause_hint = self._pause_hint() if self.renderer.pause_who else ""
        self.renderer.pause_more = getattr(self, "hunger_more", 0) if self.renderer.pause_who else 0
        # La faim qui tue deja (« la faim tue » : _hunger_warning, les morts
        # commencent), pas celle qui s'annonce.
        dying = getattr(self, "hunger_dying", None)
        self.renderer.pause_dying = bool(self.renderer.pause_who) and dying is not None and self.pause_why is not None and self.pause_why[1] == dying
        # Ses premiers morts viennent la semaine d'apres (HUNGER_TOLD_BEFORE) :
        # cet arret est celui de ses morts, la bulle le dit (2026-12-12).
        self.renderer.pause_soon = bool(self.renderer.pause_who) and not self.renderer.pause_dying and self._deaths_next_week(self.pause_why[1])
        self.renderer.pause_guard = self._guard_left()
        # Arrete seul : depuis combien de secondes (le cadre qui bat :
        # Renderer._draw_stop_frame) ; un ecran ouvert par le joueur, non.
        stopped = self.mp is None and self.state.clock.paused and self.pause_why is not None and self.pause_why[0] != "ecran"
        # Redit par Espace (STOP_TOLD) : le cadre bat de nouveau.
        self.renderer.pause_since = max(0.0, self.now - max(self.auto_paused_at, self.stop_flash_at)) if stopped else None
        tag = self.renderer.hud_hits.get("pause_tag") if isinstance(self.renderer.hud_hits, dict) else None
        on_tag = stopped and tag is not None and partie_carte.in_rect(tag, *pygame.mouse.get_pos())
        if not on_tag:
            self.tag_since = None
        elif self.tag_since is None:
            self.tag_since = self.now
        if on_tag and not self.stop_acted and self.now - self.tag_since >= TAG_READ_S:
            # La souris POSEE sur l'etiquette (sa bulle dit la cause) : il l'a
            # vue. Une main qui la traverse en allant ailleurs, non (tour 8
            # bis, la partie jouee : la souris passait une image sur
            # l'etiquette en allant au bouton 5, et Espace relancait).
            self.stop_acted = True
        # « Espace encore : reprendre » (STOP_TOLD) : la touche qui a redit l'arret.
        self.renderer.pause_again = self.stop_told if stopped and self.pause_why[0] in STOP_TOLD else ""
        self.renderer.speed_resumes = SPEED_RESUMES
        # Le pas que tient chaque vitesse ici, et ce que coute une semaine
        # (sim.TickRunner.pace) ; en reseau, l'hote tient le temps.
        self.renderer.speed_pace = (self.runner.pace, self.runner.week_cost) if self.mp is None else None
        # Les marches glissent au meme pas (glisse.set_pace).
        glisse.set_pace(self.state, self.runner.pace if self.mp is None else None)
        # L'heure du joueur (Play.now) : les piles tenues sous la souris
        # (layout.StackHold) la comptent.
        self.renderer.ui_now = self.now
        # Lever le camp arme (partie_carte.camp_lift) : le bouton dit « Confirmer ? ».
        armed = getattr(self, "camp_armed", None)
        self.renderer.camp_armed = armed[0] if armed is not None and self.now - armed[1] <= partie_carte.CONFIRM_SECONDS else None
        # TRIBU SUIT LA BANDE CHOISIE (2026-12-11, tour 8 bis, le testeur A :
        # Tribu ouverte, Tab allait a la bande suivante, la ligne eclairee et
        # son detail restaient sur l'ancienne).
        chosen = self.state.bands.get(self.selected) if self.selected is not None else None
        if self.side_panel == "tribu" and chosen is not None and chosen.tribe_id == self.state.viewer:
            self.ui["tribe_pick"] = chosen.id
        # Les fenetres deplacees, celle qu'on tient ou survole (fenetres.py).
        self.window_frame()
        # La fiche du moteur (F3) se dessine SOUS les bulles de la barre
        # (Renderer.draw ; 2026-12-11, tour 8 : elle cachait celle du bouton 5).
        self.renderer.engine_rows = self.engine_lines() if self.show_engine else None
        for _again in range(2):
            self.renderer.draw(
                self.state,
                self.camera_x,
                self.camera_y,
                self.zoom,
                self.selected,
                self.menu_open,
                self.globe_yaw,
                self.globe_pitch,
                self.side_panel,
                self.log_filter,
                self.log_newest,
                self.toasts,
                hover_info,
                pin_info,
                self.tech_pick,
                self.open_fight,
                self.ui,
                globe_roll=self.globe_roll,
            )
            if not self._start_frame():
                break
        self._chosen_band_free()
        if self.mp is not None:
            render_menu.draw_mp_overlay(self.renderer, self.mp, self.state, self.chat_text)
        self.settings.draw(self.renderer)
        # La croix de deplacement sur une barre qui s'attrape (fenetres.cursor).
        fenetres.cursor((self.win_drag or {}).get("key") is not None or self.window_under_mouse() is not None)
        self.frame_ms = (time.perf_counter() - frame_start) * 1000.0
        self.frame_times = (self.frame_times + [self.frame_ms])[-60:]
        self.frame_gaps = (self.frame_gaps + [dt * 1000.0])[-60:]
        # Un texte coupe sous la souris : sa bulle, par-dessus tout (theme.end_frame).
        theme.end_frame(self.renderer.screen)
        self._remember_shields()
        pygame.display.flip()
        self._forecasts_held()
        self._plan_frame()
        self._tree_ahead()
        if self.mp is None:
            self._advance_time(dt, frame_start)

    def _tree_ahead(self) -> None:
        """L'ARBRE PEINT AVANT QU'ON L'OUVRE POUR CHOISIR (2026-12-12, tour 8
        ter ; le testeur B : 74 ms d'une image en ouvrant les Savoirs par
        « Choisir un savoir », l'an 5 ; 74 ms ici aussi, sa partie). La toile
        de l'arbre ne vaut que pour la semaine ou elle a ete peinte (render_
        tech._fingerprint : la semaine, les savoirs) ; warm_screens ne la
        peignait qu'au chargement, et la premiere ouverture d'une autre
        semaine la repeignait d'un bloc dans l'image qui ouvre. Quand rien
        n'est a l'etude (l'arbre va s'ouvrir : l'arret de la recherche, son
        alerte, le bouton de la barre), le temps arrete et la partie entre
        deux semaines, QUAND RIEN NE BOUGE : la souris posee, la carte
        immobile, la lueur de l'arret finie (render.STOP_FLASH) ; l'arbre se
        peint a part, une fois par semaine et par savoir (20 a 70 ms, sans
        rien a l'ecran qui saute ; l'ouverture qui suit : 12 ms). Le temps
        qui tourne, la souris ou la carte qui bougent : non (l'image
        sauterait)."""
        state = self.state
        if self.mp is not None or not state.clock.paused:
            self.tree_paused_at = None
            return
        mouse = pygame.mouse.get_pos()
        if self.tree_paused_at is None or self.tree_mouse != mouse:
            # Le temps vient de s'arreter, ou la souris bouge : on attend.
            self.tree_paused_at, self.tree_mouse = self.now, mouse
            return
        if self.now - self.tree_paused_at < TREE_AHEAD_AFTER or self.now - max(self.auto_paused_at, self.stop_flash_at) < STOP_FLASH:
            return
        if self.camera_busy() or self.covering_screen() is not None:
            return
        if "_mid_step" in state.__dict__ or "_screen_hold" in state.__dict__ or self.runner.busy:
            return
        if self._forecast_wanted or self._forecast_job is not None:
            # Le plan d'hiver se fait en morceaux : l'arbre attend.
            return
        tribe = state.tribes.get(state.viewer)
        if tribe is None or not objectifs.research_idle(state, state.viewer):
            return
        key = (id(state), state.tick_count, tribe.learning, len(tribe.knowledge), self.screen.get_size())
        if self.tree_ahead_key == key:
            return
        self.tree_ahead_key = key
        self.warm_screens()

    def _start_frame(self) -> bool:
        """LA VUE DE DEPART MONTRE LA BANDE (2026-12-11, tour 8 bis, le
        testeur B : au debut de la partie, le jeton pose au coin de sa propre
        fiche, jusqu'a la premiere marche). A la premiere image seulement (la
        fiche, la colonne, le tutoriel sont poses) : la bande choisie sous une
        fenetre, la vue se pose d'emblee la ou elle est dans la carte libre
        (look_band_free, sans glisser : c'est la vue de depart, pas la camera
        qui bouge seule). True : la vue a change, l'image se redessine."""
        if getattr(self, "_start_framed", False):
            return False
        self._start_framed = True
        band = self.state.bands.get(self.selected) if self.selected is not None else None
        spot = (getattr(self.renderer, "pawn_spots", None) or {}).get(band.id) if band is not None else None
        if spot is None or band.tribe_id != self.state.viewer:
            return False
        pawn = pawn_rect(spot)
        if not any(theme.overlap(pawn, o) for o in self.frame_obstacles()):
            return False
        self.look_band_free(band)
        if self.cam_goal is None:
            return False
        self.globe_yaw, self.globe_pitch = self.cam_goal
        self.cam_goal = None
        return True

    def _chosen_band_free(self) -> None:
        """LA BANDE CHOISIE NE RESTE JAMAIS SOUS SA FICHE (2026-12-12, tour 8
        quater ; le testeur A, deux fois sur deux : un clic sur la bande
        d'Ilta, posee juste au-dessus de la fiche ; la fiche venait a sa place
        fixe, la camera ne bougeait pas, la bande choisie et trois autres
        passaient dessous, on ne lisait plus ce qu'on venait de choisir). A
        l'image ou une bande devient choisie (un clic, Suivante, Scinder, une
        alerte...), si sa fiche la couvre (layout.card_covers), la camera la
        pose dans la place libre, comme Tab (look_band_free). C'est le geste
        du joueur qui la deplace (il a demande cette bande) ; plus tard, une
        bande qui marche sous sa fiche n'y fait rien (la camera ne bouge
        jamais seule) : son repere (Tab) le dit."""
        was = getattr(self, "_chosen_was", None)
        now = self.selected
        self._chosen_was = now
        if now is None or now == was or self.cam_goal is not None:
            return
        band = self.state.bands.get(now)
        if band is None or band.tribe_id != self.state.viewer or band.village:
            return
        r = self.renderer
        spot = (getattr(r, "pawn_spots", None) or {}).get(band.id)
        box = (getattr(r, "band_hits", None) or {}).get("box")
        if spot is None or not box or box[2] <= 0:
            return
        if card_covers(box, spot):
            self.look_band_free(band)

    def _shields_now(self) -> list:
        """Ce qui prend les clics a cette image, par-dessus la carte : la
        barre, les fiches, la colonne de gauche, les nouvelles, les legendes
        (Renderer.cover_rects), les panneaux et grands ecrans, le menu, les
        Reglages, la carte d'evenement ouverte, la crise, la fondation, le
        repere de la bande. Pas les bulles : elles ne prennent pas les clics
        et se posent a cote de la souris."""
        r = self.renderer
        rects = r.cover_rects() + r.panel_rects()
        if self.menu_open:
            rects.append((r.menu_hits or {}).get("box"))
        if self.settings.open:
            rects.append((getattr(r, "settings_hits", None) or {}).get("box"))
        modal = r.event_hits.get("modal") if isinstance(r.event_hits, dict) else None
        if self.ui["event_open"] is not None and modal:
            rects.append(modal.get("box"))
        if self.ui["situation_open"] is not None:
            rects.append((getattr(r, "situation_window", None) or {}).get("box"))
        if self.ui["found"] is not None:
            rects.append((getattr(r, "found_hits", None) or {}).get("box"))
        finder = getattr(r, "finder", None)
        if finder:
            rects.append(finder[0])
        return [x for x in rects if x and len(x) == 4 and x[2] > 0]

    def _remember_shields(self) -> None:
        rects = self._shields_now()
        self.shields = [(t, rs) for t, rs in self.shields if self.now - t <= GHOST_CLICK] + [(self.now, rects)]

    def ghost_click(self, mx: int, my: int) -> bool:
        """UN CLIC SUR CE QUI VIENT DE DISPARAITRE (2026-12-08, quatrieme
        tour : une nouvelle s'effacait sous la souris, le clic tombait sur la
        carte, la bande choisie partait pour quatre semaines). La ou une chose
        qui prenait le clic etait montree il y a moins de GHOST_CLICK
        secondes (une nouvelle, une carte d'evenement fermee d'un double clic,
        un bouton, un panneau, le repere), le clic ne donne jamais d'ordre.
        De meme (2026-12-08, cinquieme tour : la colonne de gauche remontee
        de 47 px, le clic vise sur une carte a donne une marche de quatre
        semaines) la ou une chose de la colonne ou des nouvelles se tenait il
        y a moins de layout.STACK_MOVED secondes (partie, ou la pile
        resserree : Renderer.vacated)."""
        recent = [rect for t, rects in self.shields if self.now - t <= GHOST_CLICK for rect in rects]
        vacated = getattr(self.renderer, "vacated", None)
        if vacated is not None:
            recent += vacated(self.now)
        return any(rx <= mx <= rx + rw and ry <= my <= ry + rh for rx, ry, rw, rh in recent)

    def _advance_time(self, dt: float, frame_start: float) -> None:
        """LE TEMPS, en solo (sim.TickRunner) : un peu de calcul a chaque
        image, la partie avance sans figer l'ecran. LA CADENCE (2026-12-03) :
        il passe APRES le dessin et prend le temps qui reste dans l'image
        (spent : ce que l'image a deja coute) ; avant, il passait avant et
        devinait le dessin d'apres l'image d'avant : une semaine qui finit
        (le brouillard et les zones a redessiner) faisait des images de 30 ms.
        L'ecran montre la partie de l'image d'avant : 16 ms, invisible. Un
        combat ne deplace pas la camera et n'arrete pas le temps : toast +
        journal + epee."""
        start = self.frame_t0 if self.frame_t0 is not None else frame_start
        if self.runner.steps is None:
            # Entre deux semaines : jamais une carte decidee sans etre montree.
            self._unseen_guard()
        self.runner.frame(
            dt,
            hold=self.menu_open or human_dead(self.state, self.state.viewer),
            spent=time.perf_counter() - start,
        )
