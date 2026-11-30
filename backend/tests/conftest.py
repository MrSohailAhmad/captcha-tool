import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Each test gets its own SQLite file and a fresh settings object."""
    from app import config, stats

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    config.get_settings.cache_clear()
    stats.init_db()
    yield
    config.get_settings.cache_clear()
