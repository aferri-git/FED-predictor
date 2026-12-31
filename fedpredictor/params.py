# Project-wide universal variables

# Imports
from pathlib import Path

# Paths
## set project root by finding it through this file's own location
ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"

# Data
TARGET_START = "1994-01-01"
TARGET_FILE = RAW / "target.parquet"
RANGE_START = "2008-12-16"     # first day of the target range (DFEDTARU)
AFTER_DAYS = 5 # days after a meeting to read the new rate (FRED dates changes when they take effect, often the next day)

# FOMC meeting pages
FED = "https://www.federalreserve.gov"
CALENDAR_URL = FED + "/monetarypolicy/fomccalendars.htm"
HISTORICAL_URL = FED + "/monetarypolicy/fomchistorical{year}.htm"
PAGES = RAW / "pages" # cached copies of the pages, downloaded once

# Exceptions
NOT_DECISIONS = ["2003-09-15"] # sessions listed as meetings but with no policy decision; see decision log
KNOWN_COUNTS = {2020: 7} # scheduled meetings per year when not 8; see decision log