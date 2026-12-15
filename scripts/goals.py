"""The goals the setups and fall rules are judged on.

  m2   the original tables: a close at least 20% above (rise) / below (fall) the setup-day close within 42 trading days (about two months)
  m1   a close at least 10% above / below the setup-day close within 21 trading days (about one month)
  w2   a close at least 10% above / below the setup-day close within 10 trading days (about two weeks)      (added 15 Dec 2026)
  w1   a close at least 10% above / below the setup-day close within 5 trading days (about one week)       (added 15 Dec 2026)
  w1s  a close at least 5% above / below the setup-day close within 5 trading days (about one week)        (added 15 Dec 2026)
The reversal is half the goal: a close that far below the setup-day close for a rise setup, or above it for a fall rule.

Every script that takes --goal calls use() first: it sets the horizon and the size of the move in the shared modules (setups_lib,
holdings_falls and, once imported, edge_model), so the studies, the models, the daily lists and the logs all follow the goal, and path()
gives each file the goal's suffix (data/setups.json -> data/setups_m1.json). The rules themselves (the twelve setups, the six fall rules)
are the same for both goals; only what counts as a success changes.
"""
import os

GOALS = {
    "m2": dict(h=42, up=0.20, down=0.20, rev=0.10, sfx="", up_txt="+20%", down_txt="−20%", within="within 42 trading days", span="two months"),
    "m1": dict(h=21, up=0.10, down=0.10, rev=0.05, sfx="_m1", up_txt="+10%", down_txt="−10%", within="within 21 trading days", span="one month"),
    "w2": dict(h=10, up=0.10, down=0.10, rev=0.05, sfx="_w2", up_txt="+10%", down_txt="−10%", within="within 10 trading days", span="two weeks"),
    "w1": dict(h=5, up=0.10, down=0.10, rev=0.05, sfx="_w1", up_txt="+10%", down_txt="−10%", within="within 5 trading days", span="one week"),
    "w1s": dict(h=5, up=0.05, down=0.05, rev=0.025, sfx="_w1s", up_txt="+5%", down_txt="−5%", within="within 5 trading days", span="one week"),
}
CUR = "m2"


def use(goal):
    """Switch the shared modules to this goal (call before any study, list or model code runs)."""
    global CUR
    if goal not in GOALS:
        raise SystemExit("unknown goal %r (use one of %s)" % (goal, ", ".join(GOALS)))
    g = GOALS[goal]
    import setups_lib as SL
    import holdings_falls as HF
    SL.HORIZON, SL.RISE, SL.REV = g["h"], g["up"], g["rev"]   # REV: the reversal of Table A (a close this far below the setup-day close)
    HF.M2, HF.FALL, HF.FALL_GAP = g["h"], g["down"], g["h"]
    HF.FREV = g["rev"]       # the fall variant's reversal: a close this far ABOVE the setup-day close within the window
    CUR = goal
    return g


def path(p, goal=None):
    """data/x.json -> data/x_m1.json for the one-month goal (_w2, _w1, _w1s for the newer ones); unchanged for the original goal."""
    g = GOALS[goal or CUR]
    if not g["sfx"]:
        return p
    base, ext = os.path.splitext(p)
    return base + g["sfx"] + ext


def pct(x):
    return "%d%%" % round(x * 100)
