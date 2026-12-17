import math

import pandas as pd

from analytics import rotation as rot


def _df(closes):
    return pd.DataFrame({"Close": closes})


def test_pct_change_and_short_history():
    assert math.isclose(rot.pct_change(_df([100, 110])), 10.0)
    assert math.isnan(rot.pct_change(_df([100])))
    assert math.isnan(rot.pct_change(None))


def test_rotation_ranks_sectors_and_computes_spreads():
    px = {"XLK": _df([100] * 5 + [100, 102]), "XLU": _df([100] * 5 + [100, 99]),
          "IWM": _df([100, 101]), "SPY": _df([100, 100.5])}
    r = rot.rotation(px, {"XLK": "Tech", "XLU": "Utilities", "XLE": "Energy"})
    assert [t for t, *_ in r["sectors"]] == ["XLK", "XLU"]            # XLE has no data, dropped
    small = dict((lbl, s) for lbl, s, *_ in r["factors"])["Small vs large caps"]
    assert math.isclose(small, 0.5)
    md = "\n".join(rot.markdown(r))
    assert "Leader: Tech" in md and "Small vs large caps" in md
