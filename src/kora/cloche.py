"""« CA CLOCHE » (2026-12-25) : le mode debug, a l'ecran. Quand l'auteur ou un
testeur voit un defaut, il appuie sur F8, ecrit une phrase, et le jeu garde
de quoi comprendre sans deviner (signalement.py : un zip a cote des
sauvegardes ; rien n'est envoye).

SANS --debug, RIEN : MODE reste None, et chaque fonction que les boucles du
jeu appellent (trier, tient, poser, charge, cacher) rend la main aussitot :
ni touche, ni marque, ni image gardee, ni fichier. Avec --debug (app.run),
entrer demande le code puis allume le mode, pour ce lancement seulement.

Les boucles (app.title_screen, app._multiplayer, partie.Play.run) :
  for event in cloche.trier(pygame.event.get(), lieu)   F8, la marque, la
      fiche prennent les leurs ; le jeu recoit les autres ; les gestes et les
      images d'avant se notent la. lieu (Lieu) : ce que cet ecran sait dire ;
  if cloche.tient(): cloche.image_tenue(); continue     la fiche ouverte,
      l'ecran est une image fixe : le jeu entier attend (ni le temps, ni
      l'horloge du joueur, ni une nouvelle n'avancent), et reprend au meme
      point. A plusieurs (Lieu.vivant), le monde continue : la fiche se pose
      par-dessus ;
  cloche.poser(screen)                                  juste avant
      theme.end_frame : la marque, le mot apres « Garder », la fiche.

A L'APPUI : l'image de l'ecran d'abord (celle qu'il voyait), puis la partie
(Lieu.fiche), puis la fiche s'ouvre. Les images d'avant (AVANT_CHAQUE,
AVANT_TAILLE) : un defaut a souvent disparu quand on appuie. LES IMAGES SONT
CELLES DU JEU SEUL (2026-12-25, un testeur : l'ancien message etait sur la
photo du signalement suivant) : ce que ce module dessine s'en enleve (traces,
_sans_nous), et la fiche ne s'y voit jamais. Fermer la fiche ne jette rien :
les images d'avant d'un second signalement disent leur age, et lesquelles
datent d'avant la fiche precedente. CE QUI NE SE GARDE PAS : ce qu'on tape
dans un champ (Lieu.saisie), et une adresse dessinee a l'ecran (cacher : un
rectangle noir sur les images).

APRES « GARDER », LA MARQUE LE DIT, A SA PLACE (_dessiner_marque) : « On
garde... », puis « C'est gardé » et « Ouvrir le dossier » quelques secondes ;
un echec y reste (« Pas gardé », « Réessayer », la raison a cote). Avant, une
dalle en haut de l'ecran couvrait des boutons du jeu.

POUR TROUVER LA CAUSE (2026-12-25, une enquete faite avec les seuls zips d'un
testeur : les clics utiles dataient de 13 et 28 s, un geste disait une place
et pas la chose cliquee, la partie gardee etait celle d'apres le defaut) :
  - l'ecran juste avant chacun des GESTES_VUS derniers clics et touches ;
  - ce qu'il y avait sous la souris (Lieu.sous, le bouton : _bouton) ;
  - la partie d'avant le dernier choix ou le dernier ordre (ordre, que Play.
    issue appelle ; sim.snapshot, la copie que chaque semaine fait deja) et
    les ordres donnes depuis : rejoues sur elle, ils refont le defaut.
Le tout tient dans POIDS_MAX : les petites images prennent ce qui reste.
"""

from __future__ import annotations

import io
import json
import struct
import time
import zlib
from collections import deque

import numpy as np
import pygame

from src.kora import __version__, events, fenetres, glisse, globe_gpu, layout, partie_carte, reel, render_objectifs, render_situations, signalement, sim, situations, theme
from src.kora.cadence import Cadence
from src.kora.gamestate import log_of
from src.kora.layout import HUD_HEIGHT, MAP_MODES, TAB_W
from src.kora.partie_carte import PAN_KEYS
from src.kora.persist import save_text
from src.kora.theme import C

# Le mode debug allume (Cloche), ou None.
MODE = None

TOUCHE = pygame.K_F8
# Les images d'avant l'appui : une tous les tiers de seconde, cinq secondes,
# a la moitie de son ecran (reduire coute 2 ms : 0,1 ms par image en moyenne).
AVANT_CHAQUE = 1.0 / 3.0
AVANT_IMAGES = 15
AVANT_TAILLE = (768, 432)
# L'ecran juste avant chacun des derniers clics et touches (pas ceux qui ne
# font que bouger la vue ; pas un glisser).
GESTES_VUS = 12
SANS_VUE = (*PAN_KEYS, *(getattr(pygame, f"K_{k}") for k in ("LSHIFT", "RSHIFT", "LCTRL", "RCTRL", "LALT", "RALT", "LSUPER", "RSUPER", "CAPSLOCK")))
# Le zip entier, au plus (Discord, et vingt signalements a lire) : l'ecran et
# les parties d'abord ; les petites images se partagent le reste, au premier
# de ces paliers qui tient (la taille ; une image d'avant sur tant ; les
# derniers gestes qui gardent la leur). Le dernier part meme s'il deborde :
# un zip un peu lourd, plutot que sans rien de ce qui a precede.
POIDS_MAX = 4_000_000
PETITES = (
    ((768, 432), 1, 12), ((640, 360), 1, 12), ((640, 360), 2, 12), ((512, 288), 2, 12), ((416, 234), 2, 12),
    ((416, 234), 4, 12), ((416, 234), 4, 6), ((416, 234), 5, 3),
)
# Deux petites images pareilles (le jeu en pause : quinze fois la meme) ne se
# gardent qu'une fois. L'eau qui scintille et la lueur d'une alerte ne font pas
# une autre image (mesure, l'an 48 en pause : 4 points de plus de 24, 1,5 % de
# plus de 8) : au plus tant de points changent beaucoup, telle part un peu.
PAREILLES = ((24, 10), (8, 0.02))
# Les ordres retenus ; un choix sur une carte (CHOIX) garde sa partie d'avant
# pendant CHOIX_VIE secondes meme si d'autres ordres suivent ; une copie de la
# partie par seconde au plus (un curseur qu'on tire donne un ordre par cran).
ORDRES = 40
CHOIX = ("event", "situation", "decide")
CHOIX_VIE = 120.0
COPIE_CHAQUE = 1.0
# Ce que garde un signalement : les gestes, les lignes du journal, les
# secondes d'images par seconde.
GESTES = 40
JOURNAL = 30
CADENCE_S = 10
# La phrase : tant de lettres au plus.
PHRASE_MAX = 600
# « C'est gardé » reste tant de secondes a la place de la marque.
MOT_VIE = 8.0
# Un texte plus long (mots, lettres) ne se perd pas d'un seul Echap : il
# revient au prochain F8 (Cloche.brouillon).
BROUILLON_MOTS = 3
BROUILLON_LETTRES = 20
# Autour de ce qu'on dessine : l'ombre d'une dalle, la lueur d'un bouton.
OMBRE = 14
# La fiche s'attrape par ce haut-la (son titre).
TITRE_H = 50
# Un bouton de souris relache a plus de tant de pixels de l'appui : un glisser.
GLISSER_PX = 6

QUESTION = "Qu'est-ce qui cloche ?"
EXEMPLE = "Par exemple : j'ai cliqué sur la bande et la carte a sauté."


# --- ce que les boucles appellent -----------------------------------------------------------


class Lieu:
    """Ce qu'un ecran sait dire de lui : fiche() un dict (« ecran », et ce
    qu'il veut ; « partie » : son texte), lu a l'appui seulement ; date() la
    date du jeu ; saisie() ecrit-on dans un champ ; lacher() rien ne reste
    tenu a la souris ni au clavier ; sous(x, y) un dict : ce qui est a cette
    place ; vivant : le monde continue derriere la fiche (a plusieurs)."""

    def __init__(self, fiche, saisie=None, date=None, lacher=None, sous=None, vivant=False) -> None:
        self.fiche = fiche
        self.saisie = saisie or (lambda: False)
        self.date = date or (lambda: "")
        self.lacher = lacher or (lambda: None)
        self.sous = sous or (lambda x, y: {})
        self.vivant = vivant


