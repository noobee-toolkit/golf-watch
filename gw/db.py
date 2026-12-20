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
        _add_missing_columns(_engine)
    return _engine


def _add_missing_columns(eng) -> None:
    """New columns on old databases (create_all only makes new tables)."""
    from sqlalchemy import inspect, text
    insp = inspect(eng)
    with eng.begin() as c:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {col["name"] for col in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    c.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col.type.compile(eng.dialect)}'))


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
