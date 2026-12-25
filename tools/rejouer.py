"""REJOUER UNE PARTIE PAR LE CODE, sans fenetre : la partie d'un signalement
(partie.json, tools/signalements.py ouvrir) ou une copie d'une sauvegarde.

    python tools/rejouer.py PARTIE.json                 ce que le jeu en dit, maintenant
    python tools/rejouer.py PARTIE.json 8               puis 8 semaines, une ligne chacune
    python tools/rejouer.py PARTIE.json 8 --peuple 3    les bandes d'un autre peuple
    python tools/rejouer.py PARTIE.json 8 --voir "st.clock.speed" --voir "len(st.bands)"
                                                        ces valeurs, chaque semaine

    python tools/rejouer.py DOSSIER                     un signalement deplie : sa partie d'AVANT le
                                                        dernier choix, puis ses ordres, semaine par
                                                        semaine, jusqu'au moment de F8

Le fichier n'est JAMAIS ecrit. Dans --voir (une expression de Python, ecrite par
celui qui lance l'outil, jamais tiree d'un signalement) : st (la partie), moi (le
peuple regarde), miennes (ses bandes), et tout module du jeu par son nom
(objectifs.food_account(st, moi)["head"]).

Dans un script : from rejouer import ouvrir, semaine ; st = ouvrir("partie.json") ;
semaine(st). Le meme depart donne les memes semaines : le jeu est deterministe. Une
carte a decider attend sa reponse comme dans le jeu, puis prend le choix d'office.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def ouvrir(chemin):
    """La partie (GameState) d'un fichier du jeu ; le fichier n'est pas touche."""
    from src.kora import persist, planets

    data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    lu = persist.game_from_json(data, planets.load(persist.map_id(data)))
    if lu is None:
        raise SystemExit(f"{Path(chemin).name} : ce n'est pas une partie de Kora (ou elle est abimee).")
    return lu[0]


def semaine(st, n: int = 1) -> None:
    from src.kora import sim

    for _ in range(n):
        sim.tick(st)


def signalement(dossier):
    """(la partie d'avant, ses ordres [(semaine, ordre)], la semaine de F8) d'un
    signalement deplie."""
    dossier = Path(dossier)
    fiche = json.loads((dossier / "signalement.json").read_text(encoding="utf-8"))
    avant = fiche.get("partie_avant")
    if not avant or not (dossier / "partie_avant.json").is_file():
        raise SystemExit("Ce signalement n'a pas de partie d'avant (aucun choix ni ordre recent) : rejouer partie.json.")
    ordres = [(o["semaine"], o["ordre"]) for o in fiche.get("ordres", ()) if o["secondes"] >= avant["secondes"]]
    return ouvrir(dossier / "partie_avant.json"), ordres, fiche["semaine_absolue"]


def rejouer_signalement(dossier, dire=lambda st, quoi: None):
    """Refait ce que le joueur a vecu ; rend la partie au moment de F8.
    dire(st, "") apres chaque semaine, dire(st, texte) apres chaque ordre."""
    from src.kora import commands

    st, ordres, fin = signalement(dossier)
    dire(st, "")
    while True:
        while ordres and ordres[0][0] <= st.tick_count:
            ordre = ordres.pop(0)[1]
            dire(st, f"ordre {ordre} : {commands.apply(st, ordre).get('msg') or 'fait'}")
        if st.tick_count >= fin:
            return st
        semaine(st)
        dire(st, "")


class _Noms(dict):
    """Les noms d'une expression : ceux qu'on donne, sinon un module du jeu."""

    def __missing__(self, nom):
        try:
            return importlib.import_module(f"src.kora.{nom}")
        except ModuleNotFoundError:
            raise KeyError(nom) from None


def ligne(st, moi, voir=()) -> str:
    miennes = [b for b in st.bands.values() if b.tribe_id == moi and b.population > 0]
    if not voir:
        from src.kora import chiefs

        gens = ", ".join(f"{chiefs._name(b)} {b.population} gens {round(b.stock)} vivres" for b in miennes[:6])
        return f"semaine {st.tick_count} : {sum(b.population for b in miennes)} gens, {round(sum(b.stock for b in miennes))} vivres | {gens}"
    noms = _Noms(st=st, moi=moi, miennes=miennes)
    return f"semaine {st.tick_count} : " + " | ".join(f"{v} = {eval(v, {}, noms)!r}" for v in voir)


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    voir, peuple, reste, i = [], None, [], 0
    while i < len(argv):
        if argv[i] in ("--voir", "--peuple") and i + 1 < len(argv):
            if argv[i] == "--voir":
                voir.append(argv[i + 1])
            else:
                peuple = int(argv[i + 1])
            i += 2
        else:
            reste.append(argv[i])
            i += 1
    if reste and Path(reste[0]).is_dir():
        def dire(st, quoi):
            print(("  " + quoi + "\n" if quoi else "") + ligne(st, st.viewer if peuple is None else peuple, voir))

        rejouer_signalement(reste[0], dire)
        return 0
    if not reste or not Path(reste[0]).is_file():
        print(__doc__)
        return 2
    st = ouvrir(reste[0])
    moi = st.viewer if peuple is None else peuple
    print(ligne(st, moi, voir))
    for _ in range(int(reste[1]) if len(reste) > 1 else 0):
        semaine(st)
        print(ligne(st, moi, voir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
