# Test functions for data.py

# imports
import os
import pandas as pd
import pytest
from fedpredictor import data
from fedpredictor.data import save_raw, load_raw, label_decision


class FakeFred:
    """Stands in for fredapi.Fred: returns small made-up series instead of calling FRED."""
    def __init__(self, api_key=None):
        pass

    def get_series(self, name, observation_start=None):
        days = pd.date_range("2008-12-12", "2008-12-20")
        if name == "DFEDTAR":       # the old series: 1.00 until it stops on the 15th
            return pd.Series([1.0] * 4 + [None] * 5, index=days)
        if name == "DFEDTARU":      # the new series: starts on the 16th at 0.25
            return pd.Series([None] * 4 + [0.25] * 5, index=days)


# download_target
def test_download_target_joins(monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "fake")
    monkeypatch.setattr(data, "Fred", FakeFred)        # data.py now uses the fake
    target = data.download_target(start="2008-12-12")
    # . always true: one value per day, no gaps, named target
    assert target.index.is_unique and target.notna().all() and target.name == "target"
    # . known answer: 1.00 up to the 15th, 0.25 from the 16th
    assert target["2008-12-15"] == 1.0 and target["2008-12-16"] == 0.25
    # . inputs matter: the old series never appears after the switch date
    assert (target[target.index >= "2008-12-16"] == 0.25).all()


@pytest.mark.skipif("FRED_API_KEY" not in os.environ, reason="needs a FRED key")
def test_download_target_real():
    target = data.download_target()
    assert target.index.min() == pd.Timestamp("1994-01-01")
    assert target.index.is_unique
    assert target.diff()["2008-12-16"] == pytest.approx(-0.75)


# save_raw and load_raw
def test_save_and_load_raw(tmp_path):
    fake = pd.Series([3.0, 3.0, 3.25], index=pd.date_range("1994-02-03", periods=3), name="target")
    path = save_raw(fake, tmp_path / "raw" / "target.parquet")
    # . always true: the missing folder was created and the file exists
    assert path.exists()
    # . known answer: what comes back equals what went in
    pd.testing.assert_series_equal(load_raw(path), fake, check_freq=False)
    # . inputs matter: different data gives a different file content
    save_raw(fake + 1, path)
    assert load_raw(path).iloc[0] == 4.0


# label_decision
def test_label_decision():
    days = pd.date_range("2024-01-01", "2024-06-30")
    fake = pd.Series(2.0, index=days, name="target")
    fake["2024-03-12":] = 2.25      # hike, effective the day after an 11-03 meeting
    fake["2024-05-20":] = 2.00      # cut, effective the same day as a 20-05 meeting
    # . always true: a meeting with nothing changing nearby is a hold of 0
    assert label_decision(fake, "2024-04-15") == ("hold", 0.0)
    # . known answer: the hike (one day of delay) and the cut (no delay)
    assert label_decision(fake, "2024-03-11") == ("hike", 0.25)
    assert label_decision(fake, "2024-05-20") == ("cut", -0.25)
    # . inputs matter: move the cut beyond the window and the 20-05 meeting becomes a hold
    later = fake.copy()
    later["2024-05-20":"2024-05-29"] = 2.25
    assert label_decision(later, "2024-05-20") == ("hold", 0.0)
    # . a meeting too recent for the data is refused
    with pytest.raises(ValueError):
        label_decision(fake, "2024-06-28")