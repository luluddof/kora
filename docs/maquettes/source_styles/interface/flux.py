from donnees import *
from src.kora import goods
for nom in ("an20","an48"):
    st,play,r=jeu(nom); s,b=village(st); now=st.world.hex_season(s.hex)
    print("==",nom,"gens",b.population,"stock",round(b.stock),"saison",now, "tick",st.tick_count)
    f=villages._forage_in(st,s,b.population); fish=goods.output(st,s,"pecheurs")
    print("cueillette/chasse par sem",{x[0]:round(f(x[0])) if False else None for x in []}, [(str(se),round(f(se)),n) for se,n in villages._to_harvest(st,s)],"peche",round(fish),"mange",b.population)
    keep=villages.GRAIN_ROT*villages.rot_mult(st,s); print("se gate par sem",round(b.stock*keep,1)); 
    print("recolte dans",villages.harvest_in(st,s),"attendue",round(villages.expected_harvest(st,s,b)),"max",round(villages.stock_max(b,st)))
    a=serie(st,s,b); print("vide",a["vide"],"perdus",a["perdus"])
    try: print("metiers",{k:v for k,v in vars(s.data).items() if k in("crafts","workers","jobs","trades")})
    except Exception as e: print(e)
    print([k for k in vars(s.data)])
    print("equipes",s.data.teams,"batiments",s.data.buildings,"champs",s.data.fields,"chantier",s.data.build)
    print("semaines de vivres",round(b.stock/b.population,1),"naissances/morts", __import__("src.kora.population",fromlist=["x"]).year_line(b.tally) if b.tally else "")
    from src.kora import render_village as rv
    print("croissance",rv.growth_line(st,b),[x for x in rv.growth_rows(st,b)][:8]); print("aujourdhui",rv.today_rows(st,s,b))
