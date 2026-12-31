# Test functions for meetings.py

# imports
import pandas as pd
import pytest
from fedpredictor import meetings
from fedpredictor.meetings import (fetch_page, parse_historical, parse_calendar,
                                   build_decisions, validate_decisions)
from fedpredictor.params import CALENDAR_URL, HISTORICAL_URL


# fetch_page
class FakeResponse:
    """Stands in for a requests response."""
    text = "<h5>March 18 Meeting - 2008</h5>"

    def raise_for_status(self):
        pass


def test_fetch_page(tmp_path, monkeypatch):
    calls = []
    class FakeRequests:
        """Stands in for the requests module: records each download instead of making it."""
        @staticmethod
        def get(url, headers=None, timeout=None):
            calls.append(url)
            return FakeResponse()
    monkeypatch.setattr(meetings, "requests", FakeRequests)
    url = "https://example.org/fomchistorical2008.htm"
    first = fetch_page(url, cache_dir=tmp_path, pause=0)
    second = fetch_page(url, cache_dir=tmp_path, pause=0)
    # . always true: the page is saved under its own file name
    assert (tmp_path / "fomchistorical2008.htm").exists()
    # . known answer: both calls return the page text
    assert first == second == FakeResponse.text
    # . inputs matter: the second call reads the copy; refresh=True downloads again
    assert len(calls) == 1
    fetch_page(url, cache_dir=tmp_path, pause=0, refresh=True)
    assert len(calls) == 2


# parse_historical
def test_parse_historical():
    html = """
    <h5>February 3-4 Meeting - 1994</h5>
    <h5>April 18 Conference Call - 1994</h5>
    <h5>June 30-July 1 Meeting - 1994</h5>
    <h5>Jan/Feb 31-1 Meeting - 1994</h5>
    <h5>April/May 30-1 Meeting - 1994</h5>
    <h5>March 2 (unscheduled) Meeting - 1994</h5>
    <h5>March 17-18 (cancelled) Meeting - 1994</h5>
    <h5>March 19 (notation vote) - 1994</h5>
    <h5>Minutes of the Federal Open Market Committee</h5>
    """
    table = parse_historical(html)
    # . always true: one row per meeting heading; cancelled meetings and other headings are dropped
    assert len(table) == 7
    assert set(table.columns) == {"date", "kind", "scheduled"}
    # . known answer: dated on the last day, across months in both written forms
    assert pd.Timestamp("1994-02-04") in set(table.date)       # "February 3-4"
    assert pd.Timestamp("1994-07-01") in set(table.date)       # "June 30-July 1"
    assert pd.Timestamp("1994-02-01") in set(table.date)       # "Jan/Feb 31-1", short month names
    assert pd.Timestamp("1994-05-01") in set(table.date)       # "April/May 30-1", full month names
    # . inputs matter: the kind decides scheduled or not
    by_date = table.set_index("date")
    assert by_date.loc["1994-02-04", "scheduled"]                      # regular meeting
    assert not by_date.loc["1994-04-18", "scheduled"]                  # conference call
    assert not by_date.loc["1994-03-02", "scheduled"]                  # unscheduled meeting
    assert by_date.loc["1994-03-19", "kind"] == "vote"                 # notation vote
    # . a heading that looks like a meeting but isn't readable stops the parser
    with pytest.raises(ValueError):
        parse_historical("<h5>Mar/Apr 31st-1st Meeting - 1994</h5>")

# parse_calendar
CALENDAR_HTML = """
<div class="panel"><div class="panel-heading"><h4>2023 FOMC Meetings</h4></div>
  <div class="fomc-meeting"><div class="fomc-meeting__month">Jan/Feb</div><div class="fomc-meeting__date">31-1</div></div>
  <div class="fomc-meeting"><div class="fomc-meeting__month">March</div><div class="fomc-meeting__date">21-22*</div></div>
  <div class="fomc-meeting"><div class="fomc-meeting__month">August</div><div class="fomc-meeting__date">22 (notation vote)</div></div>
  <div class="fomc-meeting"><div class="fomc-meeting__month">October</div><div class="fomc-meeting__date">3-4 (cancelled)</div></div>
</div>
<div class="panel"><div class="panel-heading"><h4>About the FOMC</h4></div>
  <div class="fomc-meeting"><div class="fomc-meeting__month">May</div><div class="fomc-meeting__date">2-3</div></div>
</div>
"""

def test_parse_calendar():
    table = parse_calendar(CALENDAR_HTML)
    # . always true: only panels that are a year of meetings count, and cancelled meetings are dropped
    assert len(table) == 3
    assert table.date.is_monotonic_increasing
    # . known answer: last day of the meeting, across months, with or without the star
    assert list(table.date) == list(pd.to_datetime(["2023-02-01", "2023-03-22", "2023-08-22"]))
    # . inputs matter: a note changes the kind and the scheduled flag
    by_date = table.set_index("date")
    assert by_date.loc["2023-03-22", "scheduled"]
    assert by_date.loc["2023-08-22", "kind"] == "vote" and not by_date.loc["2023-08-22", "scheduled"]
    # . a meeting row in an unknown format stops the parser
    bad = """<div class="panel"><div class="panel-heading"><h4>2023 FOMC Meetings</h4></div>
      <div class="fomc-meeting"><div class="fomc-meeting__month">May</div><div class="fomc-meeting__date">2 to 3</div></div></div>"""
    with pytest.raises(ValueError):
        parse_calendar(bad)

