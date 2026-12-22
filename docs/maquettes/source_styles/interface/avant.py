"""Les ecrans d'aujourd'hui : captures et mesures. python avant.py [debut|an20|an48]"""
import sys
from socle import *
from src.kora import events, chiefs
from src.kora.events_data import EVENTS
from src.kora.partie import fresh_ui
nom = sys.argv[1]
st, play, r = jeu(nom)
OUT = ICI / "avant"; OUT.mkdir(exist_ok=True)
me = st.viewer
village = next((s for s in sorted(st.sites.values(), key=lambda s: s.id) if s.kind == "village" and s.tribe_id == me), None)
print(nom, "peuple", st.tribes[me].name, "village", village and village.name)
def shot(name, side=None, **ui):
    play.ui = fresh_ui(); play.ui.update(ui); play.side_panel = side
    image(play, r)
    pygame.image.save(r.screen, str(OUT / f"{nom}_{name}.png"))
    c = carte_couverte.measure(r, r.guet.rects); m, n, t = mesurer(r.screen)
    print(f"{name:28s} mots {m:4d} nombres {n:4d} carte {100*c['tout']:5.1f} % tailles {dict(sorted(t.items()))}")
shot("carte")
mine = [b for b in st.bands.values() if b.tribe_id == me]
b0 = play.selected
cible = next((b for b in mine if not b.village and not getattr(b, 'troop', None)), None)
if cible:
    play.selected = cible.id; shot("bande")
    if hasattr(play, "card_toggle"): play.card_toggle(); shot("bande_depliee"); play.card_toggle()
play.selected = b0
for side in ("savoirs", "tribu", "peuples", "journal"): shot(side, side)
if village:
    for page in ("village", "batiments", "metiers", "chef"): shot(f"village_{page}", village_open=village.id, village_page=page)
for name, key in (("commerce", "trade_open"), ("tresor", "treasury_open"), ("pays", "country_open"), ("decisions", "decisions_open")): shot(name, **{key: True})
shot("guerre", wars_open=True)
att = [e for e in st.events_pending] if hasattr(st, "events_pending") else []
print("cartes", [(k) for k in vars(st) if "event" in k or "card" in k])
if cible:
    play.selected = cible.id; shot("fondation", found=cible.id)
