"""X1 Racing: the X1 with wing, scoop, dive planes and a stripped cockpit without a big screen."""
import x1
from x1 import BODY, CABIN, HUBS, R, HALF, VIEWS, wheels

SPEC = dict(luikjes=((-.27, .60, .17, .026),), wissers=1, ev=3, kleur={**x1.KLEUR, "paint": (.045, .048, .054)})


def build(step=.02):
    return x1.build(step, race=True)