# all_meetings
def test_all_meetings(monkeypatch):
    pages = {
        HISTORICAL_URL.format(year=2019): """
            <h5>December 10-11 Meeting - 2019</h5>
            <h5>September 15 Meeting - 2019</h5>
            <h5>September 17-18 Meeting - 2019</h5>""",
        HISTORICAL_URL.format(year=2020): """
            <h5>March 15 (unscheduled) Meeting - 2020</h5>
            <h5>December 15-16 Meeting - 2020</h5>""",
        CALENDAR_URL: """
            <div class="panel"><div class="panel-heading"><h4>2020 FOMC Meetings</h4></div>
              <div class="fomc-meeting"><div class="fomc-meeting__month">December</div><div class="fomc-meeting__date">15-16*</div></div>
            </div>
            <div class="panel"><div class="panel-heading"><h4>2021 FOMC Meetings</h4></div>
              <div class="fomc-meeting"><div class="fomc-meeting__month">January</div><div class="fomc-meeting__date">26-27</div></div>
            </div>""",
    }
    monkeypatch.setattr(meetings, "fetch_page", lambda url, refresh=False: pages[url])   # no downloads
    table = meetings.all_meetings(start_year=2019, end_year=2020, not_decisions=["2019-09-15"])
    # . always true: sorted by date, each date once
    assert table.date.is_monotonic_increasing and table.date.is_unique
    # . known answer: both kinds of page joined, the excluded session gone, the shared date kept once
    assert list(table.date) == list(pd.to_datetime(
        ["2019-09-18", "2019-12-11", "2020-03-15", "2020-12-16", "2021-01-27"]))
    # . inputs matter: without the exclusion, 15-09-2019 comes back
    assert pd.Timestamp("2019-09-15") in set(meetings.all_meetings(2019, 2020, not_decisions=[]).date)

# build_decisions
def test_build_decisions():
    days = pd.date_range("2020-01-01", "2020-06-30")
    target = pd.Series(1.75, index=days, name="target")
    target["2020-03-04":] = 1.25                                   # emergency cut after the 03-03 meeting
    table = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-29", "2020-02-20", "2020-03-03", "2020-04-29", "2020-07-29"]),
        "kind": ["meeting", "call", "meeting", "meeting", "meeting"],
        "scheduled": [True, False, False, True, True]})
    decisions = build_decisions(table, target)
    # . always true: one row per kept decision, with a label and a change
    assert list(decisions.columns) == ["date", "kind", "scheduled", "label", "change"]
    assert decisions.date.is_unique
    # . known answer: scheduled holds kept, the quiet call dropped, the unscheduled cut kept, the future meeting left out
    assert list(decisions.date) == list(pd.to_datetime(["2020-01-29", "2020-03-03", "2020-04-29"]))
    assert list(decisions.label) == ["hold", "cut", "hold"]
    # . inputs matter: the same call is kept once the rate changes after it
    moved = target.copy()
    moved["2020-02-21":"2020-03-03"] = 1.50
    assert pd.Timestamp("2020-02-20") in set(build_decisions(table, moved).date)

def test_build_decisions_next_session():
    days = pd.date_range("2001-09-01", "2001-09-30")
    target = pd.Series(3.5, index=days, name="target")
    target["2001-09-17":] = 3.0                                    # cut decided on the 17th
    table = pd.DataFrame({"date": pd.to_datetime(["2001-09-13", "2001-09-17"]),
                          "kind": ["call", "call"], "scheduled": [False, False]})
    decisions = build_decisions(table, target)
    # . known answer: only the 17th is a decision; the 13th sees no change before the next session
    assert list(decisions.date) == [pd.Timestamp("2001-09-17")]
    assert decisions.label.iloc[0] == "cut"

# validate_decisions
def test_validate_decisions():
    days = pd.date_range("2023-01-01", "2023-12-31")
    target = pd.Series(2.0, index=days, name="target")
    target["2023-03-16":] = 2.25                                   # one hike, after a 15-03 meeting
    dates = pd.to_datetime(["2023-01-31", "2023-03-15", "2023-05-03", "2023-06-14",
                            "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13"])
    good = pd.DataFrame({"date": dates, "kind": "meeting", "scheduled": True,
                         "label": ["hold", "hike"] + ["hold"] * 6, "change": [0, 0.25] + [0] * 6})
    # . always true: a consistent table passes
    validate_decisions(good, target, known_counts={})
    # . known answer: a missing meeting is caught by the count and by FRED
    with pytest.raises(ValueError, match="7 scheduled meetings"):
        validate_decisions(good.drop(index=1), target, known_counts={})
    with pytest.raises(ValueError, match="matches 0 decisions"):
        validate_decisions(good.drop(index=1), target, known_counts={})
    # . inputs matter: the same 7 is accepted once explained in known_counts
    no_hike = target.copy()
    no_hike[:] = 2.0
    validate_decisions(good.drop(index=1), no_hike, known_counts={2023: 7})