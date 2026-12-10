"""NeuroHand EEG headband: 3D-printable parts, made from code so the sizes are easy to change.

    python headband.py            # makes all STL files in ./stl
    python headband.py --size L   # only one size

Design
------
A curved band goes over the top of the head from ear to ear, along the line the
10-20 system calls the central line: T7 - C3 - Cz - C4 - T8. Measured along the
scalp from the left ear (tragus) to the right ear:

    C3 = 30 %,  Cz = 50 %,  C4 = 70 %

so one band puts all three NeuroHand electrodes in the right place. Each
electrode sits in a holder that twist-locks into a slot in the band; the slot
lets it slide about +-4 % to fine-tune the position. A chin strap through the
slots at both ends holds the band down so the electrodes touch the scalp.

Coordinates: millimetres, X = left/right (+ is right), Y = front/back (+ is the
face), Z = up. The head is modelled as an ellipse in the ear-to-ear plane.

Needs numpy, scipy and scikit-image (marching cubes turns the shapes into
triangles).
"""
import argparse
import os
import struct

import numpy as np
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

# Head sizes: half-width at ear level (a) and ear-to-top height (b).
# Ear-to-ear distance over the top of the head is printed for each.
SIZES = {"S": (72.0, 134.0), "M": (76.0, 142.0), "L": (80.0, 150.0)}

T = 4.0          # band thickness (radial)
W = 22.0         # band width (front to back)
HH = 12.0        # electrode holder height: scalp to the inside of the band
F_START, F_END = 0.12, 0.88          # how far the band reaches toward each ear
ELECTRODES = {"C3": 0.30, "Cz": 0.50, "C4": 0.70}
CLAMP = 3.0      # the band is this much narrower each side than the head, so it springs
                 # inward like headphones and presses C3 and C4 onto the scalp
SLOT_W = 6.0     # electrode slot width (holder stem is 5.6 mm)
SLOT_HALF = 13.0 # slot reaches this far each side of the 10-20 point (about +-4 %)

# Electrode holder (fits a standard 10 mm gold cup EEG electrode)
CUP_D, CUP_H = 10.7, 3.3
HOLDER_R = 8.0
STEM_R, GEL_R = 2.8, 1.4
TONGUE_L, TONGUE_H = 15.0, 2.6
STEM_LEN = T + 0.6


