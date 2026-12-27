"""python tools/city/test_wegvrij.py: a quay tree goes to the house side of the road, never into the canal (27-12, Museumplein)."""
import wegvrij as w

wet = (-671.5, 108.6)
assert not w.dry(*wet) and w.dry(-673.8, 118.3)
q = w.free(*wet, w.TREE, w.dry, 20)
assert q and q[1] > 114 and w.dry(*q) and w.depth(*q, w.TREE)[0] < 0.01, q
assert w.free(-673.8, 118.3, w.TREE, w.dry, 20) == (-673.8, 118.3)
print("ok", q)
