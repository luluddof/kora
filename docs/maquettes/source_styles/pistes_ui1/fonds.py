"""Les vraies cartes, sans interface, une fois pour toutes (fond_*.png + lieux.json).
On dessine 52 pixels plus haut et on coupe : la carte remplit toute l'image."""
import json, sys
import socle
socle.H = 864 + 52
from donnees import *
P = json.loads((ICI / "lieux.json").read_text()) if (ICI / "lieux.json").exists() else {}
def garder(r, nom, sp, st):
    pygame.image.save(r.screen.subsurface((0, 52, W, 864)), str(ICI / f"fond_{nom}.png"))
    P[nom] = {(st.bands[i].leader.name if st.bands[i].tribe_id == 1 else str(i)): (round(x), round(y - 52)) for i, (x, y, _) in sp.items() if i in st.bands}
    print(nom, P[nom])
st, play, r = jeu("an20"); s, b = village(st); play.selected = 63
garder(r, "chiffres_carte", carte(st, play, r, s, 790, 470 + 52), st)
garder(r, "lieu_carte", carte(st, play, r, s, 900, 470 + 52), st)
st, play, r = jeu("an48"); s, b = village(st)
garder(r, "chiffres_village", carte(st, play, r, s, 1240, 470 + 52), st)
sp = carte(st, play, r, s, 850, 400 + 52); z = play.zoom
play.zoom = z * float(sys.argv[1] if len(sys.argv) > 1 else 3.2); socle._NUE = True; r._gpu_key = None; image(play, r, 2)
garder(r, "lieu_village", {}, st)
# le jeu ne s'approche pas plus : on agrandit l'image (aplats), le village pose en (835, 390)
def agrandir(nom, k, vx, vy, x, y):
    im = pygame.image.load(str(ICI / f"fond_{nom}.png")).convert(); r = pygame.Rect(round(vx - x / k), round(vy - y / k), round(W / k), round(864 / k)); print(r)
    pygame.image.save(pygame.transform.smoothscale(im.subsurface(r), (W, 864)), str(ICI / f"fond_{nom}.png"))
agrandir("lieu_village", 1.4, 938, 371, 835, 390)
(ICI / "lieux.json").write_text(json.dumps(P))
from src.kora import globe, points
a = st.bands[b.id]; q = [(x.id, x.population, points.lieux(st.world, a, x)) for x in st.bands.values() if x.tribe_id == 64]; print("Lilimae", q)
from src.kora import points as pt
la = globe.lonlat_from_offset(*pt.to_colrow(*pt.point_of(st.world, a)), st.world.width, st.world.height)
for x in st.bands.values():
    if x.tribe_id == 64: lb = globe.lonlat_from_offset(*pt.to_colrow(*pt.point_of(st.world, x)), st.world.width, st.world.height); print("est", round(math.degrees(lb[0] - la[0]), 2), "nord", round(math.degrees(lb[1] - la[1]), 2))
