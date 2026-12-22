import sys; sys.stdout.reconfigure(encoding="utf-8")
from donnees import *
from src.kora import goods, sites as S, orders, points, bands as B, events, sim, globe, money
from src.kora.render import view_params, HUD_HEIGHT
from src.kora.path import astar
import copy
st,play,r=jeu("an20"); me=1
s,v=village(st); n=st.bands[63]; play.selected=63
h=orders.hints(st,63); print("HINTS",h); print("ORD",orders.band_actions(st,63))
sp=carte(st,play,r,s,800,470)
gcx,gcy,focal,dist=view_params(play.zoom,W,H,HUD_HEIGHT)
def hexa(x,y): return globe.pixel_to_hex_globe(x,y,st.world,play.globe_yaw,play.globe_pitch,play.globe_roll,gcx,gcy,focal,dist)
print("ici",round(B.forage_now(st,n)))
for y in range(90,820,60):
    row=[]
    for x in range(380,1140,60):
        hx=hexa(x,y)
        try:
            w=copy.copy(n); p=B.pursuit_path(st,n,v) if False else None
            q=B._at(n,(hx,points.home_point(st.world,hx) if hasattr(points,"home_point") else (0,0)))
            ok=B.enter_cost_for(st.world,hx,B._water_ok(st,me),B.costs_of(st,me))
            row.append(f"{B.forage_now(st,q):4.0f}/{points.lieux(st.world,n,hx):2d}" if ok else "  ----")
        except Exception as e: row.append("err"+repr(e)[:30])
    print(y," ".join(row))
print("argent an20",st.tribes[me].money, st.tribes[me].prestige)
print([k for k in st.__dict__])
