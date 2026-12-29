"""L'ARBRE QUI POUSSE dans une VRAIE partie, sans ecran (jamais pygame).

    python tools/essai_arbre.py neuve ANS [graine] [planete]      une partie neuve : les peuples, leur direction, leurs inventions
    python tools/essai_arbre.py ouvre PARTIE.json ANS             une partie copiee, l'arbre allume
"""
import statistics
import sys
import time

sys.path.insert(0, ".")
from src.kora import arbre, inventer as iv, persist, planets, sim, tech  # noqa: E402
from src.kora.gestes import USAGES  # noqa: E402
from src.kora.world import load_world  # noqa: E402


def peuple(state, t):
    s = t.savoir
    d = sorted(s.direction.items(), key=lambda x: -x[1])[:4]
    vives = [x for x in s.techniques if not x.morte]
    nees = [x for x in s.techniques if x.ne > 0]
    print(f"{t.name[:12]:13}{'JOUEUR ' if t.is_player else ''}gens {arbre.gens_de(state, t.id):4} | {' '.join(f'{u} {100 * v:.0f}%' for u, v in d)} | {len(vives)} vivantes, {len(nees)} nees, {sum(len(x) for x in s.facons.values())} facons | {len(t.knowledge)} marques"
          f" | progres {' '.join(f'{u[:4]}{arbre.progres(s, u):.2f}' for u in USAGES)}")


def tourne(state, ans, detail):
    debut, pas = time.perf_counter(), []
    for n in range(ans * 52):
        t0 = time.perf_counter()
        sim.tick(state)
        pas.append(1000 * (time.perf_counter() - t0))
        if state.last_error:
            print("ERREUR", state.last_error, "\n", state.last_trace)
            sys.exit(1)
        if (n + 1) % (52 * detail) == 0:
            vivants = [t for t in state.tribes.values() if t.savoir is not None and arbre.gens_de(state, t.id)]
            print(f"== an {state.clock.year} : {len(vivants)} peuples ; semaine {statistics.median(pas[-52 * detail:]):.0f} ms (la plus lente {max(pas[-52 * detail:]):.0f}) ; {time.perf_counter() - debut:.0f} s")
            sys.stdout.flush()
            for t in sorted(vivants, key=lambda t: -arbre.gens_de(state, t.id))[:7]:
                peuple(state, t)
    return state


if __name__ == "__main__":
    if sys.argv[1] == "neuve":
        ans = int(sys.argv[2])
        graine = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        monde = planets.load(sys.argv[4]) if len(sys.argv) > 4 else load_world()
        st = sim.new_game(monde, setup={"seed": graine, "vivant": True})
        tourne(st, ans, 2)
    else:
        import json
        d = json.load(open(sys.argv[2], encoding="utf-8"))
        monde = planets.load(persist.map_id(d))
        st, _vue = persist.load_game(__import__("pathlib").Path(sys.argv[2]), monde)
        arbre.allumer(st)
        for t in sorted((t for t in st.tribes.values() if t.savoir), key=lambda t: -arbre.gens_de(st, t.id))[:5]:
            peuple(st, t)
        tourne(st, int(sys.argv[3]), max(1, int(sys.argv[3]) // 2))
