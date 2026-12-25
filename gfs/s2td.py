"""Moving lorries in one Sentinel-2 picture: the method of Fisser and others 2022.

Ported from https://github.com/hfisser/S2TD (MIT, Copyright (c) 2021 Henrik Fisser; licence text in
THIRD_PARTY.md). The feature stack, thresholds and object rules are theirs, unchanged in effect.
The trained forest is downloaded from their repository at a fixed commit and checked against a hash.
"""
import hashlib
import io
import os
import pickle
import urllib.request
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.tree._tree import Tree

COMMIT = "0e2a35ac9721a85bcaa378e8eb2f56a1a5aabe10"
MODEL_URL = f"https://raw.githubusercontent.com/hfisser/S2TD/{COMMIT}/src/S2TD/detect_trucks/rf_model.pickle"
MODEL_SHA256 = "0262aa1c4ed5c054643d6516317d89c31be3c48a8d8c7967682d44402b9b7412"
# Classes of the forest, as the values of the prediction picture.
BLUE, GREEN, RED = 2, 3, 4


class _State:
    def __init__(self, *args):
        pass

    def __setstate__(self, state):
        self.state = state


class _Unpickler(pickle.Unpickler):
    """Loads numbers only: every scikit-learn class becomes a bag of its saved fields."""

    def find_class(self, module, name):
        if module.startswith("numpy") or (module, name) == ("copyreg", "_reconstructor"):
            return super().find_class(module, name)
        if module.startswith("sklearn"):
            return type(name, (_State,), {})
        raise pickle.UnpicklingError(f"refused {module}.{name}")


def _rebuild(saved):
    """A current scikit-learn tree from the arrays saved by version 0.23."""
    old = saved["nodes"]
    tree = Tree(7, np.array([4], dtype=np.intp), 1)
    template = Tree(7, np.array([4], dtype=np.intp), 1).__getstate__()["nodes"].dtype
    nodes = np.zeros(len(old), dtype=template)
    for name in old.dtype.names:
        nodes[name] = old[name]
    # scikit-learn 1.4 and later expects class shares in the leaves, not sample counts.
    values = saved["values"] / saved["values"].sum(axis=2, keepdims=True)
    tree.__setstate__({"max_depth": saved["max_depth"], "node_count": saved["node_count"],
                       "nodes": nodes, "values": np.ascontiguousarray(values)})
    return tree


@lru_cache(maxsize=1)
def forest():
    path = Path(os.environ.get("GFS_CACHE", Path.home() / ".cache" / "gfs")) / "rf_model.pickle"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, part)
        part.replace(path)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MODEL_SHA256:
        raise ValueError(f"{path} is not the published model; delete it and run again")
    model = _Unpickler(io.BytesIO(raw)).load()
    return [_rebuild(e.state["tree_"].state) for e in model.state["estimators_"]]


def features(red, green, blue, nir, road):
    """The seven features of the paper; reflectance 0-1, NaN outside `road` and under cloud."""
    bands = np.stack([red, green, blue, nir]).astype(np.float16)
    bands[:, ~road] = np.nan
    bands[bands == 0] = np.nan
    stack = np.full((7, *road.shape), np.nan, dtype=np.float16)
    visible = bands[:3]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN pixels outside the road
        stack[0] = np.nanvar(visible, axis=0, dtype=np.float16, ddof=-1)
    stack[1] = (visible[0] - visible[2]) / (visible[0] + visible[2])
    stack[2] = (visible[1] - visible[2]) / (visible[1] + visible[2])
    for i in range(4):
        stack[3 + i] = bands[i] - np.nanmean(bands[i])  # in float16, as the authors compute it
    stack[:, np.isnan(stack[3])] = np.nan
    return stack


def probabilities(stack, trees):
    """Class probabilities per pixel, shape (4, rows, cols), zero where there is nothing to judge."""
    # float16 as published: it rounds 600 of 800 trees to exactly 0.75, the blue threshold.
    out = np.zeros((4, *stack.shape[1:]), dtype=np.float16)
    ok = np.isfinite(stack).all(axis=0)
    if ok.any():
        x = np.ascontiguousarray(stack[:, ok].T, dtype=np.float32)
        total = np.zeros((len(x), 4))
        for tree in trees:
            total += tree.predict(x).reshape(len(x), 4)
        out[:, ok] = (total / len(trees)).T
    return out


def classify(probs):
    """The class of each pixel. Also zeroes weak blue scores in `probs` itself: as published, the
    object rules that follow judge boxes with those zeros."""
    probs[1][probs[1] < 0.75] = 0
    out = np.argmax(probs, axis=0) + 1
    out[probs.max(axis=0) == 0] = 0
    return out.astype(np.int8)


