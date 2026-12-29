# Project-wide universal variables

# Imports
from pathlib import Path

# Paths
## set project root by finding it through this file's own location
ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"