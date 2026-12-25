"""LE SIGNALEMENT (« ça cloche », 2026-12-25) : ce que garde la touche F8 du
mode debug, et le code qui ouvre ce mode. L'ecran (la marque, la fiche, les
images) est dans cloche.py ; ici, rien n'importe pygame.

Le mode debug : Kora.exe --debug (demande), puis un code (code_bon). LE DEPOT
EST PUBLIC : le code n'y est jamais. Le source ne garde qu'un sel et une
empreinte lente (CODE_SEL, CODE_EMPREINTE : pbkdf2, CODE_TOURS tours, une
demi-seconde l'essai) ; tools/code_debug.py en tire un nouveau, les change
ici, et ecrit le code en clair dans code-debug.txt (jamais dans git).

Un signalement : UN fichier zip, facile a envoyer, dans le dossier
signalements a cote des sauvegardes (dossier) : image.png, avant/ (les
images d'avant l'appui), partie.json (la partie, que le jeu rouvre) et
signalement.json (la phrase, la version, l'ecran, les gestes, le journal).
Rien n'est jamais envoye, et la sauvegarde du joueur n'est jamais ecrite.
Ce qui part est nettoye (propre) : ni chemin de Windows, ni nom
d'utilisateur, ni adresse. L'ecriture se fait dans un fil a part (Depot),
d'un coup (un .tmp renomme). tools/signalements.py les relit.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sys
import threading
import time
import zipfile
from collections import deque
from pathlib import Path

from src.kora import persist

# --- le code --------------------------------------------------------------------------
# Ecrits par tools/code_debug.py (jamais a la main).
CODE_SEL = "3bc61a4ef6e169859e155f439c26fb26"
CODE_EMPREINTE = "aab55d8f5fb22fed1f52cbf12c975e7ab98b04f5e4232edb1f1fe6e6f4bf63a2"
CODE_TOURS = 600_000
# Les lettres d'un code tire : ni I, L, O, 0, 1 (elles se confondent).
CODE_LETTRES = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LONGUEUR = 8
CODE_MAX = 32


def demande(args) -> tuple[bool, str]:
    """(le mode debug est-il demande, le code donne avec lui) : --debug, ou
    --debug=CODE. Tout autre argument est ignore."""
    voulu, code = False, ""
    for arg in args or ():
        if arg == "--debug":
            voulu = True
        elif arg.startswith("--debug="):
            voulu, code = True, arg.split("=", 1)[1]
    return voulu, code


def code_ecrit(texte: str) -> str:
    """Le code tel qu'on le compare : en capitales, sans espace ni tiret (on
    l'ecrit comme on veut)."""
    return "".join(c for c in str(texte).upper() if c.isalnum())[:CODE_MAX]


def empreinte(code: str, sel: str, tours: int) -> str:
    return hashlib.pbkdf2_hmac("sha256", code_ecrit(code).encode("utf-8"), bytes.fromhex(sel), tours).hex()


def code_bon(texte: str) -> bool:
    """Est-ce le bon code ? Lent expres (CODE_TOURS) ; sans code dans le
    source, aucun n'est bon."""
    if not CODE_SEL or not CODE_EMPREINTE or not code_ecrit(texte):
        return False
    return hmac.compare_digest(empreinte(texte, CODE_SEL, CODE_TOURS), CODE_EMPREINTE)


# --- ce qui ne part jamais ---------------------------------------------------------------

CHEMIN = "<chemin>"
ADRESSE = "<adresse>"
NOM = "<nom>"
# Un chemin de Windows va jusqu'a un guillemet ou la fin de la ligne (un nom
# d'utilisateur peut avoir un espace ou une apostrophe).
_CHEMINS = re.compile(r"(?:\\\\\?\\)?(?<!\w)[A-Za-z]:[\\/][^\"<>|\r\n]*|\\\\[\w.$-]+\\[^\"<>|\r\n]*|/(?:home|Users)/[^\s\"']+")
# Ce qu'on garde d'un chemin : la fin, dans le jeu, ou le nom d'un fichier.
_DU_JEU = re.compile(r"(?:src[\\/]+kora|tools|tests)[\\/]+[\w.-]+\.py\b")
_FICHIER = re.compile(r"[\\/]([\w.-]+\.(?:py|json|txt|png|dll|exe|tmp|zip))\b[^\\/]*$")
_IPV4 = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?::\d{1,5})?(?![\d.])")
_IPV6 = re.compile(r"(?<![\w:])(?=[0-9A-Fa-f:]*::|(?:[0-9A-Fa-f]{1,4}:){7})[0-9A-Fa-f:]{3,}(?:%\w+)?(?![\w:])")
_COURRIEL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _chemin_court(match) -> str:
    chemin = match.group(0)
    jeu = _DU_JEU.search(chemin)
    if jeu:
        return re.sub(r"[\\/]+", "/", jeu.group(0))
    fichier = _FICHIER.search(chemin)
    return CHEMIN + ("/" + fichier.group(1) if fichier else "")


def _noms_de_la_machine() -> list[str]:
    """Le nom d'utilisateur et celui de l'ordinateur."""
    noms = {os.environ.get(cle, "") for cle in ("USERNAME", "USER", "COMPUTERNAME", "USERDOMAIN")}
    try:
        noms.add(Path.home().name)
    except (RuntimeError, OSError):
        pass
    return sorted((n for n in noms if len(n) >= 2), key=len, reverse=True)