def trier(evenements, lieu):
    """Les evenements que le jeu recoit (tous, sans le mode debug)."""
    return evenements if MODE is None else MODE.trier(evenements, lieu)


def tient() -> bool:
    """La fiche est ouverte et l'ecran attend (image_tenue)."""
    return MODE is not None and MODE.prise is not None and not MODE.prise["vivant"]


def image_tenue() -> None:
    """Une image pendant que l'ecran attend : le fond fige, la fiche."""
    screen = pygame.display.get_surface()
    MODE.fond_fige(screen)
    MODE.dessiner(screen)
    theme.end_frame(screen)
    pygame.display.flip()


def poser(screen, renderer=None) -> None:
    """La marque, le mot et la fiche, par-dessus l'image (avant
    theme.end_frame). renderer : celui de la partie, pour que la carte sache
    ce qui la couvre."""
    if MODE is not None:
        MODE.poser(screen, renderer)


def charge(texte: str) -> None:
    """Un ecran de chargement vient d'etre montre (app._loading) : une image
    d'avant. F8 appuyee pendant un chargement se lit a sa fin, sur lui."""
    if MODE is not None:
        MODE.charge(texte)


def cacher(rect) -> None:
    """Ce rectangle de l'ecran montre une adresse : noir sur les images
    gardees."""
    if MODE is not None:
        MODE.caches_en_cours.append(tuple(int(v) for v in rect))


def ordre(state, cmd) -> None:
    """Un ordre du joueur va s'appliquer (partie.Play.issue), la partie entre
    deux semaines : on la garde telle qu'elle est."""
    if MODE is not None:
        MODE.ordre(state, cmd)


def avant_l_ordre(state, cmd, steps):
    """Le meme, pour un ordre en morceaux (commands.apply_steps) : la copie se
    fait quand il commence."""
    if MODE is None:
        return steps

    def suite():
        ordre(state, cmd)
        return (yield from steps)

    return suite()


def _dans(rect, x, y) -> bool:
    return bool(rect) and rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3]


# --- un champ de texte --------------------------------------------------------------------------


class Champ:
    """Un champ de texte : les lettres viennent de TEXTINPUT (les accents
    faits de deux touches, « ê », y sont tout faits), les touches de KEYDOWN ;
    fleches, Debut, Fin, Suppr, retour arriere qui se repete quand on le
    tient, Ctrl+V."""

    REPETE_APRES = 0.4
    REPETE = 0.035

    def __init__(self, longueur: int) -> None:
        self.texte = ""
        self.curseur = 0
        self.longueur = longueur
        self.tenue = None  # (la touche tenue, quand elle agira de nouveau)
        self.plein = False
        self.lignes: list = []  # [(debut, fin)] de la derniere image
        self.haut = 0  # la premiere ligne montree
        self.boite = None
        self.t0 = time.perf_counter()

    def ecrire(self, texte: str) -> None:
        texte = "".join(c if c.isprintable() else " " for c in texte.replace("\r\n", "\n"))
        reste = self.longueur - len(self.texte)
        self.plein = len(texte) > reste
        texte = texte[:reste]
        self.texte = self.texte[: self.curseur] + texte + self.texte[self.curseur:]
        self.curseur += len(texte)
        self.t0 = time.perf_counter()

    def _agir(self, key: int) -> bool:
        n = self.curseur
        self.t0 = time.perf_counter()
        if key == pygame.K_BACKSPACE:
            self.texte, self.curseur = self.texte[: max(0, n - 1)] + self.texte[n:], max(0, n - 1)
            self.plein = False
        elif key == pygame.K_DELETE:
            self.texte = self.texte[:n] + self.texte[n + 1:]
            self.plein = False
        elif key == pygame.K_LEFT:
            self.curseur = max(0, n - 1)
        elif key == pygame.K_RIGHT:
            self.curseur = min(len(self.texte), n + 1)
        elif key in (pygame.K_UP, pygame.K_DOWN):
            self._ligne(-1 if key == pygame.K_UP else 1)
        elif key == pygame.K_HOME:
            self.curseur = 0
        elif key == pygame.K_END:
            self.curseur = len(self.texte)
        else:
            return False
        return True

    def _ligne(self, pas: int) -> None:
        """Le curseur, une ligne plus haut ou plus bas."""
        i = self._ligne_du_curseur()
        j = i + pas
        if 0 <= j < len(self.lignes):
            debut, fin = self.lignes[j]
            self.curseur = min(debut + self.curseur - self.lignes[i][0], fin)

    def _ligne_du_curseur(self) -> int:
        return max((i for i, (debut, _fin) in enumerate(self.lignes) if debut <= self.curseur), default=0)

    def touche(self, event) -> None:
        mod = getattr(event, "mod", 0)
        ctrl = mod & pygame.KMOD_CTRL and not mod & pygame.KMOD_ALT
        if (ctrl and event.key == pygame.K_v) or (mod & pygame.KMOD_SHIFT and event.key == pygame.K_INSERT):
            self.ecrire(coller())
        elif self._agir(event.key):
            self.tenue = (event.key, time.perf_counter() + self.REPETE_APRES)

    def lache(self, key: int) -> None:
        if self.tenue is not None and self.tenue[0] == key:
            self.tenue = None

    def viser(self, x: int, y: int) -> None:
        """Un clic dans le champ : le curseur s'y met."""
        if not self.lignes or self.boite is None:
            return
        bx, by, pas, police = self.boite
        i = max(0, min(len(self.lignes) - 1, self.haut + (y - by) // pas))
        debut, fin = self.lignes[i]
        self.curseur = min(range(debut, fin + 1), key=lambda k: abs(bx + police.size(self.texte[debut:k])[0] - x))
        self.t0 = time.perf_counter()

    def dessiner(self, surf, rect, rows: int, vide: str = "", role: str = "texte") -> None:
        now = time.perf_counter()
        if self.tenue is not None and now >= self.tenue[1]:
            self._agir(self.tenue[0])
            self.tenue = (self.tenue[0], now + self.REPETE)
        x, y, w, h = rect
        theme.panel(surf, rect, "creux")
        pygame.draw.rect(surf, C.ocre, rect, 2, border_radius=4)
        police = theme.font(role)
        pas = (h - 12) // rows
        bx, by = x + 12, y + 6
        self.boite = (bx, by, pas, police)
        self.lignes = couper(police, self.texte, w - 24)
        i = self._ligne_du_curseur()
        self.haut = max(0, min(self.haut, len(self.lignes) - rows), i - rows + 1)
        self.haut = min(self.haut, i)
        decal = (pas - police.get_height()) // 2
        if not self.texte and vide:
            surf.blit(police.render(theme.fit(police, vide, w - 30), True, C.eteint), (bx + 6, by + decal))
        for k, (debut, fin) in enumerate(self.lignes[self.haut: self.haut + rows]):
            if fin > debut:
                surf.blit(police.render(self.texte[debut:fin], True, C.os), (bx, by + k * pas + decal))
        if int((now - self.t0) * 2) % 2 == 0:
            debut = self.lignes[i][0]
            cx = bx + police.size(self.texte[debut:self.curseur])[0]
            cy = by + (i - self.haut) * pas
            pygame.draw.line(surf, C.braise, (cx, cy + 3), (cx, cy + pas - 4), 2)


def couper(police, texte: str, largeur: int) -> list:
    """[(debut, fin)] : les lignes d'un texte qu'on ecrit. Coupe apres un
    espace, sinon dans le mot (une adresse collee) ; rien ne se perd."""
    lignes, debut = [], 0
    while True:
        lo, hi = debut, len(texte)
        # La plus longue suite qui tient, par moitie (l'espace qui la suit
        # peut deborder : il ne se voit pas).
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if police.size(texte[debut:mid].rstrip(" "))[0] <= largeur:
                lo = mid
            else:
                hi = mid - 1
        if lo >= len(texte):
            lignes.append((debut, len(texte)))
            return lignes
        espace = texte.rfind(" ", debut, lo)
        fin = espace + 1 if espace >= debut else max(lo, debut + 1)
        lignes.append((debut, fin))
        debut = fin


def coller() -> str:
    """Le texte du presse-papiers ("" s'il n'y en a pas)."""
    try:
        return pygame.scrap.get_text() or ""
    except (pygame.error, AttributeError):
        return ""


# --- les images gardees -----------------------------------------------------------------------------


def png(brut: bytes, w: int, h: int) -> bytes:
    """Le fichier PNG d'une image (ses pixels rouge, vert, bleu). Ici plutot
    que pygame.image.save : zlib laisse tourner le jeu pendant qu'il
    compresse (0,3 s), pygame non."""
    lignes = np.frombuffer(brut, dtype=np.uint8).reshape(h, w * 3)
    filtre = np.empty((h, w * 3 + 1), dtype=np.uint8)
    filtre[:, 0] = 2  # chaque ligne moins celle du dessus (le filtre « Up »)
    filtre[0, 1:] = lignes[0]
    filtre[1:, 1:] = lignes[1:] - lignes[:-1]

    def bloc(nom: bytes, corps: bytes) -> bytes:
        return struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))

    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(filtre.tobytes(), 6)) + bloc(b"IEND", b"")


