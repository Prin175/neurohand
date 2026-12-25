"""Real EEG from a public research dataset: BCI Competition IV, dataset 2b.

Nine people imagined squeezing their left or right hand while EEG was recorded
at C3, Cz and C4 (250 Hz), the same three places NeuroHand uses. Each person
has five sessions recorded on different days:

    B0nT.mat  sessions 1-3  ("training" days)
    B0nE.mat  sessions 4-5  ("evaluation" days)

Every trial starts with a fixation cross; the left/right cue appears 3 s
into the trial and the person imagines the movement until about 7.5 s.
NeuroHand uses one hand at a time: that hand's imagery against the quiet
part before the cue (see hand_epochs).

Reference: Leeb R, Brunner C, Mueller-Putz G, Schloegl A, Pfurtscheller G.
BCI Competition 2008 - Graz data set B. Graz University of Technology.
Data from the BNCI Horizon 2020 database (http://bnci-horizon-2020.eu/database/data-sets).
"""
import os
import sys
import urllib.request

import numpy as np

URL = "http://bnci-horizon-2020.eu/database/data-sets/004-2014/B%02d%s.mat"
FS = 250
CHANNELS = ["C3", "Cz", "C4"]
CUE_S = 3.0          # the cue appears 3 s into each trial
TRIAL_S = 8.0        # seconds kept per trial (fixation + cue + imagery)
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DIR = os.path.join(HERE, "data", "public")


def _download(subject, part, folder):
    path = os.path.join(folder, "B%02d%s.mat" % (subject, part))
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    os.makedirs(folder, exist_ok=True)
    url = URL % (subject, part)
    print("Downloading %s (about 20-40 MB, only the first time)..." % url)
    tmp = path + ".part"
    try:
        urllib.request.urlretrieve(url, tmp)
    except Exception as e:  # network blocked, site down, etc.
        if os.path.exists(tmp):
            os.remove(tmp)
        sys.exit("Could not download %s (%s).\n"
                 "Download it in a browser and put it in %s, then run again." % (url, e, folder))
    os.replace(tmp, path)
    return path


def _runs(mat):
    """The list of recording runs inside one .mat file."""
    data = mat["data"]
    if isinstance(data, np.ndarray):
        return list(data.ravel())
    return [data]


def _field(run, name):
    return getattr(run, name) if hasattr(run, name) else run[name]


def _fill_nans(x):
    """Replace missing samples (NaN) with straight lines between good ones."""
    for c in range(x.shape[0]):
        bad = np.isnan(x[c])
        if bad.any():
            good = np.flatnonzero(~bad)
            x[c, bad] = np.interp(np.flatnonzero(bad), good, x[c, good]) if good.size else 0.0
    return x


def load_subject(subject=1, folder=DEFAULT_DIR, download=True):
    """Load one person's trials.

    Returns a dict with:
        fs, channels
        trials: list of arrays shaped (3, 8 s * 250 Hz), whole trials from the fixation cross
        labels: 0 = left hand, 1 = right hand
        day:    "T" (sessions 1-3) or "E" (sessions 4-5)
    Trials marked as containing artifacts by the dataset authors are left out.
    """
    from scipy.io import loadmat

    if not 1 <= subject <= 9:
        sys.exit("The dataset has subjects 1 to 9.")
    n = int(TRIAL_S * FS)
    trials, labels, day = [], [], []
    for part in ("T", "E"):
        path = os.path.join(folder, "B%02d%s.mat" % (subject, part))
        if download:
            path = _download(subject, part, folder)
        elif not os.path.exists(path):
            continue
        mat = loadmat(path, struct_as_record=False, squeeze_me=True)
        for run in _runs(mat):
            X = np.asarray(_field(run, "X"), dtype=float)
            onsets = np.atleast_1d(np.asarray(_field(run, "trial"), dtype=int))
            y = np.atleast_1d(np.asarray(_field(run, "y"), dtype=int))
            if X.ndim != 2 or onsets.size == 0 or y.size != onsets.size:
                continue                       # runs without trials (e.g. eye-movement recordings)
            fs = int(np.asarray(_field(run, "fs")).item())
            if fs != FS:
                sys.exit("Unexpected sampling rate %d Hz in %s" % (fs, path))
            try:
                art = np.atleast_1d(np.asarray(_field(run, "artifacts"), dtype=int))
            except (AttributeError, KeyError, ValueError):
                art = np.zeros_like(y)
            if art.size != y.size:
                art = np.zeros_like(y)
            eeg = X[:, :3].T                   # columns 1-3 are C3, Cz, C4 (4-6 are eye channels)
            for start, lab, bad in zip(onsets - 1, y, art):   # MATLAB indices start at 1
                if bad or lab not in (1, 2) or start < 0 or start + n > eeg.shape[1]:
                    continue
                seg = _fill_nans(eeg[:, start:start + n].copy())
                trials.append(seg - seg.mean(axis=1, keepdims=True))
                labels.append(int(lab) - 1)
                day.append(part)
    if not trials:
        sys.exit("No usable trials found for subject %d in %s" % (subject, folder))
    return {"fs": FS, "channels": list(CHANNELS), "trials": trials,
            "labels": np.array(labels), "day": np.array(day)}


def imagery_epochs(data, which, start_s=0.5, length_s=3.0):
    """Cut the imagery part of each trial the same way the bridge does for calibration:
    from `start_s` after the cue, `length_s` long. `which` is "T", "E" or "all"."""
    a = int((CUE_S + start_s) * FS)
    b = a + int(length_s * FS)
    keep = np.ones(len(data["trials"]), bool) if which == "all" else data["day"] == which
    X = np.array([t[:, a:b] for t, k in zip(data["trials"], keep) if k])
    return X, data["labels"][keep]


def hand_epochs(data, which, hand, start_s=0.5, length_s=3.0):
    """One hand against rest, as NeuroHand trains it.

    For every trial of `hand` ("left" or "right"): the imagery part is a "move"
    example (label 1) and the quiet fixation-cross part before the cue
    (0-3 s, before anything appears) is a "rest" example (label 0).
    `which` is "T", "E" or "all".
    """
    k = 0 if hand == "left" else 1
    a = int((CUE_S + start_s) * FS)
    b = a + int(length_s * FS)
    r = int(length_s * FS)
    keep = (data["labels"] == k) & (np.ones(len(data["trials"]), bool) if which == "all" else data["day"] == which)
    X, y = [], []
    for t, use in zip(data["trials"], keep):
        if use:
            X.append(t[:, a:b]); y.append(1)
            X.append(t[:, :r]); y.append(0)
    return np.array(X), np.array(y)


def test_accuracy(model, X, y):
    """Accuracy on whole trials the model has never seen (window outputs averaged per trial)."""
    from bci_core import crop_windows
    correct = 0
    for ep, lab in zip(X, y):
        windows, _ = crop_windows(ep[np.newaxis], model.fs)
        p_move = np.mean([model.predict_proba(w)["move"] for w in windows])
        correct += int((p_move >= 0.5) == bool(lab))
    return correct / max(1, len(y))
