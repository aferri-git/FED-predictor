# Decision log

## 29-12-2026
- Rebuild the project from scratch instead of fixing the bootcamp version
    x always predicting "hold" scores 65.3% on the 72 decisions (2015–2023), and "same as last decision" scores 63.4%
    x the TF-IDF baseline (65%) only matched always-"hold", and the BiLSTM (58% cross-validated) was below it
    x up and down were swapped at prediction time (alphabetical label order vs the hard-coded class names)
    x the API fed the model a different input from training (one embedding padded with zeros vs statement + minutes)
    x random splits and shuffled folds leaked future meetings into training
- Same repo, old code kept at the tag bootcamp-v1
    x the history stays honest and the before and after can be compared
- Scope: FOMC statements and minutes, from 1994
    x about 250 meetings instead of 72
    x speeches may come later as a pre-registered extension
- New layout copied from vportfolio: package fedpredictor, Makefile, tests, CI