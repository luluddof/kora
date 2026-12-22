"""Les vrais calculs de la faim (interface/donnees.py), gardes dans chiffres.json."""
import sys, json, types
from pathlib import Path
MOI = Path(__file__).resolve().parent; I = MOI.parent / "interface"; sys.path.insert(0, str(I))
import socle, donnees as D
from src.kora import points
out = {}
st, play, r = D.jeu("an20"); s, b = D.village(st); out["an20"] = dict(serie=D.serie(st, s, b), saisons=D.saisons(st, s.hex), clans={q.id: [q.leader.name, q.population] for q in st.bands.values() if q.tribe_id == st.viewer})
st, play, r = D.jeu("an48"); s, b = D.village(st)
import inspect, re
src = (I / "ecrans.py").read_text(encoding="utf-8"); a = src.index("def cas("); z = src.index("def perdus("); from src.kora import goods, villages
serie = D.serie; exec(src[a:z]); out["an48"] = dict(cas=cas(st, s, b), saisons=D.saisons(st, s.hex))
st, play, r = D.jeu("debut"); ilta = st.bands[1]; out["debut"] = dict(saisons=D.saisons(st, points.cell_of(st.world, *points.point_of(st.world, ilta))), clans={q.id: [q.leader.name, q.population] for q in st.bands.values() if q.tribe_id == st.viewer})
(MOI / "chiffres.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print({k: (v["vide"], v["perdus"], v["recolte"], v["creux"]) for k, v in out["an48"]["cas"].items()}, out["an48"]["saisons"]); print(out["an20"]["saisons"], out["an20"]["serie"]["vide"], out["an20"]["serie"]["recolte"], out["an20"]["clans"]); print(out["debut"])
