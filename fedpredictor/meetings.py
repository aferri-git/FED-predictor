# All functions related to getting the FED calendar from HTML and transforming it into actionable data

# imports
import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

from fedpredictor.params import CALENDAR_URL, HISTORICAL_URL, PAGES, NOT_DECISIONS, KNOWN_COUNTS, AFTER_DAYS
from fedpredictor.data import label_decision

# Getting pages

# Download and save the HTML page
# Next time reads the copy
def fetch_page(url, cache_dir=PAGES, pause=1.0, refresh=False):
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    page_file = cache_dir / url.rsplit("/", 1)[-1]
    if page_file.exists() and not refresh:
        return page_file.read_text()
    time.sleep(pause)
    response = requests.get(url, headers={"User-Agent": "FED-predictor research project"}, timeout=30)
    response.raise_for_status()
    page_file.write_text(response.text)
    return response.text

# Historical pages (1994–2020)

# a heading such as "April/May 30-1 Meeting - 2013" or "March 2 (unscheduled) Meeting - 2020"
HEADING = re.compile(
    r"^(?P<m1>[A-Z][a-z]+(?:/[A-Z][a-z]+)?)\s+(?P<d1>\d{1,2})"     # first month (or "April/May") and day
    r"(?:-(?:(?P<m2>[A-Z][a-z]+)\s+)?(?P<d2>\d{1,2}))?"             # optional "-16" or "-July 1"
    r"\s*(?:\((?P<note>[^)]*)\))?"                                  # optional "(unscheduled)" etc.
    r"\s*(?P<kind>Meeting|Conference Call)?\s*-\s*(?P<year>\d{4})$")

# Function that reads the HTML text and turns it into a table of meetings
# Finds meeting (h5) headings, reads the headings and turn them into a date kind and scheduled or not flag, one by one
# Cancelled meetings and headings that aren't meetings are skipped
def parse_historical(html):
    rows = []
    for h5 in BeautifulSoup(html, "html.parser").find_all("h5"):
        text = " ".join(h5.get_text(" ").split())
        m = HEADING.match(text)
        if m is None:
            # looks like a meeting (a session word and a year at the end) but isn't read by HEADING: stop
            if re.search(r"Meeting|Conference Call|notation vote", text) and re.search(r"\d{4}$", text):
                raise ValueError(f"unrecognised meeting heading: {text!r}")
            continue # an ordinary heading, not a meeting
        note = (m["note"] or "").lower()
        if "cancel" in note:
            continue
        if "notation" in note:
            kind = "vote"
        elif m["kind"] == "Conference Call":
            kind = "call"
        else:
            kind = "meeting"
        scheduled = kind == "meeting" and "unscheduled" not in note
        month = m["m2"] or m["m1"].split("/")[-1] # "April/May" → "May"; "June 30-July 1" → "July"
        day = m["d2"] or m["d1"]
        fmt = "%d %b %Y" if len(month) == 3 else "%d %B %Y"
        rows.append((pd.to_datetime(f"{day} {month} {m['year']}", format=fmt), kind, scheduled))
    return pd.DataFrame(rows, columns=["date", "kind", "scheduled"])

# validate_decisions
def validate_decisions(decisions, target, known_counts=KNOWN_COUNTS):
    """Stop if the decisions table disagrees with itself or with FRED:
    every past year has 8 scheduled meetings (unless explained in known_counts), and
    every change in the target rate matches exactly one decision that moved the rate."""
    problems = []

    # 1. scheduled meetings per past year
    this_year = pd.Timestamp.today().year
    counts = decisions[decisions.scheduled].groupby(decisions.date.dt.year).size()
    for year, n in counts.items():
        if year < this_year and n != known_counts.get(year, 8):
            problems.append(f"{year}: {n} scheduled meetings")

    # 2. every FRED change matches exactly one decision
    changes = target.diff()
    changes = changes[changes != 0].dropna()
    for day in changes.index:
        near = decisions[(decisions.date <= day) & (decisions.date > day - pd.Timedelta(days=6))
                         & (decisions.label != "hold")]
        if len(near) != 1:
            problems.append(f"FRED change on {day.date()} matches {len(near)} decisions")

    if problems:
        raise ValueError("decisions failed validation:\n" + "\n".join(problems))

