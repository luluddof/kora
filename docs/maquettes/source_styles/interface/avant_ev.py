import sys
from socle import *
from src.kora.partie import fresh_ui
nom = sys.argv[1]
st, play, r = jeu(nom); OUT = ICI / "avant"
for i in list(st.events.pending):
    if i.tribe_id != st.viewer: continue
    play.ui = fresh_ui(); play.open_event(i.uid); image(play, r)
    pygame.image.save(r.screen, str(OUT / f"{nom}_ev_{i.event_id}.png")); m, n, t = mesurer(r.screen)
    c = carte_couverte.measure(r, r.guet.rects); print(i.event_id, m, n, round(100*c["tout"], 1), t)
play.ui = fresh_ui()
play.close_event() if hasattr(play, "close_event") else None
# la bulle de l'alerte
image(play, r)
if r.alert_hits:
    print(r.alert_hits); x, y, w, h = r.alert_hits[0][0]
    pygame.mouse.get_pos = lambda: (x + 60, y + 12)
    image(play, r, 90); pygame.image.save(r.screen, str(OUT / f"{nom}_bulle.png")); print(mesurer(r.screen))
