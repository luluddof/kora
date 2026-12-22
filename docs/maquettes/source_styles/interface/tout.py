"""TOUT REFAIRE : les captures d'aujourd'hui, puis les maquettes (docs/maquettes/interface/).
python tout.py         les maquettes et les avant_* (une demi-minute)
python tout.py avant   d'abord toutes les captures de la 0.38 (interface/avant/), dont vient causes.png"""
import subprocess, sys
from pathlib import Path
ici = Path(__file__).resolve().parent
def va(*a): subprocess.run([sys.executable, *a], cwd=ici, check=True)
if "avant" in sys.argv[1:] or not (ici / "avant/an48_decisions.png").exists():
    for n in ("debut", "an20", "an48"): va("avant.py", n)
    for n in ("an20", "an48"): va("avant_ev.py", n)
va("ecrans.py", "avant", "jeu_A", "jeu_B", "jeu_debut", "village", "evenement", "peuple", "langage", "causes", "portes")
