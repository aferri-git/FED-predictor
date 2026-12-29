# Download, store and label the Fed's policy rate

# imports
import os
import pandas as pd
from dotenv import load_dotenv
from fredapi import Fred
from pathlib import Path

from fedpredictor.params import TARGET_START, RANGE_START, TARGET_FILE, AFTER_DAYS


# download_target
# Daily Fed target rate from FRED
# DFEDTAR before RANGE_START, then the upper limit DFEDTARU
def download_target(start=TARGET_START):
    """Daily Fed target rate from FRED: DFEDTAR before RANGE_START, then the upper limit DFEDTARU."""
    load_dotenv()
    fred = Fred(api_key=os.environ["FRED_API_KEY"])
    old = fred.get_series("DFEDTAR", observation_start=start)
    new = fred.get_series("DFEDTARU", observation_start=start)
    target = pd.concat([old[old.index < RANGE_START], new[new.index >= RANGE_START]])
    return target.dropna().rename("target")

# Save data
# Store the target rate as Parquet
# Creates a folder if needed
def save_raw(series, path=TARGET_FILE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True) # data/raw/ may not exist yet
    series.to_frame().to_parquet(path) # Parquet stores tables, so turn the Series into a one-column table
    return path

# Load data
# Read the stored target as a series
def load_raw(path=TARGET_FILE):
    return pd.read_parquet(path)["target"]

# Function to lable the decision
# Label cut/hold/hike at one meeting from the daily target rate
# before: last rate before meeting day
# after: last rate in [meeting day, meeting day + after_days]
def label_decision(target, meeting_date, after_days=AFTER_DAYS):
    meeting = pd.Timestamp(meeting_date)
    window_end = meeting + pd.Timedelta(days=after_days)
    if target.index.max() < window_end:
        raise ValueError(f"no data up to {window_end.date()} yet: the decision of {meeting.date()} can't be labelled")
    before = target[target.index < meeting].iloc[-1]
    after = target[(target.index >= meeting) & (target.index <= window_end)].iloc[-1]
    change = round(after - before, 4)
    if change > 0.01:
        label = "hike"
    elif change < -0.01:
        label = "cut"
    else:
        label = "hold"
    return label, change