import sys; sys.stdout.reconfigure(encoding="utf-8")
from donnees import *
from src.kora import goods, sites as S, orders, points, bands as B, events, sim, globe, money, batiments
from src.kora.render import view_params, HUD_HEIGHT
import copy
for nom in ("an20","an48"):
    st,play,r=jeu(nom); me=1
    print("=====",nom)
    for i in events.pending(st,me):
        ev=events.EVENTS[i.event] if hasattr(events,"EVENTS") and hasattr(i,"event") else None
        print(vars(i))
        try:
            print(ev.title)
            for o in ev.options: print("  -",o.label, events.summary_chips(st,i,o))
        except Exception as e: print(repr(e))
    s,v=village(st)
    if nom=="an20":
        n=st.bands[63]
        sp=carte(st,play,r,s,800,470)
        gcx,gcy,focal,dist=view_params(play.zoom,W,H,HUD_HEIGHT)
        for lab,x,y in (("savane ouest",500,330),("nord",570,150),("sud",800,750),("sud2",800,770),("confluent",560,90),("ouest riv",450,490)):
            hx=globe.pixel_to_hex_globe(x,y,st.world,play.globe_yaw,play.globe_pitch,play.globe_roll,gcx,gcy,focal,dist)
            q=B._at(n,(hx,(0,0))); p=B._provisions(st,q)
            m=copy.copy(n); keep=(n.order,n.path,n.aim_u,n.aim_v); B.set_goto(st,63,hx); w=len(B.route_of(st,n)); n.order,n.path,n.aim_u,n.aim_v=keep
            print(lab,(x,y),"collecte",round(B.forage_now(st,q)),"hiver",round(p["winter"]),"sem",w,"lieues",points.lieux(st.world,n,hx),"creux",round(p["low"]), st.world.terrain_at(hx) if hasattr(st.world,"terrain_at") else "")
    t=st.tribes[me]
    h=[]
    st2=copy.deepcopy(st) if False else st
    a=(t.money,t.prestige,sum(b.stock for b in st.bands.values() if b.tribe_id==me),v.stock,sum(b.population for b in st.bands.values() if b.tribe_id==me)); h.append(a)
    for _ in range(9):
        sim.tick(st); h.append((round(t.money,1),t.prestige,round(sum(b.stock for b in st.bands.values() if b.tribe_id==me)),round(v.stock),sum(b.population for b in st.bands.values() if b.tribe_id==me)))
    print(h)