def _jpg(surf) -> bytes:
    sortie = io.BytesIO()
    pygame.image.save(surf, sortie, "avant.jpg")
    return sortie.getvalue()


_vrai_bouton = theme.button


def _bouton(surf, rect, label, *reste, **options) -> None:
    """theme.button tant que le mode est allume (allumer) : il se dessine, et
    on retient ses mots et sa place ; un geste dira ce qu'il a clique."""
    _vrai_bouton(surf, rect, label, *reste, **options)
    if MODE is not None and label and surf.get_abs_parent() is pygame.display.get_surface():
        dx, dy = surf.get_abs_offset()
        MODE.boutons_en_cours.append(((rect[0] + dx, rect[1] + dy, rect[2], rect[3]), label))


def dans_une_page(nom: str, hits, x: int, y: int) -> dict:
    """Ce qu'un ecran des menus a sous la souris : le nom, dans sa mise en
    page (render_menu : title_hits, setup_hits...), du plus petit cadre."""
    rects = []

    def chercher(cle: str, chose) -> None:
        if isinstance(chose, dict):
            for sous, valeur in chose.items():
                chercher(str(sous), valeur)
        elif isinstance(chose, (tuple, list)) and len(chose) == 4 and all(isinstance(v, (int, float)) for v in chose) and _dans(chose, x, y):
            rects.append((chose[2] * chose[3], cle))

    chercher("", hits)
    return {"dans": nom} | ({"vise": min(rects)[1]} if rects else {})


def _mots(chose) -> str:
    """Le texte d'une ligne de bulle : une phrase, ou une rangee de donnees
    (theme.tooltip, « pastilles » : [(icone, texte, ...)])."""
    if isinstance(chose, (list, tuple)):
        return " · ".join(str(c[1]) if isinstance(c, (list, tuple)) and len(c) > 1 else str(c) for c in chose)
    return str(chose)


def bulles() -> list:
    """Les bulles de l'image a l'ecran : leur place, leurs lignes."""
    return [{"place": [int(v) for v in rect], "texte": [_mots(ligne)[:300] for ligne in lignes[:20]]} for rect, lignes in theme.tips_seen()]


def _noircir(surf, caches, sx: float = 1.0, sy: float = 1.0) -> None:
    for x, y, w, h in caches:
        surf.fill(C.nuit, (int(x * sx), int(y * sy), int(w * sx) + 2, int(h * sy) + 2))


# --- le mode ------------------------------------------------------------------------------------------

_TOUCHES = {"return": "entrée", "space": "espace", "escape": "échap", "backspace": "retour arrière", "left": "flèche gauche", "right": "flèche droite", "up": "flèche haut", "down": "flèche bas"}
_BOUTONS = {1: "gauche", 2: "du milieu", 3: "droit"}


def _nom_de_touche(event) -> str:
    nom = pygame.key.name(event.key)
    return _TOUCHES.get(nom, nom or str(event.key))


