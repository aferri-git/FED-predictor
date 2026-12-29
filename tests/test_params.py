# Test the project paths in params.py

# imports
import importlib
from fedpredictor import params


def test_paths():
    # . always true: the root holds the package, and the data folder sits inside the root
    assert (params.ROOT / "fedpredictor").is_dir()
    assert params.DATA.parent == params.ROOT
    # . known answer: raw and processed are data/raw and data/processed under the root
    assert params.RAW == params.ROOT / "data" / "raw"
    assert params.PROCESSED == params.ROOT / "data" / "processed"


def test_paths_ignore_working_folder(tmp_path, monkeypatch):
    # . inputs matter: running from another folder must not change the paths
    root_before = params.ROOT
    monkeypatch.chdir(tmp_path)       # move pytest's working folder somewhere unrelated
    importlib.reload(params)          # re-run params.py from there
    assert params.ROOT == root_before