"""Close-up review of the aankleding props in a row on the 1970s street (run: python tools/facade/aankleding_lineup.py).
Writes renders/stad/aankleding/ak_lineup.png."""
import sys, random, pathlib, math, numpy as np
sys.argv = [sys.argv[0], "--"]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import huistypes as ht, build_street as street, aankleding as ak
a = ht.parse(); a.samples = 64
sc, L, H, G, far, hz = ht.build("rijtjes_70", a)
coll = sc.collection; r = random.Random(1)
y = -G - 1.0
ak.kliko("k1", (2, y, 0), 0, "groen", coll, r, 14); ak.kliko("k2", (2.7, y, 0), 0.2, "grijs", coll, r)
ak.kliko("k3", (3.4, y, 0), -0.1, "blauw", coll, r)
ak.afvalcontainer("ac", (5.2, y - 0.3, 0), math.pi/2, "glas", coll, r)
ak.stroomkast("sk", (7.5, y, 0), 0, coll, r)
ak.verkeersbord("vb", (9.3, y - 0.8, 0), 0, ["bord_e1.png", "bord_a1_30.png"], coll, r)
ak.straatnaambord("sn", (10.6, y, 0), 0, coll)
ak.fietsenrek("fr", (12.5, y - 0.2, 0), -math.pi/2, 4, coll, r)
ak.plantenbak("pb", (17.5, y, 0), 0, coll, r)
ak.bankje("bk", (19.5, -G + 0.6, 0), math.pi, coll, r)
ak.bouwhek("bh", (22, y, 0), 0, 2, coll, r)
ak.plas("pl", (6, -G - 4.0, -0.135), 1.2, 0.6, coll, r)
ak.lap("lp", (1, -G - 6.0, -0.14), (3.5, -G - 4.5, -0.132), coll)
ak.scheve_tegels("st", (2.0), -G - 2.1, 5, 4, 0.0, coll, r)
sc.render.resolution_x, sc.render.resolution_y = 1600, 800
street.camera(sc, "ak_lineup", (4.5, -G - 6.5, 1.6), (4.5, -G - 0.5, 0.4), 24)
street.render(sc, "ak_lineup", pathlib.Path(__file__).resolve().parents[2] / "renders" / "stad" / "aankleding", np.random.default_rng(7), a.look, {})