class Cloche:
    """Le mode debug d'un lancement : ce qu'il retient image apres image, la
    fiche ouverte (prise), ce que dit la marque apres « Garder »."""

    def __init__(self) -> None:
        # (quand, image reduite, la souris, la date du jeu, combien de fiches deja fermees)
        self.avant: deque = deque(maxlen=AVANT_IMAGES)
        self.gestes: deque = deque(maxlen=GESTES)
        # Les images, a l'horloge du jeu : le temps ou une fiche le tenait
        # (arret) n'y compte pas.
        self.cadence: deque = deque(maxlen=CADENCE_S * 60)
        self.arret = 0.0
        self.derniere = 0.0
        self.instant = 0.0
        # Les fiches fermees : {"ouverte", "fermee", "gardee"} (leurs moments).
        self.fiches: deque = deque(maxlen=5)
        self.nb_fiches = 0
        # Ce que ce module a dessine sur la derniere image : (la zone, ce
        # qu'il y avait dessous, ce qu'il y a mis) ; et l'ecran sans la fiche,
        # tant qu'elle s'y voit.
        self.traces: list = []
        self.sans_fiche = None
        # Les adresses de l'image a l'ecran, et de celle qui se dessine (cacher).
        self.caches: list = []
        self.caches_en_cours: list = []
        self.chargement = ""
        # Les boutons dessines : [(place, mots)], a l'ecran et a l'image qui se fait.
        self.boutons: list = []
        self.boutons_en_cours: list = []
        self.vue = None  # la petite image de l'ecran d'ici, si elle est faite
        self.nouvelle_partie()
        # Ce qui a ete pris a l'appui (ouvrir), tant que la fiche est ouverte.
        self.prise: dict | None = None
        self.champ: Champ | None = None
        self.brouillon = ""
        # Les boutons de souris dont l'appui a ete pris ici : leur relachement aussi.
        self.appuis_pris: set = set()
        self.appuis: dict = {}
        self.depot = signalement.Depot()
        # Ce que dit la marque : le dernier signalement garde ({"t", "chemin"}),
        # ceux qui n'ont pas pu s'ecrire (ils attendent « Réessayer »), et une
        # phrase a cote d'elle ((texte, quand)).
        self.garde: dict | None = None
        self.rates: list = []
        self.raison: tuple | None = None
        self.dit = ""  # ce qu'elle a dit a la derniere image (les essais)
        self.marque = None
        self.places: dict = {}

    # -- les ordres -------------------------------------------------------------------------

    def nouvelle_partie(self) -> None:
        self.ordres: deque = deque(maxlen=ORDRES)
        self.copies: dict = {}

    def ordre(self, state, cmd) -> None:
        now = time.perf_counter()
        fait = {"t": now, "semaine": state.tick_count, "ordre": list(cmd)}
        self.ordres.append(fait)
        sorte = "choix" if cmd[1] in CHOIX else "ordre"
        avant = self.copies.get(sorte)
        if avant is not None and avant["state"] is state and now - avant["vu"] < COPIE_CHAQUE:
            avant["vu"] = now
            return
        try:
            self.copies[sorte] = fait | {"vu": now, "state": state, "copie": sim.snapshot(state)}
        except Exception:  # noqa: BLE001 : un etat casse se signale, l'ordre passe quand meme
            self.copies.pop(sorte, None)

    def copie_d_avant(self, state) -> dict | None:
        """La copie a joindre : celle du dernier choix sur une carte s'il est
        recent (elle est plus ancienne, et les ordres d'apres se rejouent),
        sinon celle du dernier ordre."""
        now = time.perf_counter()
        siennes = {k: c for k, c in self.copies.items() if c["state"] is state}
        choix = siennes.get("choix")
        if choix is not None and ("ordre" not in siennes or now - choix["t"] < CHOIX_VIE):
            return choix
        return siennes.get("ordre")

    # -- image apres image ----------------------------------------------------------------

    def trier(self, evenements, lieu):
        now = time.perf_counter()
        self.vue = None
        if self.prise is None or self.prise["vivant"]:
            self.cadence.append(now - self.arret)
        if self.prise is None and self.sans_fiche is None and now - self.derniere >= AVANT_CHAQUE:
            self._image_d_avant(now, lieu.date())
        for event in evenements:
            if not self._prend(event, lieu):
                yield event

    def _image_d_avant(self, now: float, date: str) -> None:
        screen = pygame.display.get_surface()
        if screen is None:
            return
        self.derniere = now
        self.avant.append((now, self._petite(screen), tuple(pygame.mouse.get_pos()), date, self.nb_fiches))

    def _petite(self, screen):
        """L'ecran d'ici, reduit, tel que le jeu l'a dessine (une fois par
        image : une image d'avant et un clic la partagent)."""
        if self.vue is not None:
            return self.vue
        w, h = screen.get_size()
        k = min(1.0, AVANT_TAILLE[0] / w, AVANT_TAILLE[1] / h)
        petite = pygame.transform.smoothscale(screen, (max(1, int(w * k)), max(1, int(h * k))))
        for zone, propre in self._sous_nos_traces(screen):
            petite.blit(pygame.transform.smoothscale(propre, (max(1, round(zone.w * k)), max(1, round(zone.h * k)))), (round(zone.x * k), round(zone.y * k)))
        _noircir(petite, self.caches, k, k)
        self.vue = petite
        return petite

    def _sous_nos_traces(self, screen):
        """[(zone, son image)] : les endroits ou ce module a dessine, comme
        le jeu les avait laisses. Seuls les points qui sont encore les notres
        changent : une bulle du jeu posee par-dessus reste."""
        for zone, dessous, mis in self.traces:
            if not screen.get_rect().contains(zone):
                continue
            ici, notre, jeu = (pygame.surfarray.array3d(s) for s in (screen.subsurface(zone), mis, dessous))
            egal = (ici == notre).all(axis=2)
            ici[egal] = jeu[egal]
            propre = dessous.copy()
            pygame.surfarray.blit_array(propre, ici)
            yield zone, propre

    def _sans_nous(self, screen):
        """Une copie de l'ecran, telle que le jeu l'a dessine : sans la
        fiche, la marque, ni ce qu'elle dit."""
        if self.sans_fiche is not None:
            return self.sans_fiche.copy()
        image = screen.copy()
        for zone, propre in self._sous_nos_traces(screen):
            image.blit(propre, zone)
        return image

    def _par_dessus(self, screen, rect, dessin) -> None:
        """dessin() pose quelque chose a nous sur rect (son ombre autour) :
        on retient ce qu'il y avait dessous."""
        zone = pygame.Rect(rect).inflate(2 * OMBRE, 2 * OMBRE).clip(screen.get_rect())
        dessous = screen.subsurface(zone).copy()
        dessin()
        self.traces.append((zone, dessous, screen.subsurface(zone).copy()))

    def charge(self, texte: str) -> None:
        self.chargement = texte
        self.caches = []
        self.traces, self.sans_fiche, self.vue = [], None, None
        self._image_d_avant(time.perf_counter(), "")

    def _prend(self, event, lieu) -> bool:
        """L'evenement est pour le mode debug : le jeu ne le recoit pas."""
        kind = event.type
        if kind == pygame.MOUSEBUTTONUP and event.button in self.appuis_pris:
            self.appuis_pris.discard(event.button)
            if event.button == 1 and self.prise is not None:
                self.prise["tenu"] = None
            return True
        if self.prise is not None:
            return self._sur_la_fiche(event)
        if kind == pygame.KEYDOWN and event.key == TOUCHE:
            self.ouvrir(lieu)
            return True
        if kind == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pris = self._sur_la_marque(event.pos, lieu)
            if pris:
                self.appuis_pris.add(1)
                return True
        self._note(event, lieu)
        return False

    def _sur_la_marque(self, pos, lieu) -> bool:
        if not _dans(self.marque, *pos):
            return False
        if self.garde is None and not self.rates:
            self.ouvrir(lieu)
        elif not _dans(self.places.get("bouton"), *pos):
            # « C'est gardé », vu : un clic a cote du bouton, et la marque
            # revient. Un echec, lui, reste, et redit pourquoi.
            self.garde = None
            if self.rates:
                self.raison = (self.rates[-1][1], time.perf_counter())
        elif self.rates:
            rates, self.rates, self.raison = self.rates, [], None
            for paquet, _pourquoi in rates:
                self._ecrire(paquet)
        elif not signalement.montrer_dossier():
            self.raison = ("Le dossier ne s'ouvre pas : %APPDATA%\\Kora\\signalements", time.perf_counter())
        return True

    def _note(self, event, lieu) -> None:
        """Un geste, garde avec son moment et sa place ; jamais ce qui se
        tape dans un champ."""
        now = time.perf_counter()
        kind = event.type
        if kind == pygame.MOUSEBUTTONDOWN and event.button in _BOUTONS:
            geste = {"t": now, "geste": f"clic {_BOUTONS[event.button]}", "place": list(event.pos)}
            sur = self._sous(lieu, *event.pos)
            if sur:
                geste["sur"] = sur
            self.appuis[event.button] = (event.pos, geste)
            self.gestes.append(geste)
            self._garder_la_vue(geste)
        elif kind == pygame.MOUSEBUTTONUP and event.button in self.appuis:
            (x, y), geste = self.appuis.pop(event.button)
            if abs(event.pos[0] - x) + abs(event.pos[1] - y) > GLISSER_PX:
                geste.pop("vue", None)
                self.gestes.append({"t": now, "geste": f"glissé {_BOUTONS[event.button]}", "de": [x, y], "place": list(event.pos)})
        elif kind == pygame.MOUSEWHEEL:
            crans = getattr(event, "precise_y", 0.0) or event.y
            dernier = self.gestes[-1] if self.gestes else None
            if dernier is not None and dernier["geste"] == "molette" and now - dernier["t"] < 1.0:
                dernier.update(t=now, crans=round(dernier["crans"] + crans, 2))
            else:
                self.gestes.append({"t": now, "geste": "molette", "crans": round(float(crans), 2), "place": list(pygame.mouse.get_pos())})
        elif kind == pygame.KEYDOWN:
            if lieu.saisie() and event.key not in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_TAB):
                if not self.gestes or self.gestes[-1]["geste"] != "écrit dans un champ (non gardé)":
                    self.gestes.append({"t": now, "geste": "écrit dans un champ (non gardé)"})
                return
            geste = {"t": now, "geste": "touche", "touche": _nom_de_touche(event)}
            mod = getattr(event, "mod", 0)
            avec = [nom for bit, nom in ((pygame.KMOD_CTRL, "ctrl"), (pygame.KMOD_SHIFT, "maj"), (pygame.KMOD_ALT, "alt")) if mod & bit]
            if avec:
                geste["avec"] = avec
            self.gestes.append(geste)
            if event.key not in SANS_VUE:
                self._garder_la_vue(geste)
        elif kind == pygame.VIDEORESIZE:
            self.gestes.append({"t": now, "geste": "fenêtre redimensionnée", "place": [event.w, event.h]})
        elif kind == pygame.WINDOWFOCUSLOST:
            self.gestes.append({"t": now, "geste": "fenêtre quittée"})

    def _garder_la_vue(self, geste: dict) -> None:
        """L'ecran juste avant ce geste ; les plus vieux rendent la leur
        (quatre de plus que gardees : un clic devenu un glisser rend la
        sienne)."""
        screen = pygame.display.get_surface()
        if screen is None:
            return
        geste["vue"] = self._petite(screen)
        for vieux in [g for g in self.gestes if "vue" in g][: -GESTES_VUS - 4]:
            del vieux["vue"]

    def _sous(self, lieu, x: int, y: int) -> dict:
        """Ce qui est a cette place, en mots : la fenetre, le bouton, ce que
        le jeu y viserait, la bulle affichee."""
        try:
            sur = dict(lieu.sous(x, y))
        except Exception as err:  # noqa: BLE001 : un nom de moins, pas un clic perdu
            sur = {"inconnu": type(err).__name__}
        boite = sur.pop("boite", None)
        for (bx, by, bw, bh), mots in reversed(self.boutons):
            if _dans((bx, by, bw, bh), x, y) and (boite is None or (_dans(boite, bx, by) and _dans(boite, bx + bw - 1, by + bh - 1))):
                sur["bouton"] = mots
                break
        ouvertes = bulles()
        if ouvertes and ouvertes[0]["texte"]:
            sur["bulle"] = " / ".join(ouvertes[0]["texte"][:3])
        return sur

    # -- l'appui -----------------------------------------------------------------------------

    def ouvrir(self, lieu) -> None:
        """L'appui : l'image de l'ecran tel qu'il est, puis la partie, puis la
        fiche."""
        fond = self._sans_nous(pygame.display.get_surface())
        now, quand, souris = time.perf_counter(), time.localtime(), tuple(pygame.mouse.get_pos())
        image = fond
        if self.caches:
            image = fond.copy()
            _noircir(image, self.caches)
        avant, gestes = list(self.avant), [dict(g) for g in self.gestes]
        self.instant = now  # celui dont la fiche compte les secondes (les ordres)
        try:
            fiche = dict(lieu.fiche())
        except Exception as err:  # noqa: BLE001 : un etat casse est justement ce qu'on signale
            fiche = {"ecran": "?", "fiche_impossible": signalement.propre(f"{type(err).__name__} : {err}", noms=True)}
        if self.chargement:
            fiche["ecran"] = f"chargement : {self.chargement}"
        self.prise = {
            "t": now, "quand": quand, "image": image, "fond": fond, "souris": souris, "avant": avant, "gestes": gestes,
            "fiche": fiche, "bulles": bulles(), "cadence": self._cadence(now), "caches": len(self.caches), "vivant": lieu.vivant, "bouge": False, "partie": "partie" in fiche,
            "fiches": list(self.fiches), "nb_fiches": self.nb_fiches,
            # La place de la fiche : son ecart, et le point ou la souris la tient.
            "ecart": (0, 0), "tenu": None, "repris": bool(self.brouillon),
        }
        self.champ = Champ(PHRASE_MAX)
        self.champ.ecrire(self.brouillon)
        self.garde = None
        lieu.lacher()
        self.appuis.clear()
        pygame.key.start_text_input()

    def _cadence(self, now: float) -> dict:
        """Les images des dernieres secondes, la plus ancienne d'abord."""
        now -= self.arret
        temps = list(self.cadence)
        par_s = [0] * CADENCE_S
        for t in temps:
            k = int(now - t)
            if 0 <= k < CADENCE_S:
                par_s[CADENCE_S - 1 - k] += 1
        ecarts = [(b - a) * 1000.0 for a, b in zip(temps, temps[1:]) if now - b < CADENCE_S]
        return {"images_par_seconde": par_s, "pire_image_ms": round(max(ecarts, default=0.0), 1)}

    # -- la fiche ouverte ------------------------------------------------------------------------

    def _sur_la_fiche(self, event) -> bool:
        """La fiche prend tout, sauf ce que la fenetre doit savoir (sa
        taille, sa fermeture) et ce qui finit un geste d'avant (un bouton,
        une touche qu'on relache)."""
        kind = event.type
        if kind == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.annuler()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.garder()
            elif event.key != TOUCHE:
                self.champ.touche(event)
            return True
        if kind == pygame.TEXTINPUT:
            self.champ.ecrire(event.text)
            return True
        if kind == pygame.MOUSEBUTTONDOWN:
            self.appuis_pris.add(event.button)
            if event.button == 1:
                self._clic(event.pos)
            return True
        if kind == pygame.MOUSEMOTION and self.prise["tenu"] is not None:
            (x, y), (dx, dy) = self.prise["tenu"]
            self.prise["ecart"] = (dx + event.pos[0] - x, dy + event.pos[1] - y)
            if not event.buttons[0]:  # relachee hors de la fenetre
                self.prise["tenu"] = None
            return True
        if kind == pygame.KEYUP:
            self.champ.lache(event.key)
            return False
        return kind in (pygame.MOUSEMOTION, pygame.MOUSEWHEEL, pygame.TEXTEDITING)

    def _souris_immobile(self, x: int, y: int) -> bool:
        """La fiche s'est ouverte sous la souris, qui n'a pas bouge depuis :
        un clic ne l'a pas visee (la regle de fenetres.hold_still)."""
        if not self.prise["bouge"]:
            sx, sy = self.prise["souris"]
            self.prise["bouge"] = abs(x - sx) + abs(y - sy) > fenetres.STILL_PX or time.perf_counter() - self.prise["t"] > fenetres.STILL_SEEN
        return not self.prise["bouge"]

    def _clic(self, pos) -> None:
        if _dans(self.places.get("titre"), *pos):
            self.prise["tenu"] = (tuple(pos), self.prise["ecart"])
        elif _dans(self.places.get("boite"), *pos) and self._souris_immobile(*pos):
            theme.mouse_note(fenetres.STILL_NOTE, pos)
        elif _dans(self.places.get("garder"), *pos):
            self.garder()
        elif _dans(self.places.get("annuler"), *pos):
            self.annuler()
        elif _dans(self.places.get("effacer"), *pos):
            self.champ, self.prise["repris"] = Champ(PHRASE_MAX), False
        elif _dans(self.places.get("champ"), *pos):
            self.champ.viser(*pos)

    def _fermer(self, gardee: bool) -> None:
        """La fiche se ferme. Les images et les gestes d'avant elle restent :
        ils servent au signalement suivant, avec leur age."""
        now, prise = time.perf_counter(), self.prise
        self.fiches.append({"ouverte": prise["t"], "fermee": now, "gardee": gardee})
        self.nb_fiches += 1
        if not prise["vivant"]:
            self.arret += now - prise["t"]
            fenetres.cursor(False)
        if theme.mouse_note_shown() == fenetres.STILL_NOTE:
            theme.mouse_note("", (0, 0))
        self.prise = self.champ = None

    def annuler(self) -> None:
        texte = self.champ.texte.strip()
        self.brouillon = texte if len(texte.split()) > BROUILLON_MOTS or len(texte) > BROUILLON_LETTRES else ""
        self._fermer(False)

    def garder(self) -> None:
        prise, phrase = self.prise, self.champ.texte.strip()
        self.brouillon = ""
        self._fermer(True)
        self._ecrire({"prise": prise, "phrase": phrase, "quand": prise["quand"]})

    def _ecrire(self, paquet: dict) -> None:
        try:
            if "contenu" not in paquet:
                paquet["contenu"] = contenu(paquet["prise"], paquet["phrase"])
                del paquet["prise"]
            self.depot.start(paquet)
        except Exception as err:  # noqa: BLE001 : le jeu continue, et le dit
            self._rate(paquet, signalement.propre(f"{type(err).__name__} : {err}", noms=True))

    def _rate(self, paquet: dict, pourquoi: str) -> None:
        dit = f"Le signalement n'a pas pu être écrit ({pourquoi})."
        self.rates.append((paquet, dit))
        self.raison = (dit, time.perf_counter())

    def _fini(self) -> None:
        """Ce que le fil de l'ecriture a fini : la marque le dit. Chaque
        resultat porte son paquet : un echec se reessaie, et c'est le bon."""
        for paquet, chemin, pourquoi in self.depot.take():
            if chemin is None:
                self._rate(paquet, pourquoi)
            else:
                self.garde = {"t": time.perf_counter(), "chemin": chemin}

    # -- le dessin ---------------------------------------------------------------------------------

    def fond_fige(self, screen) -> None:
        fond = self.prise["fond"]
        if fond.get_size() != screen.get_size():
            fond = pygame.transform.smoothscale(fond, screen.get_size())
        screen.blit(fond, (0, 0))

    def poser(self, screen, renderer=None) -> None:
        self.chargement = ""
        self.caches, self.caches_en_cours = self.caches_en_cours, []
        self.boutons, self.boutons_en_cours = self.boutons_en_cours, []
        self.dessiner(screen)
        if renderer is not None:
            for rect in (self.marque, self.places.get("raison")):
                if rect:
                    renderer.cover.append(rect)

    def dessiner(self, screen) -> None:
        self._fini()
        self.places, self.traces = {}, []
        if self.prise is None:
            self.sans_fiche = None
            self._dessiner_marque(screen)
            self._dessiner_raison(screen)
        else:
            # Un second F8 dans la meme image que « Garder » : l'ecran d'ici.
            self.sans_fiche = screen.copy() if self.prise["vivant"] else self.prise["fond"]
            self._dessiner_fiche(screen)
        self.boutons_en_cours.clear()  # les siens

    def _dessiner_marque(self, screen) -> None:
        """EN BAS A DROITE, SOUS LES ONGLETS : la seule place que rien
        n'occupe, dans la partie comme aux menus (les panneaux, les grands
        ecrans et les nouvelles s'arretent avant le rail des onglets). Ce
        qu'elle dit apres « Garder » tient dans la meme colonne ; elle grandit
        vers le haut, moins que la place libre sous neuf onglets."""
        now, souris = time.perf_counter(), pygame.mouse.get_pos()
        w, h = screen.get_size()
        if self.garde is not None:
            if _dans(self.marque, *souris):
                self.garde["t"] = max(self.garde["t"], now - MOT_VIE + 2.0)
            if now - self.garde["t"] > MOT_VIE:
                self.garde = None
        if self.rates:
            titre, couleur, bouton = "Pas gardé", C.mauvais, ("Réessayer",)
        elif self.depot.occupe():
            titre, couleur, bouton = "On garde...", C.os, ()
        elif self.garde is not None:
            titre, couleur, bouton = "C'est gardé", C.bon, ("Ouvrir", "le dossier")
        else:
            titre, couleur, bouton = "Debug · F8", C.cendre, ()
        haut = 62 if bouton else 40
        rect = self.marque = (w - TAB_W - 4, h - 6 - haut, TAB_W, haut)
        milieu = rect[0] + TAB_W // 2
        self.dit = " ".join((titre, *bouton))

        def dessin() -> None:
            theme.panel(screen, rect, "infobulle")
            theme.text_at(screen, titre, "onglet", couleur, milieu, rect[1] + 4, TAB_W - 2, "center")
            if not bouton:
                theme.text_at(screen, "ça cloche", "onglet", C.braise if _dans(rect, *souris) else C.ocre_jaune, milieu, rect[1] + 20, TAB_W - 2, "center")
                return
            place = self.places["bouton"] = (rect[0] + 3, rect[1] + 21, TAB_W - 6, 37)
            vise = _dans(place, *souris)
            theme.button(screen, place, "", "second", True, vise)
            y = place[1] + (place[3] - 15 * len(bouton)) // 2
            for k, mot in enumerate(bouton):
                theme.text_at(screen, mot, "onglet", C.braise if vise else C.os, milieu, y + 15 * k, TAB_W - 8, "center")

        self._par_dessus(screen, rect, dessin)

    def _dessiner_raison(self, screen) -> None:
        """Pourquoi un signalement ne s'est pas ecrit, a gauche de la marque,
        quelques secondes (ou la souris sur la marque)."""
        now = time.perf_counter()
        if self.rates and _dans(self.marque, *pygame.mouse.get_pos()):
            self.raison = (self.rates[-1][1], now)
        if self.raison is None or now - self.raison[1] > MOT_VIE:
            self.raison = None
            return
        texte, police = self.raison[0], theme.font("petit_gras")
        large = min(self.marque[0] - 16, police.size(texte)[0] + 24)
        rect = self.places["raison"] = (self.marque[0] - 8 - large, self.marque[1] + self.marque[3] - 34, large, 34)

        def dessin() -> None:
            theme.panel(screen, rect, "infobulle")
            pygame.draw.rect(screen, C.mauvais, rect, 1, border_radius=5)
            theme.text(screen, texte, "petit_gras", C.os, (rect[0] + 12, rect[1] + (34 - police.get_height()) // 2), large - 24)

        self._par_dessus(screen, rect, dessin)

    def _dessiner_fiche(self, screen) -> None:
        w, h = screen.get_size()
        theme.flat_veil(screen, (6, 8, 12, 120))
        # Loin de la souris (elle est sur ce qui cloche) : la fiche en haut
        # si elle est en bas, en bas si elle est en haut.
        bw, bh = min(660, w - 40), 306
        by = h - bh - 54 if self.prise["souris"][1] < h // 2 else HUD_HEIGHT + 40
        # Elle s'attrape par son titre (ce qu'on veut decrire est peut-etre
        # dessous) et reste toute entiere a l'ecran ; la suivante s'ouvre a
        # sa place de depart, comme toute fenetre (fenetres.py).
        x0, y0 = (w - bw) // 2, max(8, min(h - bh - 8, by))
        dx, dy = self.prise["ecart"]
        bx, by = max(0, min(w - bw, x0 + dx)), max(0, min(h - bh, y0 + dy))
        self.prise["ecart"] = (bx - x0, by - y0) if self.prise["tenu"] is None else (dx, dy)
        boite, titre = (bx, by, bw, bh), (bx, by, bw, TITRE_H)
        mx, my = pygame.mouse.get_pos()
        attrape = self.prise["tenu"] is not None or _dans(titre, mx, my)
        if not self.prise["vivant"]:
            fenetres.cursor(attrape)
        theme.panel(screen, boite, "pierre")
        fenetres.grip(screen, bx + bw // 2 - 13, by + 4, attrape)
        theme.text(screen, QUESTION, "h1", C.ocre_jaune, (bx + 28, by + 16))
        quoi = "l'image de l'écran et la partie" if self.prise["partie"] else "l'image de l'écran"
        theme.text(screen, f"Le jeu garde {quoi} avec votre phrase, sur ce PC. Rien n'est envoyé.", "petit", C.lin, (bx + 28, by + 54), bw - 56)
        champ = (bx + 28, by + 84, bw - 56, 136)
        self.champ.dessiner(screen, champ, 5, EXEMPLE)
        if self.champ.plein:
            theme.text(screen, f"La phrase s'arrête à {PHRASE_MAX} lettres.", "mini", C.alerte, (bx + 28, by + 226), bw - 56)
        elif self.prise["repris"] and self.champ.texte:
            effacer = (bx + bw - 28 - 80, by + 223, 80, 24)
            theme.text(screen, "Votre phrase d'avant est revenue.", "mini", C.lin, (bx + 28, by + 226), bw - 56 - 90)
            theme.button(screen, effacer, "Effacer", "second", True, _dans(effacer, mx, my))
            self.places["effacer"] = effacer
        elif self.prise["vivant"]:
            theme.text(screen, "À plusieurs, la partie continue pendant que vous écrivez.", "mini", C.lin, (bx + 28, by + 226), bw - 56)
        garder = (bx + bw - 28 - 190, by + bh - 54, 190, 36)
        annuler = (garder[0] - 12 - 170, garder[1], 170, 36)
        libre = not (_dans(boite, mx, my) and self._souris_immobile(mx, my))
        theme.button(screen, annuler, "Annuler", "second", True, libre and _dans(annuler, mx, my), key_hint="Échap")
        theme.button(screen, garder, "Garder", "principal", True, libre and _dans(garder, mx, my), key_hint="Entrée")
        self.places.update(boite=boite, titre=titre, champ=champ, garder=garder, annuler=annuler)


def _pareille(a, b) -> bool:
    """Deux images (leurs points) sont-elles la meme (PAREILLES) ? Un point sur
    soixante-quatre d'abord : deja trop de changes, elles different (le plus
    souvent) ; sinon tous."""
    if a.shape != b.shape:
        return False
    for pas in (8, 1):
        a_, b_ = a[::pas, ::pas], b[::pas, ::pas]
        ecart = (np.maximum(a_, b_) - np.minimum(a_, b_)).max(axis=2)
        if any(np.count_nonzero(ecart > seuil) > (most if most >= 1 else most * a.shape[0] * a.shape[1]) for seuil, most in PAREILLES):
            return False
    return True


def _pareilles(surfs: list) -> list:
    """Pour chaque image, le numero de la premiere qui lui est pareille (elle
    sinon), cherchee dans les quatre dernieres differentes : un panneau
    ouvert puis ferme rend l'ecran d'avant."""
    out, vues = [], []
    for n, surf in enumerate(surfs):
        points = pygame.surfarray.array3d(surf)
        m = next((m for m, autres in reversed(vues[-4:]) if _pareille(points, autres)), n)
        out.append(m)
        if m == n:
            vues.append((n, points))
    return out


def _petites_images(prise: dict, reste: int) -> tuple[list, list, dict]:
    """(les images d'avant et leur fichier, les gestes et leur fichier,
    {fichier : octets}) : en JPEG, les pareilles une seule fois, au premier
    palier de PETITES qui tient dans `reste`."""
    tout = [(a[0], "avant", a, a[1]) for a in prise["avant"]]
    tout += [(g["t"], "gestes", g, g["vue"]) for g in [g for g in prise["gestes"] if "vue" in g][-GESTES_VUS:]]
    tout.sort(key=lambda e: e[0])
    meme = _pareilles([e[3] for e in tout])
    dates, clics = ([n for n, e in enumerate(tout) if e[1] == sorte] for sorte in ("avant", "gestes"))
    for taille, une_sur, gestes in PETITES:
        sautees = set(dates) - set(dates[::-1][::une_sur]) | set(clics[:-gestes])
        noms, fichiers = {}, {}
        for n, (_t, sorte, _quoi, _surf) in enumerate(tout):
            m = meme[n]
            if n in sautees:
                continue
            if m not in noms:
                noms[m] = f"{sorte}/{len(noms) + 1:02d}.jpg"
                surf = tout[m][3]
                k = min(1.0, taille[0] / surf.get_width(), taille[1] / surf.get_height())
                fichiers[noms[m]] = _jpg(surf if k == 1.0 else pygame.transform.smoothscale(surf, (max(1, int(surf.get_width() * k)), max(1, int(surf.get_height() * k)))))
        if sum(map(len, fichiers.values())) <= reste:
            break
    garde = [(e[1], e[2], noms[meme[n]]) for n, e in enumerate(tout) if n not in sautees]
    return [(quoi, nom) for sorte, quoi, nom in garde if sorte == "avant"], [(quoi, nom) for sorte, quoi, nom in garde if sorte == "gestes"], fichiers


def contenu(prise: dict, phrase: str):
    """La fonction qui fait les fichiers du zip, dans le fil de l'ecriture ;
    ce qui lit l'ecran ou le jeu est fait ici, tout de suite."""
    image = prise["image"]
    brut, taille = pygame.image.tobytes(image, "RGB"), image.get_size()
    fiche = dict(prise["fiche"])
    parties = {nom: fiche.pop(cle).encode("utf-8") for nom, cle in (("partie.json", "partie"), ("partie_avant.json", "texte_d_avant")) if fiche.get(cle) is not None}
    t0 = prise["t"]
    bureau = pygame.display.get_desktop_sizes()
    age = lambda t: round(t - t0, 2)  # noqa: E731
    infos = {
        "format": 1,
        "phrase": phrase,
        "version": __version__,
        "quand": time.strftime("%Y-%m-%d %H:%M:%S", prise["quand"]),
        **{cle: fiche.pop(cle) for cle in ("date_du_jeu", "ecran") if cle in fiche},
        "souris": list(prise["souris"]),
        "bulles": prise["bulles"],
        "taille_de_l_ecran": list(taille),
        "bureau": [list(b) for b in bureau],
        "adresses_noircies": prise["caches"],
        "carte_graphique": globe_gpu.REASON or "le processeur",
        "style_de_carte": "réaliste" if reel.on() else "ancien",
        **prise["cadence"],
        **fiche,
        "partie": "partie.json" in parties,
        "avant": [],
        "fiches_precedentes": [{"ouverte": age(f["ouverte"]), "fermee": age(f["fermee"]), "gardee": f["gardee"]} for f in prise["fiches"]],
        "gestes": [],
        "machine": signalement.machine(),
        "derniere_erreur": signalement.derniere_erreur(),
    }

    def faire() -> dict:
        ecran = png(brut, *taille)
        reste = POIDS_MAX - 20_000 - len(ecran) - sum(len(zlib.compress(texte)) for texte in parties.values())
        avant, vus, petites = _petites_images(prise, reste)
        for (t, _surf, souris, date, n), nom in avant:
            # Une image d'avant la fiche precedente le dit : entre elle et
            # l'appui, on a aussi ecrit une autre phrase (fiches_precedentes).
            infos["avant"].append({"image": nom, "secondes": age(t), "souris": list(souris), "date_du_jeu": date} | ({"avant_la_fiche_precedente": True} if n < prise["nb_fiches"] else {}))
        noms = {id(geste): nom for geste, nom in vus}
        for g in prise["gestes"]:
            infos["gestes"].append({"secondes": age(g["t"])} | {k: v for k, v in g.items() if k not in ("t", "vue")} | ({"image": noms[id(g)]} if id(g) in noms else {}))
        fiche_ecrite = json.dumps(signalement.propre_tout(infos), ensure_ascii=False, indent=1, default=str).encode("utf-8")
        return {"signalement.json": fiche_ecrite, "image.png": ecran} | petites | parties

    return faire


# --- la partie ----------------------------------------------------------------------------------------


def lieu_de_la_partie(play) -> Lieu:
    """Ce que dit une partie a l'ecran (partie.Play)."""

    def date() -> str:
        return f"an {play.state.clock.year}, semaine {play.state.clock.week}"

    def lacher() -> None:
        play.let_go()
        if play.mp is None:
            glisse.hold(play.state)

    if MODE is not None:
        MODE.nouvelle_partie()
    return Lieu(lambda: fiche_de_la_partie(play) | {"date_du_jeu": date()}, lambda: play.chat_text is not None, date, lacher, lambda x, y: sous_la_souris(play, x, y), play.mp is not None)


def _nom_de_fenetre(play, cle: str) -> str:
    sorte, _deux, quoi = cle.partition(":")
    if sorte == "event":
        inst = events.find(play.state, play.ui["event_open"])
        return "la carte à décider" + (f" « {events.EVENTS[inst.event_id].title} »" if inst is not None else "")
    if sorte == "situation":
        inst = situations.find(play.state, play.ui["situation_open"])
        return f"la crise « {inst.sid} »" if inst is not None else "la crise"
    nom = {"card": "la fiche de la bande", "panel": "le panneau", "screen": "le grand écran", "tuto": "la fiche du tutoriel", "found": "la fondation du village", "fight": "la fiche d'un combat", "battle": "la bataille"}.get(sorte, sorte)
    return f"{nom} {quoi}" if sorte in ("panel", "screen") else nom


def sous_la_souris(play, x: int, y: int) -> dict:
    """Ce qu'il y a a cette place : la fenetre du dessus et ce qu'elle y
    viserait (fenetres.Win.hit), un morceau fixe de l'ecran, sinon la carte
    (la case, la bande du jeton). boite : la place de la fenetre."""
    r = play.renderer
    if play.settings.open:
        return {"dans": "les réglages"}
    if play.menu_open:
        return {"dans": "le menu", "vise": str(layout.menu_hit(r.menu_hits, x, y))}
    for win in reversed(list((getattr(r, "windows", None) or {}).values())):
        if _dans(win.box, x, y):
            vise = win.hit(x, y) if win.hit is not None else None
            dit = "le fond" if vise in win.bg or vise is None else str(vise)
            if win.key.startswith("event:") and isinstance(vise, int):
                inst = events.find(play.state, play.ui["event_open"])
                dit = f"choix {vise + 1} : {events.options_for(play.state, inst)[vise]['label']}"
            return {"dans": _nom_de_fenetre(play, win.key), "vise": dit, "boite": win.box}

    def carte_en_attente():
        uid = render_situations.banner_hit({k: v for k, v in r.event_hits.items() if isinstance(k, int)}, x, y)
        inst = events.find(play.state, uid) if uid is not None else None
        return events.EVENTS[inst.event_id].title if inst is not None else None

    fixes = (
        ("une carte à décider, dans la colonne", carte_en_attente),
        ("une crise, dans la barre du haut", lambda: render_situations.banner_hit(r.situation_hits, x, y)),
        ("le bord droit", lambda: layout.side_hit(r.side_hits, x, y)),
        ("la barre du haut", lambda: layout.hud_hit(r.hud_hits, x, y) if y < HUD_HEIGHT or _dans(r.hud_hits.get("pause_tag"), x, y) else None),
        ("les alertes", lambda: render_objectifs.alert_hit(r, x, y)),
        ("le chemin du premier village", lambda: render_objectifs.goal_hit(r, x, y)),
        ("le bouton des cartes", lambda: layout.map_mode_hit(r.mode_hits, x, y)),
        ("les nouvelles", lambda: layout.toast_hit(r.toast_hits, x, y)),
    )
    for nom, viser in fixes:
        vise = viser()
        if vise is not None:
            dit = vise if isinstance(vise, (str, int, tuple, list)) else getattr(vise, "text", type(vise).__name__)
            return {"dans": nom, "vise": str(dit)[:200]}
    out = {"dans": "la barre du haut" if y < HUD_HEIGHT else "la carte"}
    if y >= HUD_HEIGHT:
        jeton = partie_carte.token_at_pixel(play.state, x, y, play.zoom, *play.cam(), play.sw, play.sh, play.plaques())
        case = partie_carte.pixel_to_hex_globe(x, y, play.state.world, *play.cam(), *partie_carte.view_params(play.zoom, play.sw, play.sh, HUD_HEIGHT))
        if case is not None:
            out["case"] = [case.q, case.r]
        if jeton is not None:
            out["bande"] = {"numero": jeton[0].id, "peuple": jeton[0].tribe_id}
    return out


def _ouvert(play) -> tuple[str, dict]:
    """(l'ecran du dessus, en mots ; tout ce qui est ouvert)."""
    ui, state = play.ui, play.state
    tout: dict = {}
    if play.settings.open:
        tout["réglages"] = True
    if play.menu_open:
        tout["menu"] = True
    if ui["event_open"] is not None:
        inst = events.find(state, ui["event_open"])
        tout["carte à décider"] = events.EVENTS[inst.event_id].title if inst is not None else str(ui["event_open"])
    if ui["situation_open"] is not None:
        inst = situations.find(state, ui["situation_open"])
        tout["crise"] = inst.sid if inst is not None else str(ui["situation_open"])
    if ui["found"] is not None:
        tout["fondation du village"] = ui["found"]
    if play.open_fight is not None:
        tout["combat"] = True
    grand = play.covering_screen()
    if grand is not None:
        tout["grand écran"] = grand
    if play.side_panel:
        tout["panneau"] = play.side_panel
    if play.pinned_hex is not None:
        tout["lieu épinglé"] = [play.pinned_hex.q, play.pinned_hex.r]
    if ui.get("tuto") is not None:
        tout["tutoriel"] = True
    if play.show_engine:
        tout["fiche du moteur (F3)"] = True
    dessus = next(iter(tout.items()), None)
    if dessus is None:
        return "la carte", tout
    return dessus[0] + (f" : {dessus[1]}" if dessus[1] is not True else ""), tout


def fiche_de_la_partie(play) -> dict:
    state, ck = play.state, play.state.clock
    # LA PARTIE D'ABORD : son texte defait la semaine commencee (Play.
    # debug_text) ; tout ce qui suit parle de la partie gardee, celle que
    # l'ecran montre (sinon : une semaine absolue de trop).
    partie = {}
    try:
        partie["partie"] = play.debug_text()
    except Exception as err:  # noqa: BLE001 : une partie qui ne se sauve pas est un defaut a dire, pas une fermeture
        partie["partie_impossible"] = signalement.propre(f"{type(err).__name__} : {err}", noms=True)
    ecran, ouvert = _ouvert(play)
    bande = state.bands.get(play.selected) if play.selected is not None else None
    unite = None
    if bande is not None:
        unite = {
            "numero": bande.id, "gens": bande.population, "lieu": [bande.position.q, bande.position.r], "peuple": bande.tribe_id,
            "chef": bande.leader.name if bande.leader is not None else "",
        }
    peuple = state.tribes.get(state.viewer)
    journal = log_of(state, state.viewer).entries[-JOURNAL:]
    out = {
        "ecran": ecran,
        "ouvert": ouvert,
        "carte": dict(MAP_MODES).get(play.renderer.map_mode, play.renderer.map_mode),
        "unite_choisie": unite,
        "camera": {"yaw": play.globe_yaw, "pitch": play.globe_pitch, "roll": play.globe_roll, "zoom": play.zoom},
        "vitesse": ck.speed,
        "pause": ck.paused,
        "raison_de_la_pause": [str(v) for v in play.pause_why] if play.pause_why is not None else None,
        "a_plusieurs": play.mp.role if play.mp is not None else None,
        "peuple": {"numero": state.viewer, "nom": peuple.name if peuple is not None else "", "couleur": list(peuple.color) if peuple is not None else []},
        "moteur": [texte for texte, _ton in play.engine_lines()],
        "journal": [{"date": f"an {e.year}, semaine {e.week}", "sorte": e.kind.value, "texte": e.text, "detail": e.detail} for e in journal],
    }
    out["semaine_absolue"] = state.tick_count
    now = MODE.instant
    out["ordres"] = [{"secondes": round(o["t"] - now, 2), "semaine": o["semaine"], "ordre": o["ordre"]} for o in MODE.ordres]
    copie = MODE.copie_d_avant(state)
    if copie is not None:
        try:
            out["texte_d_avant"] = save_text(sim.state_of(state, copie["copie"]), play._save_view())
            out["partie_avant"] = {"secondes": round(copie["t"] - now, 2), "semaine": copie["semaine"], "ordre": copie["ordre"]}
        except Exception as err:  # noqa: BLE001 : la partie de maintenant part quand meme
            out["partie_avant_impossible"] = signalement.propre(f"{type(err).__name__} : {err}", noms=True)
    return out | partie


# --- entrer dans le mode ----------------------------------------------------------------------------------


def allumer() -> None:
    global MODE
    MODE = Cloche()
    theme.button = _bouton


def eteindre() -> None:
    global MODE
    MODE = None
    theme.button = _vrai_bouton


def entrer(renderer, horloge, args) -> bool:
    """Au lancement (app.run) : rien sans --debug ; avec, le code (donne avec
    lui, ou demande a l'ecran). Bon : le mode s'allume. Rend False si le
    joueur ferme la fenetre."""
    eteindre()
    voulu, code = signalement.demande(args)
    if not voulu:
        return True
    if code and signalement.code_bon(code):
        allumer()
        return True
    return _demander_le_code(renderer, horloge, "Ce n'est pas le bon code. Réessayez, ou jouez sans le mode debug." if code else "")


def _demander_le_code(renderer, horloge, note: str = "") -> bool:
    """Le petit ecran du code, avant le titre."""
    champ = Champ(signalement.CODE_MAX)
    cadence = Cadence()
    places: dict = {}
    pygame.key.start_text_input()
    essai = False  # l'image « on verifie » d'abord, puis le calcul (0,4 s)
    while True:
        cadence.tick(horloge)
        if essai:
            essai = False
            if signalement.code_bon(champ.texte):
                allumer()
                return True
            note = "Ce n'est pas le bon code. Réessayez, ou jouez sans le mode debug."
            champ = Champ(signalement.CODE_MAX)
        for event in pygame.event.get():
            geste = None
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.VIDEORESIZE:
                renderer.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
            elif event.type == pygame.TEXTINPUT:
                champ.ecrire(event.text)
            elif event.type == pygame.KEYDOWN:
                geste = {pygame.K_ESCAPE: "sans", pygame.K_RETURN: "valider", pygame.K_KP_ENTER: "valider"}.get(event.key)
                if geste is None:
                    champ.touche(event)
            elif event.type == pygame.KEYUP:
                champ.lache(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                geste = next((nom for nom, rect in places.items() if _dans(rect, *event.pos)), None)
            if geste == "sans":
                return True
            if geste == "valider" and champ.texte.strip():
                essai = True
        screen = renderer.screen
        places = _dessiner_le_code(screen, champ, "On vérifie..." if essai else note, essai)
        theme.end_frame(screen)
        pygame.display.flip()


def _dessiner_le_code(screen, champ, note: str, essai: bool) -> dict:
    w, h = screen.get_size()
    screen.fill(C.nuit)
    bw, bh = min(520, w - 20), 238
    bx, by = (w - bw) // 2, (h - bh) // 2
    theme.panel(screen, (bx, by, bw, bh), "pierre")
    theme.text(screen, "Mode debug", "h1", C.ocre_jaune, (bx + 28, by + 16))
    theme.text(screen, "Écrivez le code pour jouer avec la touche F8 « ça cloche ».", "petit", C.lin, (bx + 28, by + 54), bw - 56)
    champ.dessiner(screen, (bx + 28, by + 84, bw - 56, 40), 1, "Le code", "h3")
    if note:
        theme.text(screen, note, "petit", C.lin if essai else C.alerte, (bx + 28, by + 134), bw - 56)
    valider = (bx + bw - 28 - 170, by + bh - 54, 170, 36)
    sans = (valider[0] - 12 - 230, valider[1], 230, 36)
    mx, my = pygame.mouse.get_pos()
    theme.button(screen, sans, "Jouer sans debug", "second", True, _dans(sans, mx, my), key_hint="Échap")
    pret = bool(champ.texte.strip())
    theme.button(screen, valider, "Valider", "principal", pret, pret and _dans(valider, mx, my), key_hint="Entrée")
    return {"valider": valider, "sans": sans}
