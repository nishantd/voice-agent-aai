import pytest

import journal


@pytest.fixture(autouse=True)
def temporary_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "ROOT", tmp_path / "sessions")
