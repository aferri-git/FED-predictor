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