def _around(arr, y, x, size):
    low = size // 2
    up = size - low
    return arr[..., max(y - low, 0):max(y + up, 0), max(x - low, 0):max(x + up, 0)]


def _cluster(arr, probs, point, new_value, current_value, seen, values, skipped_one):
    """Walk from a blue pixel to green and then red neighbours, marking them `new_value`."""
    if not seen:
        seen.append(point)
        values.append(current_value)
    arr_modified = arr.copy()
    arr_modified[point[0], point[1]] = 0
    window = _around(arr_modified.copy(), point[0], point[1], 3)
    if window.shape[0] > 1 and window.shape[1] > 1 and window[1, 1] == BLUE:
        window[window == RED] = 1  # no reds right next to a blue
    window_probs = _around(probs, point[0], point[1], 3)
    offset_y, offset_x = window.shape[0] // 2, window.shape[1] // 2
    go_next = current_value + 1 in window or current_value == BLUE
    target = current_value + 1 if go_next else current_value
    if not (window == target).any():
        target = current_value
    match = window == target
    ys, xs = np.where(match)
    if len(ys) > 1:  # the most probable of several
        candidates = window_probs[target - 1] * match
        ys, xs = np.where(candidates == candidates.max())
    ymin, xmin = max(point[0] - offset_y, 0), max(point[1] - offset_x, 0)
    for y_local, x_local in zip(ys, xs):
        y, x = ymin + y_local, xmin + x_local
        if [y, x] in seen:
            continue
        try:
            current_value = arr[y, x]
        except IndexError:
            continue
        if RED in values and current_value <= GREEN:  # red already seen: no way back
            continue
        arr_modified[y, x] = new_value
        seen.append([y, x])
        values.append(current_value)
        n_blue, n_green, n_red = (values.count(v) for v in (BLUE, GREEN, RED))
        if n_red > n_blue and n_red > n_green:
            break  # many reds at the edge of an object
        arr_modified, seen, values, skipped_one = _cluster(
            arr_modified, probs, [y, x], new_value, current_value, seen, values, skipped_one)
    arr_modified[point[0], point[1]] = new_value
    return arr_modified, seen, values, skipped_one


def find_objects(prediction, probs):
    """Boxes (ymin, xmin, ymax, xmax) holding a blue, green and red part: one moving vehicle each."""
    left = prediction.copy()
    left[left == 1] = 0
    found = []
    for y_blue, x_blue in zip(*np.where(left == BLUE)):
        y_blue, x_blue = int(y_blue), int(x_blue)
        if left[y_blue, x_blue] == 0:
            continue
        sub = _around(left, y_blue, x_blue, 9).copy()
        if not all(v in sub for v in (BLUE, GREEN, RED)):
            continue
        near = _around(left, y_blue, x_blue, 3).copy()
        half_y = y_blue if sub.shape[0] < 9 else sub.shape[0] // 2
        half_x = x_blue if sub.shape[1] < 9 else sub.shape[1] // 2
        if half_y >= sub.shape[0] or half_x >= sub.shape[1]:
            half_y, half_x = 4, 4
        new = 100
        cluster = _cluster(sub, _around(probs, y_blue, x_blue, 9), [half_y, half_x], new,
                           sub[half_y, half_x], [], [], False)[0]
        if np.count_nonzero(cluster == new) < 3:
            continue
        ys, xs = np.where(near == BLUE)
        for y, x in zip(ys + half_y - 1, xs + half_x - 1):
            y, x = max(y, 0), max(x, 0)
            if y < cluster.shape[0] and x < cluster.shape[1]:
                cluster[y, x] = new
        cy, cx = np.where(cluster == new)
        cy = cy + max(y_blue - half_y, 0)
        cx = cx + max(x_blue - half_x, 0)
        ymin, xmin, ymax, xmax = cy.min(), cx.min(), cy.max() + 1, cx.max() + 1
        box = left[ymin:ymax, xmin:xmax].copy()
        if not all((box == v).any() for v in (BLUE, GREEN, RED)):
            continue
        h, w = box.shape
        if h > 5 or w > 5 or (h <= 2 and w <= 2):
            continue
        box_probs = probs[1:, ymin:ymax, xmin:xmax]
        best = np.mean([np.max(box_probs[v - 2] * (box == v)) for v in (BLUE, GREEN, RED)])
        if best + box_probs.max(axis=0).mean() <= 1.2:
            continue
        left[ymin:ymax, xmin:xmax] = 0
        for yb, xb in zip(*np.where(box == BLUE)):  # indices inside the box, as published
            patch = left[max(yb - 1, 0):yb + 2, max(xb - 1, 0):xb + 2]
            patch[patch == BLUE] = 0
        found.append((int(ymin), int(xmin), int(ymax), int(xmax)))
    return found
