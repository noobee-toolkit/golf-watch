"""Data model. The video is the unit; everything else links to it only when it is known.

Groupings, smallest to largest: multipart (one match over several uploads), storyline
(unofficial: the same players meeting across videos/channels), series (a channel's
recurring format, optionally copied from another), event, universe.
A video is either `part_of` a grouping or only `related_to` it (recaps, podcasts).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, JSON)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Universe(Base):
    __tablename__ = "universe"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)  # each universe can be switched off


class Channel(Base):
    __tablename__ = "channel"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # YouTube channel id (UC...)
    name: Mapped[str] = mapped_column(String(200))
    group: Mapped[str] = mapped_column(String(32), default="creator")  # creator | tour | lessons | gear
    region: Mapped[str | None] = mapped_column(String(8))  # e.g. "UK"
    universe_id: Mapped[int | None] = mapped_column(ForeignKey("universe.id"))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_fetched: Mapped[datetime | None] = mapped_column(DateTime)
    avatar: Mapped[str | None] = mapped_column(String(300))  # channel picture URL (YouTube)
    banner: Mapped[str | None] = mapped_column(String(300))  # channel banner URL, when it has one
    universe: Mapped[Universe | None] = relationship()


class Video(Base):
    __tablename__ = "video"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # YouTube video id
    channel_id: Mapped[str | None] = mapped_column(ForeignKey("channel.id"))
    channel_name: Mapped[str] = mapped_column(String(200), default="")
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    published: Mapped[datetime | None] = mapped_column(DateTime)
    duration_s: Mapped[int | None] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(32), default="other")  # see classify.KINDS
    fmt: Mapped[str | None] = mapped_column(String(64))  # game format (stroke, match, scramble...)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("course.id"))
    is_short: Mapped[bool] = mapped_column(Boolean, default=False)
    views: Mapped[int | None] = mapped_column(Integer)
    tags: Mapped[list | None] = mapped_column(JSON)
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime)
    channel: Mapped[Channel | None] = relationship()
    people: Mapped[list["VideoPerson"]] = relationship(back_populates="video", cascade="all, delete-orphan")


class Person(Base):
    __tablename__ = "person"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    aliases: Mapped[list] = mapped_column(JSON, default=list)  # misspellings, nicknames, transcript spellings
    home_channel_id: Mapped[str | None] = mapped_column(ForeignKey("channel.id"))


class VideoPerson(Base):
    __tablename__ = "video_person"
    __table_args__ = (UniqueConstraint("video_id", "person_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    side: Mapped[str | None] = mapped_column(String(16))  # team label in a match, e.g. "A" / "B"
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    video: Mapped[Video] = relationship(back_populates="people")
    person: Mapped[Person] = relationship()


class Grouping(Base):
    __tablename__ = "grouping"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # multipart | storyline | series | event | universe
    name: Mapped[str] = mapped_column(String(240))
    official: Mapped[bool] = mapped_column(Boolean, default=True)  # storylines are unofficial
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("grouping.id"))
    universe_id: Mapped[int | None] = mapped_column(ForeignKey("universe.id"))
    copied_from_id: Mapped[int | None] = mapped_column(ForeignKey("grouping.id"))  # series lineage (Break 50 copies)
    items: Mapped[list["GroupingVideo"]] = relationship(back_populates="grouping", cascade="all, delete-orphan",
                                                        order_by="GroupingVideo.position")


class GroupingVideo(Base):
    __tablename__ = "grouping_video"
    __table_args__ = (UniqueConstraint("grouping_id", "video_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    grouping_id: Mapped[int] = mapped_column(ForeignKey("grouping.id"))
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    role: Mapped[str] = mapped_column(String(16), default="part_of")  # part_of | related_to
    position: Mapped[int] = mapped_column(Integer, default=0)
    label: Mapped[str | None] = mapped_column(String(80))  # "Holes 1-9", "Round 2", "Finale"
    grouping: Mapped[Grouping] = relationship(back_populates="items")
    video: Mapped[Video] = relationship()


class Result(Base):
    """Outcome of one match/round in a video. Hidden in spoiler-free mode until watched."""
    __tablename__ = "result"
    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    grouping_id: Mapped[int | None] = mapped_column(ForeignKey("grouping.id"))  # result of the whole multipart
    winner_side: Mapped[str | None] = mapped_column(String(16))  # "A", "B", "halved"
    summary: Mapped[str | None] = mapped_column(Text)  # "Finch wins 2&1"
    stakes: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class Course(Base):
    __tablename__ = "course"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    country: Mapped[str | None] = mapped_column(String(64))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)


class Round(Base):
    """A clean on-camera stroke-play round, used for the creator handicap (WHS method)."""
    __tablename__ = "round"
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    video_id: Mapped[str | None] = mapped_column(ForeignKey("video.id"))
    played: Mapped[datetime | None] = mapped_column(DateTime)
    holes: Mapped[int] = mapped_column(Integer, default=18)
    adjusted_gross: Mapped[int] = mapped_column(Integer)
    course_rating: Mapped[float] = mapped_column(Float)
    slope: Mapped[int] = mapped_column(Integer)
    pcc: Mapped[int] = mapped_column(Integer, default=0)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class SponsorSegment(Base):
    __tablename__ = "sponsor_segment"
    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    category: Mapped[str] = mapped_column(String(32))  # sponsor | selfpromo | intro | outro | interaction
    start: Mapped[float] = mapped_column(Float)
    end: Mapped[float] = mapped_column(Float)


class WatchState(Base):
    __tablename__ = "watch_state"
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"), primary_key=True)
    position_s: Mapped[float] = mapped_column(Float, default=0)
    finished: Mapped[bool] = mapped_column(Boolean, default=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False)  # "not interested"
    updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ReviewItem(Base):
    """Anything the extractor or stitcher is unsure of, for you to confirm in the app."""
    __tablename__ = "review_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))  # players | result | grouping | course | format
    video_id: Mapped[str | None] = mapped_column(ForeignKey("video.id"))
    grouping_id: Mapped[int | None] = mapped_column(ForeignKey("grouping.id"))
    proposal: Mapped[dict] = mapped_column(JSON)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | accepted | rejected
    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Setting(Base):
    __tablename__ = "setting"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | bool | int | None] = mapped_column(JSON)


class HoleClip(Base):
    """Where a hole starts in a video (from description chapters, later from on-screen graphics)."""
    __tablename__ = "hole_clip"
    __table_args__ = (UniqueConstraint("video_id", "hole"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("course.id"))
    hole: Mapped[int] = mapped_column(Integer)
    start: Mapped[float] = mapped_column(Float)
    end: Mapped[float | None] = mapped_column(Float)


class Product(Base):
    __tablename__ = "product"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    brand: Mapped[str | None] = mapped_column(String(80))
    category: Mapped[str | None] = mapped_column(String(40))  # driver | irons | wedge | putter | ball | launch monitor | brand ...
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    in_my_bag: Mapped[bool] = mapped_column(Boolean, default=False)
    followed: Mapped[bool] = mapped_column(Boolean, default=False)


class ProductMention(Base):
    __tablename__ = "product_mention"
    __table_args__ = (UniqueConstraint("video_id", "product_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"))
    source: Mapped[str] = mapped_column(String(16), default="description")  # title | description | transcript
    sponsored: Mapped[bool] = mapped_column(Boolean, default=False)
    product: Mapped[Product] = relationship()


class LessonTag(Base):
    """Which swing faults or skills a lesson video covers (shared with Flagline's swing analyser)."""
    __tablename__ = "lesson_tag"
    __table_args__ = (UniqueConstraint("video_id", "tag"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    tag: Mapped[str] = mapped_column(String(40))  # e.g. fault:slice, skill:putting
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class Playlist(Base):
    __tablename__ = "playlist"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16), default="range")  # range | watch-later
    items: Mapped[list["PlaylistItem"]] = relationship(cascade="all, delete-orphan", order_by="PlaylistItem.position")


class PlaylistItem(Base):
    __tablename__ = "playlist_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    playlist_id: Mapped[int] = mapped_column(ForeignKey("playlist.id"))
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    start: Mapped[float | None] = mapped_column(Float)  # a clip: start..end; whole video when empty
    end: Mapped[float | None] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(Text)
    video: Mapped[Video] = relationship()


class OfflineCopy(Base):
    """Personal build only: a downloaded copy for offline viewing and frame stepping (breaks YouTube's terms)."""
    __tablename__ = "offline_copy"
    video_id: Mapped[str] = mapped_column(ForeignKey("video.id"), primary_key=True)
    path: Mapped[str] = mapped_column(Text)
    bytes: Mapped[int | None] = mapped_column(Integer)
    added: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Device(Base):
    """A phone, PC or TV signed in to this Golf Watch. Only a hash of its token is kept."""
    __tablename__ = "device"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120), default="Device")
    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime)


class PairCode(Base):
    """A short code shown on a signed-in device so a new device can join (valid 10 minutes)."""
    __tablename__ = "pair_code"
    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    expires: Mapped[datetime] = mapped_column(DateTime)
