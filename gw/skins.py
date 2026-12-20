"""One shell, many skins: the colour and texture of a screen come from what it's about.

A skin is {ac, hi, rgb, s1, s2, tex}: accent, light accent, accent as "r,g,b", two stripe colours and a texture name.
Yellow is reserved for hidden spoilers, so no skin uses it.
"""
from __future__ import annotations

import hashlib


def _rgb(h: str) -> str:
    h = h.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def skin(ac: str, hi: str, s1: str, s2: str, tex: str = "mow") -> dict:
    return {"ac": ac, "hi": hi, "rgb": _rgb(ac), "s1": s1, "s2": s2, "tex": tex}


BRAND = skin("#C6F36B", "#E2FFA8", "#1F4D35", "#24573C")

# A creator keeps one colour everywhere. Known players are fixed; anyone else gets one from the palette by name.
PALETTE = [
    ("#FF7B7B", "#FFB3B3", "#4A2224", "#55282A"),  # coral
    ("#7FD1B9", "#B8EEDD", "#1E5048", "#235A51"),  # teal
    ("#9DB7F5", "#CCDAFB", "#1E3E5A", "#234766"),  # blue
    ("#F4A261", "#F9CDA6", "#5A3A1E", "#644224"),  # orange
    ("#F2A7D8", "#F9D2EB", "#3A2240", "#44284A"),  # pink
    ("#C9B8FF", "#E3DAFF", "#2E2650", "#352C5C"),  # lavender
    ("#8FE0A8", "#C3F0D0", "#1D4A30", "#225638"),  # mint
    ("#FFB38A", "#FFD6BF", "#55301E", "#603624"),  # peach
]
PEOPLE = {
    "Peter Finch": 0, "Rick Shiels": 1, "Grant Horvat": 2, "Ryan Ruffels": 2, "Luke Kwon": 2, "Brad Dalke": 2,
    "Micah Morris": 2, "Sean Walsh": 3, "Ron Chopper": 4, "George Bryan": 5, "Wesley Bryan": 5,
    "Bryson DeChambeau": 6, "Sergio Garcia": 7,
}


def person(name: str) -> dict:
    i = PEOPLE.get(name)
    if i is None:
        i = int(hashlib.md5(name.encode()).hexdigest(), 16) % len(PALETTE)
    return skin(*PALETTE[i])


def initials(name: str) -> str:
    parts = [p for p in name.replace("&", " ").split() if p[0].isalnum()]
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) > 1 else name[:3].upper()


UNIVERSES = {
    "YGT": skin("#E8D3A0", "#F5E9C9", "#1A2340", "#1F2A4C", "pin"),
    "Internet Invitational": skin("#F4A261", "#F9CDA6", "#3A2414", "#442A18", "pin"),
    "Bob Does Sports": skin("#F4A261", "#F9CDA6", "#5A3A1E", "#644224", "pin"),
}
UNIVERSE_DEFAULT = skin("#E8D3A0", "#F5E9C9", "#1A2340", "#1F2A4C", "pin")


def universe(name: str) -> dict:
    for k, v in UNIVERSES.items():
        if k.lower() in (name or "").lower():
            return v
    return UNIVERSE_DEFAULT


FORMAT = skin("#B59CFF", "#D6C8FF", "#30264A", "#382D55", "num")
STAKES = skin("#FFB38A", "#FFD6BF", "#4A2A1E", "#553024", "mow")
SERIES = skin("#7FD1B9", "#B8EEDD", "#1E5048", "#235A51", "mow")
COURSES = {
    "links": skin("#8CCFE0", "#C4EAF3", "#3B3A24", "#45432A", "links"),
    "parkland": skin("#FF9EC7", "#FFCDE2", "#1D4A2A", "#225631", "park"),
    "desert": skin("#F4C07A", "#F9DDB4", "#4A3524", "#553D2A", "mow"),
    "short": skin("#8FE0A8", "#C3F0D0", "#1D4A30", "#225638", "mow"),
}
KINDS = {
    "tour": skin("#9DB7F5", "#CCDAFB", "#1A2A44", "#1F3150"),
    "lesson": skin("#8FE0A8", "#C3F0D0", "#1D3A2C", "#224233"),
    "gear": skin("#C9B8FF", "#E3DAFF", "#2A2440", "#302A4A"),
    "podcast": skin("#F2A7D8", "#F9D2EB", "#3A2240", "#44284A"),
    "course_vlog": COURSES["parkland"],
}


def for_video(channel_name: str, kind: str, people_names: list[str], home_people: dict[str, str]) -> dict:
    """A video wears its channel's skin: the channel owner's colour, else the first player in it, else its kind."""
    owner = home_people.get(channel_name)
    if owner:
        return person(owner)
    if kind in KINDS:
        return KINDS[kind]
    if people_names:
        return person(people_names[0])
    return person(channel_name)
