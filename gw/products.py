"""Products in videos: your bag, models you follow, and brands; marks sponsored mentions."""
from __future__ import annotations

import json
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Product, ProductMention, Video
from .people import _norm, _rx

SPONSOR_LINE = re.compile(r"(?i)\b(sponsor(ed)?|#ad\b|paid partnership|use (my )?code|discount code|affiliate|"
                          r"thanks? (to|you to) .{0,40} for (sponsoring|partnering)|partnered with|in partnership)\b")


def seed_products(s: Session, path: Path) -> int:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    n = 0
    for p in data.get("products", []):
        if not s.scalar(select(Product).where(Product.name == p["name"])):
            s.add(Product(name=p["name"], brand=p.get("brand"), category=p.get("category"),
                          aliases=p.get("aliases", []), in_my_bag=p.get("in_my_bag", False),
                          followed=p.get("in_my_bag", False)))
            n += 1
    for b in data.get("brands", []):
        if not s.scalar(select(Product).where(Product.name == b)):
            s.add(Product(name=b, brand=b, category="brand", aliases=[]))
            n += 1
    return n


def mentions_in(text: str, products: list[Product]) -> list[Product]:
    t = _norm(text or "")
    found = [p for p in products if any(_rx(x).search(t) for x in [p.name, *(p.aliases or [])] if x and len(x) >= 3)]
    # a specific model beats its bare brand
    models = {p.brand for p in found if p.category != "brand"}
    return [p for p in found if not (p.category == "brand" and p.name in models)]


def link_products(s: Session) -> int:
    products = list(s.scalars(select(Product)))
    have = {(m.video_id, m.product_id) for m in s.scalars(select(ProductMention))}
    n = 0
    for v in s.scalars(select(Video)):
        sponsored_text = "\n".join(l for l in (v.description or "").splitlines() if SPONSOR_LINE.search(l))
        for src, text in (("title", v.title), ("description", v.description or "")):
            for p in mentions_in(text, products):
                if (v.id, p.id) in have:
                    continue
                sponsored = src == "description" and bool(mentions_in(sponsored_text, [p]))
                s.add(ProductMention(video_id=v.id, product_id=p.id, source=src, sponsored=sponsored))
                have.add((v.id, p.id))
                n += 1
    return n
