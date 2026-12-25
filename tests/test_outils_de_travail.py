"""Les outils des sessions de travail : la recherche dans les notes
(tools/notes.py regles, demandes, suite) et rejouer une partie par le code
(tools/rejouer.py)."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import notes  # noqa: E402
import rejouer  # noqa: E402

from src.kora import objectifs, persist, planets, sim  # noqa: E402

PAQUETS = [("4.1 Le temps", "  - LA PAUSE ne vient jamais seule.\n    Elle se dit."), ("4.10 L'ecran", "  - LA BULLE dit la pause."), ("4.10 L'ecran", "  - Une fenêtre se ferme.")]


def test_a_search_puts_the_closest_rules_first():
    out = notes.chercher(PAQUETS, ["bulle", "PAUSE"])
    assert "LA BULLE" in out and "ne vient jamais" not in out and out.endswith("1 sur 3.")
    assert "se ferme" in notes.chercher(PAQUETS, ["fenetre"]), "sans accent, le mot se trouve"
    presque = notes.chercher(PAQUETS, ["fenetre", "bulle"])
    assert "Aucune ne contient TOUS les mots" in presque and "LA BULLE" in presque
    assert "Essayer la racine" in notes.chercher(PAQUETS, ["zzz"])


def test_a_common_word_stays_short_and_hides_nothing():
    longs = [("4.1", f"  - REGLE {i} sur la bulle " + "x" * 2000) for i in range(12)]
    court, tout = notes.chercher(longs, ["bulle"]), notes.chercher(longs, ["bulle"], tout=True)
    assert len(court) < notes.MONTRE + 3000 < len(tout)
    assert all(f"REGLE {i} " in court for i in range(12)), "une regle coupee garde sa premiere ligne"


def test_the_real_notes_answer():
    assert len(notes.regles()) > 200 and len(notes.demandes()) > 100
    assert "Version" not in notes.suite()[:200] and "Fait" in notes.suite()


def test_a_redirected_output_never_breaks():
    """Vers un fichier, la sortie de Windows refusait « − » (2026-12-25)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "notes.py"), "regles", "--tout", "vivres"], capture_output=True, env=env, cwd=ROOT)
    assert r.returncode == 0 and "vivres" in r.stdout.decode("utf-8")


def test_a_kept_game_replays_the_same_weeks(tmp_path):
    jeu = sim.new_game(planets.load(planets.default_id()), setup={"seed": 3})
    chemin = tmp_path / "partie.json"
    chemin.write_text(persist.save_text(jeu), encoding="utf-8")
    avant = chemin.read_bytes()
    a, b = rejouer.ouvrir(chemin), rejouer.ouvrir(chemin)
    rejouer.semaine(a, 3)
    for _ in range(3):
        sim.tick(b)
    assert persist.save_text(a) == persist.save_text(b) and chemin.read_bytes() == avant
    dit = rejouer.ligne(a, a.viewer, ['objectifs.food_account(st, moi)["head"]'])
    assert objectifs.food_account(a, a.viewer)["head"] in dit
