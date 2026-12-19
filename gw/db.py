from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from . import config
from .models import Base, Setting

_engine = None
_Session = None


def engine(url: str | None = None):
    global _engine, _Session
    if _engine is None or url:
        url = url or config.DATABASE_URL
        if url.startswith("sqlite:///"):
            Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(url, future=True)
        _Session = sessionmaker(_engine, expire_on_commit=False)
        Base.metadata.create_all(_engine)
    return _engine


@contextmanager
def session() -> Session:
    engine()
    s = _Session()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


DEFAULT_SETTINGS = {
    "spoiler_free": True,          # on by default
    "skip_categories": ["sponsor", "selfpromo", "interaction"],
    "just_golf_categories": ["sponsor", "selfpromo", "interaction", "intro", "outro"],
    "hide_shorts": True,
}


def get_setting(s: Session, key: str):
    row = s.get(Setting, key)
    return row.value if row else DEFAULT_SETTINGS.get(key)


def set_setting(s: Session, key: str, value) -> None:
    row = s.get(Setting, key)
    if row:
        row.value = value
    else:
        s.add(Setting(key=key, value=value))
