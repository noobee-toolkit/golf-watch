"""Spoiler-free titles. A title is masked until you've finished the video.

Creator titles often give the result away ("I BROKE 50!", "He beat me by 1", "Shot -6").
The rules here remove the result-bearing part and keep enough to know what the video is.
"""
from __future__ import annotations

import re

_PATTERNS = [
    (re.compile(r"(?i)\b(hole[- ]in[- ]one|albatross|ace)\b"), "…"),
    # explicit scores and margins: -6, +3, 2&1, 3 up, 71, "shot 68"
    (re.compile(r"\(\s*[+-]?\d{1,2}\s*\)"), ""),
    (re.compile(r"\b\d\s*&\s*\d\b"), "▢"),
    (re.compile(r"\b\d\s*(up|down|UP|DOWN)\b"), "▢"),
    (re.compile(r"(?i)\b(shot|shoot|shooting|scored?)\s+(a\s+)?[+-]?\d{1,3}\b"), r"\1 ▢"),
    (re.compile(r"(?<![\w-])[+-]\d{1,2}\b"), "▢"),
    # outcome verbs
    # "broke 50", "beats Rick", "made the cut": hide the verb and its object, keep "with X" / "at Y"
    (re.compile(r"(?i)\b(broke|breaks|beat|beats|won|wins|lost|loses|destroyed|destroys|crushed|crushes|smashed|"
                r"smashes|failed|fails|missed|misses|made|makes)\b(?!\s*\?)(?!\s*(the\s+)?(cut|it)\s*\?)"
                r".*?(?=\s+(?:with|at|in|on|vs\.?|v|@|against|for)\b|\s*[|!?.(]|$)"),
     "…"),
    (re.compile(r"(?i)\b(won|wins|winning|lost|loses|losing|defeat(ed)?|victory|champion(s)?|crowned|eliminated|knocked out|history made|record broken|new record|first ever)\b(?!\s*\?)"),
     "…"),
]
_PUNCT_RUN = re.compile(r"[!?]{2,}")
_SPACES = re.compile(r"\s{2,}")
_DANGLING = re.compile(r"(…\s*){2,}")


def mask_title(title: str) -> str:
    t = title or ""
    for rx, repl in _PATTERNS:
        t = rx.sub(repl, t)
    t = _PUNCT_RUN.sub("!", t)
    t = _DANGLING.sub("… ", t)
    t = _SPACES.sub(" ", t).strip(" -|:")
    return t or "Hidden title"


def needs_mask(title: str) -> bool:
    return mask_title(title) != (title or "").strip(" -|:")
