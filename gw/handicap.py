"""On-camera handicap, World Handicap System method (as Handicap Tracker uses).

Only clean stroke-play rounds count (no mulligans, no scrambles, all putts holed).
Score differential = (113 / slope) x (adjusted gross - course rating - PCC).
Index = average of the lowest differentials from the latest 20, per the WHS table below.
9-hole rounds are paired in date order into 18-hole scores.
Not modelled yet: soft and hard caps, exceptional-score reduction, net double bogey (AGS is
entered already adjusted).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

# rounds available -> (how many lowest to average, adjustment)
WHS_TABLE = {3: (1, -2.0), 4: (1, -1.0), 5: (1, 0.0), 6: (2, -1.0), 7: (2, 0.0), 8: (2, 0.0),
             9: (3, 0.0), 10: (3, 0.0), 11: (3, 0.0), 12: (4, 0.0), 13: (4, 0.0), 14: (4, 0.0),
             15: (5, 0.0), 16: (5, 0.0), 17: (6, 0.0), 18: (6, 0.0), 19: (7, 0.0), 20: (8, 0.0)}


@dataclass
class R:
    played: datetime
    holes: int
    adjusted_gross: int
    course_rating: float
    slope: int
    pcc: int = 0


def differential(adjusted_gross: float, course_rating: float, slope: int, pcc: int = 0) -> float:
    return round((113 / slope) * (adjusted_gross - course_rating - pcc), 1)


def _combine_nines(rounds: list[R]) -> list[R]:
    out, pending = [], None
    for r in sorted(rounds, key=lambda x: x.played):
        if r.holes == 18:
            out.append(r)
        elif pending is None:
            pending = r
        else:
            # two 9s make one 18: add scores and ratings, average the slopes
            out.append(R(r.played, 18, pending.adjusted_gross + r.adjusted_gross,
                         pending.course_rating + r.course_rating, round((pending.slope + r.slope) / 2),
                         max(pending.pcc, r.pcc)))
            pending = None
    return out


def handicap_index(rounds: list[R]) -> dict:
    eighteens = sorted(_combine_nines(rounds), key=lambda x: x.played)[-20:]
    diffs = [differential(r.adjusted_gross, r.course_rating, r.slope, r.pcc) for r in eighteens]
    n = len(diffs)
    if n < 3:
        return {"index": None, "rounds_counted": n, "needed": 3 - n, "used": []}
    k, adj = WHS_TABLE[n]
    lowest = sorted(diffs)[:k]
    idx = round(sum(lowest) / k + adj, 1)
    return {"index": min(idx, 54.0), "rounds_counted": n, "used": lowest, "differentials": diffs}