# Calendar Pages (1994-2020)

# the days box of a calendar row, such as "28-29", "17-18*" or "22 (notation vote)"
DAYS = re.compile(r"^(?P<d1>\d{1,2})(?:-(?P<d2>\d{1,2}))?\*?\s*(?:\((?P<note>[^)]*)\))?$")

# Function that reads the HTML text of the calendar page and turns it into a table of meetings
# Finds each year's panel, then each meeting row in it (a month box and a days box)
# Turns every row into a date, a kind and a scheduled flag, one by one
# Cancelled meetings and panels that aren't a year of meetings are skipped
def parse_calendar(html):
    rows = []
    for panel in BeautifulSoup(html, "html.parser").select(".panel"):
        heading = panel.select_one(".panel-heading")
        found = re.search(r"(\d{4}) FOMC Meetings", heading.get_text()) if heading else None
        if found is None:
            continue                                        # a panel that isn't a year of meetings
        year = found.group(1)
        for row in panel.select(".fomc-meeting"):
            month_text = row.select_one(".fomc-meeting__month").get_text(strip=True)
            days_text = " ".join(row.select_one(".fomc-meeting__date").get_text(" ").split())
            m = DAYS.match(days_text)
            if m is None:
                if days_text:                               # a meeting row in a format DAYS doesn't read: stop
                    raise ValueError(f"unrecognised calendar row: {month_text!r} {days_text!r}")
                continue                                    # an empty row
            note = (m["note"] or "").lower()
            if "cancel" in note:
                continue
            kind = "vote" if "notation" in note else "meeting"
            scheduled = kind == "meeting" and "unscheduled" not in note
            month = month_text.split("/")[-1]               # "Jan/Feb" → "Feb"
            day = m["d2"] or m["d1"]
            fmt = "%d %b %Y" if len(month) == 3 else "%d %B %Y"
            rows.append((pd.to_datetime(f"{day} {month} {year}", format=fmt), kind, scheduled))
    return pd.DataFrame(rows, columns=["date", "kind", "scheduled"]).sort_values("date", ignore_index=True)
    
# All meetings

# Every FOMC meeting, call and vote from start_year on
# Joins the historical pages (1994–2020) and the calendar page (recent years and future meetings)
# Removes the sessions in NOT_DECISIONS; a date that appears on both kinds of page is kept once
def all_meetings(start_year=1994, end_year=2020, not_decisions=NOT_DECISIONS, refresh_calendar=False):
    historical = [parse_historical(fetch_page(HISTORICAL_URL.format(year=y)))
                  for y in range(start_year, end_year + 1)]
    calendar = parse_calendar(fetch_page(CALENDAR_URL, refresh=refresh_calendar))
    meetings = pd.concat(historical + [calendar], ignore_index=True)
    meetings = meetings[~meetings.date.isin(pd.to_datetime(not_decisions))]
    return (meetings.sort_values(["date", "scheduled"], ascending=[True, False])
                    .drop_duplicates("date")
                    .reset_index(drop=True))
    
# Decisions

# Label each meeting cut / hold / hike from the target rate
# Scheduled meetings are always kept; unscheduled meetings, calls and votes only when the rate changed
# The window after a meeting stops before the next session, so a change is never credited to an earlier session
# Meetings that can't be labelled yet (future, or too recent for the data) are left out
def build_decisions(meetings, target, after_days=AFTER_DAYS):
    meetings = meetings.sort_values("date").reset_index(drop=True)
    next_dates = meetings.date.shift(-1)                      # the date of the following session
    rows = []
    for (date, kind, scheduled), next_date in zip(meetings.itertuples(index=False), next_dates):
        window = after_days
        if pd.notna(next_date):
            window = min(after_days, (next_date - date).days - 1)
        try:
            label, change = label_decision(target, date, after_days=window)
        except ValueError:
            continue
        if scheduled or label != "hold":
            rows.append((date, kind, scheduled, label, change))
    return pd.DataFrame(rows, columns=["date", "kind", "scheduled", "label", "change"])