# --------------------------------------------------------------------------- geometry helpers
def scalp_curve(a, b, n=4000):
    th = np.linspace(-np.pi / 2, np.pi / 2, n)
    p = np.stack([a * np.sin(th), b * np.cos(th)], 1)
    nrm = np.stack([p[:, 0] / a ** 2, p[:, 1] / b ** 2], 1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return p, nrm, seg / seg[-1], seg[-1]


def band_centerline(a, b):
    """Band centre line, its length coordinate and the scalp fraction at each point."""
    p, nrm, frac, total = scalp_curve(a, b)
    keep = (frac >= F_START) & (frac <= F_END)
    c = p[keep] + nrm[keep] * (HH + T / 2)
    c[:, 0] *= 1 - CLAMP / (a + HH + T / 2)       # squeeze sideways (clamping force)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    return c, nrm[keep], s, frac[keep], total


def s_at(frac_line, s_line, f):
    return float(np.interp(f, frac_line, s_line))


def mesh_from_sdf(sdf, origin, step):
    """Triangles of the surface where the distance field is 0 (inside < 0)."""
    sdf = np.pad(sdf, 1, constant_values=1.0)
    v, f, _, _ = marching_cubes(sdf, level=0.0, spacing=(step, step, step))
    v += np.asarray(origin) - step
    tri = v[f]
    vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    if vol < 0:
        f = f[:, ::-1]
    return v, f


def write_stl(path, v, f, name):
    tri = v[f].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    with open(path, "wb") as fh:
        fh.write(name.encode()[:80].ljust(80, b" "))
        fh.write(struct.pack("<I", len(f)))
        rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        rec["n"], rec["v"] = n, tri
        fh.write(rec.tobytes())


def check_mesh(v, f):
    """Closed (watertight) means every edge is shared by exactly two triangles."""
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    tri = v[f]
    vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    return bool((counts == 2).all()), vol / 1000.0


# --------------------------------------------------------------------------- parts
def band_sdf(a, b, step=0.45):
    c, nrm, s, frac, total = band_centerline(a, b)
    lo = c.min(0) - (T + 3)
    hi = c.max(0) + (T + 3)
    xs = np.arange(lo[0], hi[0], step)
    zs = np.arange(lo[1], hi[1], step)
    ys = np.arange(-W / 2 - 2, W / 2 + 2, step)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    q = np.stack([X.ravel(), Z.ravel()], 1)
    d, i = cKDTree(c).query(q)
    i = np.clip(i, 1, len(c) - 2)
    tang = c[i + 1] - c[i - 1]
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    rel = q - c[i]
    sloc = (s[i] + np.einsum("ij,ij->i", rel, tang)).reshape(X.shape).astype(np.float32)  # along the band
    nloc = np.einsum("ij,ij->i", rel, nrm[i]).reshape(X.shape).astype(np.float32)        # outward from the head
    shape = (len(xs), len(ys), len(zs))
    S = np.broadcast_to(sloc[:, None, :], shape)
    N = np.broadcast_to(nloc[:, None, :], shape)
    Y = np.broadcast_to(ys.astype(np.float32)[None, :, None], shape)
    L = s[-1]
    # Band: a thick strip with rounded ends
    d_ends = np.maximum(-S, S - L)
    band = np.maximum.reduce([np.abs(N) - T / 2, np.abs(Y) - W / 2, d_ends])
    # Electrode slots (stadium shaped, straight through the band)
    for f_e in ELECTRODES.values():
        se = s_at(frac, s, f_e)
        slot = np.sqrt(np.maximum(np.abs(S - se) - SLOT_HALF, 0) ** 2 + Y ** 2) - SLOT_W / 2
        band = np.maximum(band, -slot)
    # Chin-strap slots near both ends (for 12 mm elastic)
    for se in (7.0, L - 7.0):
        strap = np.sqrt(np.maximum(np.abs(Y) - 5.2, 0) ** 2 + (S - se) ** 2) - 2.2
        band = np.maximum(band, -strap)
    # Measuring notches on both edges every 5 % of the ear-to-ear distance; deeper at C3, Cz, C4
    for k in range(int(F_START * 20) + 1, int(F_END * 20) + 1):
        fk = k / 20.0
        if not F_START + 0.01 < fk < F_END - 0.01:
            continue
        sk = s_at(frac, s, fk)
        depth = 2.4 if any(abs(fk - fe) < 1e-6 for fe in ELECTRODES.values()) else 1.2
        notch = np.maximum(np.abs(S - sk) - 0.6, (W / 2 - depth) - np.abs(Y))
        band = np.maximum(band, -notch)
    # "Front" bump on the outside of the band next to Cz, so it isn't worn backwards
    scz = s_at(frac, s, 0.5) + SLOT_HALF + 9.0
    bump = np.sqrt((S - scz) ** 2 + (Y - W / 4) ** 2 + (N - T / 2) ** 2) - 2.5
    band = np.minimum(band, np.maximum(bump, -N))
    return band.astype(np.float32), (xs[0], ys[0], zs[0]), step, total, (c, nrm, s, frac)


def holder_sdf(step=0.16):
    """Electrode holder, printed standing up. The cup electrode pushes in from below,
    its wire leaves through the side slot, and gel goes in through the top with a blunt syringe."""
    r_cup = CUP_D / 2
    top = HH
    zmax = HH + STEM_LEN + TONGUE_H
    xs = np.arange(-TONGUE_L / 2 - 1.5, TONGUE_L / 2 + 1.5, step)
    ys = np.arange(-HOLDER_R - 1.5, HOLDER_R + 1.5, step)
    zs = np.arange(-1.0, zmax + 1.0, step)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    R = np.hypot(X, Y)
    body = np.maximum.reduce([R - HOLDER_R, -Z, Z - top])
    # Chamfered bottom edge so it is comfortable on the scalp
    body = np.maximum(body, (R - Z - (HOLDER_R - 0.8)) / np.sqrt(2))
    cup = np.maximum(R - r_cup, Z - CUP_H)
    channel = np.maximum(R - 3.2, Z - (top - 2.0))
    wire = np.maximum.reduce([np.abs(X) - 1.3, -Y, Z - (top - 4.0)])
    body = np.maximum.reduce([body, -cup, -channel, -wire])
    stem = np.maximum.reduce([R - STEM_R, top - 0.5 - Z, Z - (top + STEM_LEN)])
    tongue = np.maximum.reduce([np.sqrt(np.maximum(np.abs(X) - (TONGUE_L / 2 - STEM_R), 0) ** 2 + Y ** 2) - STEM_R,
                                (top + STEM_LEN) - Z, Z - (top + STEM_LEN + TONGUE_H)])
    part = np.minimum.reduce([body, stem, tongue])
    gel = R - GEL_R
    part = np.maximum(part, -gel)
    # Two grip ribs on the side to twist the holder into its lock
    for sx in (-1, 1):
        rib = np.maximum.reduce([np.abs(Y) - 0.9, sx * X - (HOLDER_R + 1.2), HOLDER_R - 1.0 - sx * X,
                                 2.0 - Z, Z - (top - 1.0)])
        part = np.minimum(part, rib)
    return part.astype(np.float32), (xs[0], ys[0], zs[0]), step


# --------------------------------------------------------------------------- main
def make_band(size, out):
    a, b = SIZES[size]
    vol, origin, step, total, line = band_sdf(a, b)
    v, f = mesh_from_sdf(vol, origin, step)
    path = os.path.join(out, "band_%s.stl" % size)
    write_stl(path, v, f, "NeuroHand EEG band size %s" % size)
    ok, cm3 = check_mesh(v, f)
    ext = v.max(0) - v.min(0)
    print("band_%s.stl  ear-to-ear over the top %.0f mm  part %.0f x %.0f x %.0f mm  %.1f cm3  closed=%s"
          % (size, total, ext[0], ext[2], ext[1], cm3, ok))
    return v, f, line, total


def make_holder(out):
    vol, origin, step = holder_sdf()
    v, f = mesh_from_sdf(vol, origin, step)
    path = os.path.join(out, "electrode_holder.stl")
    write_stl(path, v, f, "NeuroHand electrode holder (10 mm cup)")
    ok, cm3 = check_mesh(v, f)
    ext = v.max(0) - v.min(0)
    print("electrode_holder.stl  %.1f x %.1f x %.1f mm  %.2f cm3  closed=%s" % (ext[0], ext[1], ext[2], cm3, ok))
    return v, f


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Make the NeuroHand headband STL files")
    ap.add_argument("--size", choices=sorted(SIZES), help="only this size (default: all)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for sz in ([a.size] if a.size else ["S", "M", "L"]):
        make_band(sz, a.out)
    make_holder(a.out)
