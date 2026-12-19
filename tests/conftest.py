import pytest
from gw import db


@pytest.fixture()
def s(tmp_path):
    db.engine(f"sqlite:///{tmp_path/'t.db'}")
    with db.session() as sess:
        yield sess