def propre(texte: str, noms: bool = False) -> str:
    """Le texte sans chemin, sans adresse. noms : ote aussi le nom
    d'utilisateur et celui de l'ordinateur (un texte de la machine : une
    erreur) ; pas dans une phrase du joueur ni un nom du jeu, ou le meme mot
    dirait autre chose."""
    texte = _CHEMINS.sub(_chemin_court, str(texte))
    texte = _COURRIEL.sub(ADRESSE, texte)
    texte = _IPV6.sub(ADRESSE, _IPV4.sub(ADRESSE, texte))
    if noms:
        for nom in _noms_de_la_machine():
            texte = re.sub(rf"(?<!\w){re.escape(nom)}(?!\w)", NOM, texte, flags=re.IGNORECASE)
    return texte


def propre_tout(chose):
    """propre, sur chaque texte d'une fiche (dict, listes)."""
    if isinstance(chose, str):
        return propre(chose)
    if isinstance(chose, dict):
        return {cle: propre_tout(v) for cle, v in chose.items()}
    if isinstance(chose, (list, tuple)):
        return [propre_tout(v) for v in chose]
    return chose


ERREUR_LIGNES = 60


def derniere_erreur() -> dict | None:
    """La fin de kora_erreur.txt (persist.error_path) et sa date ; None s'il
    n'y en a pas."""
    chemin = persist.error_path()
    try:
        texte = chemin.read_text(encoding="utf-8", errors="replace")
        quand = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(chemin.stat().st_mtime))
    except OSError:
        return None
    return {"date": quand, "texte": propre("\n".join(texte.splitlines()[-ERREUR_LIGNES:]), noms=True)}


# --- l'ecriture ------------------------------------------------------------------------------


def dossier() -> Path:
    """Le dossier des signalements, a cote de celui des sauvegardes."""
    return persist.default_save_path().parent.parent / "signalements"


# Deja comprimes : ranges tels quels.
_DEJA_PETITS = (".png", ".jpg")


def ecrire(contenu: dict, ou: Path | None = None, quand=None) -> Path:
    """Le zip d'un signalement ({nom : octets}), ecrit d'un coup : jamais un
    fichier a moitie, jamais un ancien ecrase. Leve OSError si le disque
    refuse."""
    ou = Path(ou) if ou is not None else dossier()
    quand = quand or time.localtime()
    ou.mkdir(parents=True, exist_ok=True)
    nom = time.strftime("signalement-%Y-%m-%d_%Hh%Mm%S", quand)
    chemin, n = ou / f"{nom}.zip", 2
    while chemin.exists():
        chemin, n = ou / f"{nom}-{n}.zip", n + 1
    tmp = chemin.with_name(chemin.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for fichier, octets in contenu.items():
                info = zipfile.ZipInfo(fichier, date_time=tuple(quand)[:6])
                info.compress_type = zipfile.ZIP_STORED if fichier.endswith(_DEJA_PETITS) else zipfile.ZIP_DEFLATED
                z.writestr(info, octets)
        os.replace(tmp, chemin)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    return chemin


class Depot:
    """Ecrit les signalements dans un fil a part (l'image ne se fige pas), l'un
    apres l'autre. Un paquet : {"contenu" : une fonction, faite dans le fil,
    qui rend {nom : octets} ; "quand"}. take() rend ce qui s'est fini depuis
    l'appel d'avant : (paquet, chemin, "") ou (paquet, None, pourquoi) ;
    chaque paquet donne UN resultat, toujours.

    LA FILE NE SE REMPLACE JAMAIS (2026-12-25 : un testeur, « On garde tout
    cela... » reste a l'ecran 5 fois sur 29, le zip pourtant ecrit). C'etait
    une liste que take echangeait contre une vide, a chaque image ; le fil
    faisait self._finis.append((chemin, chemin.stat()...)) : Python lit la
    liste, PUIS demande la taille du fichier au disque et laisse alors tourner
    le jeu, qui echange la liste ; le resultat s'ajoutait a l'ancienne, que
    personne ne relit (mesure : 29 perdus sur 200)."""

    def __init__(self) -> None:
        self._fil: threading.Thread | None = None
        self._finis: deque = deque()

    def occupe(self) -> bool:
        """Un signalement s'ecrit encore."""
        return self._fil is not None and self._fil.is_alive()

    def wait(self) -> None:
        if self._fil is not None:
            self._fil.join()

    def start(self, paquet: dict) -> None:
        avant = self._fil

        def work() -> None:
            if avant is not None:
                avant.join()
            fini = (paquet, None, "l'écriture s'est arrêtée")
            try:
                fini = (paquet, ecrire(paquet["contenu"](), quand=paquet["quand"]), "")
            except OSError as err:
                fini = (paquet, None, propre(err.strerror or type(err).__name__, noms=True))
            except Exception as err:  # noqa: BLE001 : un signalement rate ne casse pas le jeu, il le dit
                fini = (paquet, None, propre(f"{type(err).__name__} : {err}", noms=True))
            finally:
                self._finis.append(fini)

        # Pas un fil "daemon" : quitter le jeu juste apres « Garder » attend la
        # fin de l'ecriture.
        fil = threading.Thread(target=work, name="kora-signalement")
        fil.start()
        self._fil = fil

    def take(self) -> list:
        return [self._finis.popleft() for _ in range(len(self._finis))]


def montrer_dossier() -> bool:
    """Ouvre le dossier des signalements dans l'Explorateur ; False sinon."""
    try:
        os.startfile(dossier())
    except (OSError, AttributeError):
        return False
    return True


def machine() -> dict:
    """La machine, sans rien qui dise a qui elle est."""
    systeme = sys.getwindowsversion() if hasattr(sys, "getwindowsversion") else None
    return {
        "systeme": f"Windows {systeme.major}.{systeme.minor}.{systeme.build}" if systeme else sys.platform,
        "coeurs": os.cpu_count(),
        "exe": bool(getattr(sys, "frozen", False)),
    }
