"""Les deux vraies cartes du jeu, sans interface, gardees en image (avec la place des gens)."""
from socle import *
from src.kora import points as pt
from src.kora.types import Hex
def village(st):
    s = next(s for s in st.sites.values() if s.kind == "village" and s.tribe_id == st.viewer); return s, st.bands[s.data.band]
out = {}
for sortie, nom, x, y, z in (("an20", "an20", 900, 470, 1), ("an20_loin", "an20", 910, 334, .74), ("an48", "an48", 1370, 400, 1)):
    st, play, r = jeu(nom); s, b = village(st)
    if z != 1: play.zoom *= z; play.zoom_goal = play.zoom
    print({k: getattr(play, k) for k in dir(play) if "zoom" in k and not callable(getattr(play, k))}); sp = carte(st, play, r, s, x, y)
    pygame.image.save(r.screen, str(ICI / f"carte_{sortie}.png"))
    out[sortie] = {st.bands[k].leader.name if hasattr(st.bands[k].leader, "name") else str(k): v for k, v in sp.items() if st.bands[k].tribe_id == st.viewer}
    if nom == "an20":
        n = st.bands[63]; u0, v0 = pt.site_point(s); lieux = {}
        def ll(u, v): return globe.lonlat_from_offset(*pt.to_colrow(u, v), st.world.width, st.world.height)
        a = ll(u0, v0)
        for dq, dr in ((-7, 5), (-6, 4), (-5, 5), (-4, 3), (-3, 3), (-2, 4), (0, 1), (-8, 3)):
            b_ = ll(*pt.center(Hex(n.position.q + dq, n.position.r + dr))); lieux[f"{dq},{dr}"] = (x + ECHELLE[0] * (b_[0] - a[0]), y - ECHELLE[1] * (b_[1] - a[1]))
        out["lieux" if z == 1 else "lieux_loin"] = lieux
(ICI / "places.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(out, ensure_ascii=False))
