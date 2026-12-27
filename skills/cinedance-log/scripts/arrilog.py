#!/usr/bin/env python3
"""GENLOG — any image to ARRI LogC4 / AWG4 that round-trips through ARRI's official Rec.709 LUT.

The log is the exact inverse of ARRI_LogC4-to-Gamma24_Rec709-D65 (65-point cube) applied to the
original: wherever the original holds information, LUT(log) == original. Only where the original
is crushed to black (no recorded detail) does the Seedream log edit lend its rebuilt shadow texture,
pinned to the LogC4 black floor. Before saving, the log is put back through the LUT and compared
with the original (CIE ΔE); a log that fails the check is not delivered.

  arrilog.py prep    <image>                       -> sRGB JPEG for upload + nearest Seedream aspect
  arrilog.py fix     <original> <seedream> [opts]  -> LogC4 image in ~/Pictures/LOGimages, LUT-checked
  arrilog.py math    <original> [opts]             -> LogC4 by inverse LUT only (no Seedream)
  arrilog.py check   <log image> <original>        -> LUT round-trip check of any LogC4 image
  arrilog.py measure <image>                       -> black / grey / white / chroma of any image

Dependencies: numpy and the macOS `sips` tool only.
"""
import argparse, hashlib, json, math, os, struct, subprocess, sys, tempfile, zlib
import numpy as np

SRGB_ICC = "/System/Library/ColorSync/Profiles/sRGB Profile.icc"
OUT_DIR = os.path.expanduser("~/Pictures/LOGimages")
LUT_NAME = "ARRI_LogC4-to-Gamma24_Rec709-D65_v1_65.cube"
LUT_SEARCH = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "luts", LUT_NAME),
    os.path.expanduser("~/Downloads/ARRI_LogC4_v1-1_LUT_Package/LUTs/" + LUT_NAME),
    "/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/Arri/" + LUT_NAME,
]
SEEDREAM_ASPECTS = ["1:1", "4:3", "3:4", "16:9", "9:16", "3:2", "2:3", "21:9"]
LUMA = np.array([0.2126, 0.7152, 0.0722])
LOGC4_BLACK = 95 / 1023            # LogC4 code for scene black (linear 0)
CHECK_MEAN_DE = 1.5                # LUT(log) vs the neutral reference, CIE76 ΔE, where Seedream was not used
CHECK_DETAIL_P99_DE = 2.5         # where the original holds detail (outside the crushed blacks)
CHECK_DETAIL_SHARE_3DE = 0.003    # at most 0.3% of those pixels off by more than ΔE 3
CHECK_NEUTRAL_AB = 1.5            # |a*|,|b*| of greys, blacks and whites through the LUT
CHECK_SAT = 0.07          # saturation through the LUT within 7% of the original's (median, overall and skin)
CHECK_SKIN_HUE = 3.0      # skin hue within 3 degrees after the LUT
CHECK_REBUILT_L = 10.0            # rebuilt blacks: lift over the reference through the LUT (L*, 99th pct)
CAL_MEAN_DE = 4.0                 # calibrated mode: blurred LUT(log) vs neutral reference
CAL_P95_DE = 12.0
CAL_NEUTRAL_AB = 2.0
ARRI_BLACK = 0.05                # arri colour: darkest display level the LUT should show (not pure black)
ARRI_HEADROOM = 0.035             # ...and whites stay this far under clipping
ARRI_LOOK_KNEE, ARRI_LOOK_WHITE = 0.75, 4.0   # full-ARRI mode: inverse camera knee, original white -> 4x diffuse white
ARRI_LOOK_GAIN, ARRI_LOOK_SAT, ARRI_LOOK_HUE = 1.005, 1.25, -1.14   # calibrated on ARRI's ALEXA 35 reference frame (genlog_test/arri_reftest.py)
SKIN_PULL = 0.8           # full-ARRI mode: how far skin tones move toward ARRI's measured skin locus (references/arri_skin_curve.json)
ARRI_LOOK_FLOOR = 0.03    # full-ARRI mode: the darkest black renders at this display level, never at zero
CHECK_TONE = True
CHECK_BLACK_L = 4.0       # L* below this through the LUT counts as crushed black (2.0 in full-ARRI mode, whose floor is darker)
CAMERA_KEEP_C0, CAMERA_KEEP_C1 = 40.0, 70.0   # camera mode: from this CIELAB chroma on, colours keep the original's saturation
CRUSHED_DESAT = 0.0       # how far crushed-black pixels are pulled to neutral before encoding (ARRI mode)
SHADOW_TINT = 0.8         # how much of the darkest recorded tones' colour the opened shadows take
SHADOW_MIN = 0.008        # the opened shadow band starts this far (LogC4 code) above the black floor
SHADOW_BAND = 0.04                # original mode: crushed blacks are opened into LogC4 [floor, floor+band]
TOE_OFFSET = 0.052                # warp mode, no crushed blacks: the darkest tone sits this far above the LogC4 floor
TOE_END = 0.100                   # ...and crushed tones are spread up to here (dark grey with detail through the LUT)
REG_MU = 1e-4                     # inverse-LUT regularisation, see _lm_solve


# ---------------------------------------------------------------- image IO (sips + numpy)
def _sips(*args):
    r = subprocess.run(["sips", *args], capture_output=True, text=True)
    if r.returncode != 0 or "not a valid file" in r.stderr + r.stdout or "Error" in r.stderr:
        sys.exit(f"sips failed: {' '.join(args)}\n{r.stderr.strip()}")
    return r.stdout


def _real(path):
    path = os.path.realpath(os.path.expanduser(path))
    if not os.path.isfile(path):
        sys.exit(f"image not found (or a broken link): {path}")
    return path


def _parse_bmp(path):
    d = open(path, "rb").read()
    if d[:2] != b"BM":
        sys.exit(f"not a BMP: {path}")
    off = struct.unpack_from("<I", d, 10)[0]
    hsize, w, h, _, bpp, comp = struct.unpack_from("<IiiHHI", d, 14)
    top_down, h = h < 0, abs(h)
    if bpp not in (24, 32):
        sys.exit(f"unsupported BMP depth {bpp}")
    stride = ((w * bpp + 31) // 32) * 4
    raw = np.frombuffer(d, dtype=np.uint8, count=stride * h, offset=off).reshape(h, stride)
    if bpp == 24:
        px = raw[:, : w * 3].reshape(h, w, 3)[..., ::-1]
    else:
        masks = struct.unpack_from("<III", d, 54) if comp == 3 else (0x00FF0000, 0x0000FF00, 0x000000FF)
        words = raw[:, : w * 4].copy().view("<u4").reshape(h, w)
        px = np.stack([((words & m) >> ((m & -m).bit_length() - 1)).astype(np.uint8) for m in masks], axis=-1)
    return np.ascontiguousarray(px if top_down else px[::-1])


def read_srgb(path, size=None, crop=None):
    """Any image macOS opens -> float32 RGB in sRGB, 0..1. crop=(h,w) centre crop, size=(h,w) resample."""
    path = _real(path)
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "src.tiff")
        _sips("-s", "format", "tiff", path, "--out", src)
        try:
            _sips("--matchTo", SRGB_ICC, src, "--out", src)
        except SystemExit:
            pass                                                     # untagged: assume sRGB
        if crop:
            _sips("-c", str(crop[0]), str(crop[1]), src, "--out", src)
        if size:
            _sips("-z", str(size[0]), str(size[1]), src, "--out", src)
        bmp = os.path.join(td, "x.bmp")
        _sips("-s", "format", "bmp", src, "--out", bmp)
        return _parse_bmp(bmp).astype(np.float32) / 255.0


def image_size(path):
    out = _sips("-g", "pixelWidth", "-g", "pixelHeight", _real(path))
    vals = dict(l.strip().split(": ") for l in out.splitlines()[1:] if ": " in l)
    return int(vals["pixelHeight"]), int(vals["pixelWidth"])


def write_png16(path, rgb):
    a = np.clip(np.round(rgb * 65535), 0, 65535).astype(">u2")
    h, w, _ = a.shape
    rows = b"".join(b"\x00" + a[y].tobytes() for y in range(h))

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")
    open(path, "wb").write(png)


def save(rgb, out_path, quality=95):
    ext = os.path.splitext(out_path)[1].lower()
    if ext == ".png":
        write_png16(out_path, rgb)
        return
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, "o.png")
        write_png16(tmp, rgb)
        fmt = {".jpg": "jpeg", ".jpeg": "jpeg", ".tif": "tiff", ".tiff": "tiff"}.get(ext, "png")
        args = ["-s", "format", fmt] + (["-s", "formatOptions", str(quality)] if fmt == "jpeg" else [])
        _sips(*args, tmp, "--out", out_path)


def out_path_for(original, fmt, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    stem, ext = os.path.splitext(os.path.basename(original))
    ext = "." + (fmt or "png")                                       # lossless 16-bit only
    p, n = os.path.join(out_dir, f"{stem}_log{ext}"), 2
    while os.path.exists(p):
        p, n = os.path.join(out_dir, f"{stem}_log_{n}{ext}"), n + 1
    return p


# ---------------------------------------------------------------- the ARRI LUT and its inverse
def find_lut(path=None):
    for p in ([path] if path else LUT_SEARCH):
        if p and os.path.isfile(os.path.expanduser(p)):
            return os.path.realpath(os.path.expanduser(p))
    sys.exit(f"ARRI LUT not found. Pass --lut <path to {LUT_NAME}>")


def load_cube(path):
    size, vals = None, []
    for line in open(path):
        p = line.split()
        if not p or p[0].startswith("#"):
            continue
        if p[0] == "LUT_3D_SIZE":
            size = int(p[1])
        elif p[0][0] in "0123456789-.":
            vals.append([float(v) for v in p[:3]])
    if not size or len(vals) != size ** 3:
        sys.exit(f"not a 3D cube LUT: {path}")
    return np.array(vals, dtype=np.float64).reshape(size, size, size, 3)   # [b][g][r], red fastest


def apply_lut(t, x, chunk=1 << 20):
    """Trilinear 3D LUT on (..., 3) RGB in 0..1; t is [b][g][r]."""
    n = t.shape[0]
    flat = np.asarray(x, dtype=np.float64).reshape(-1, 3)
    out = np.empty_like(flat)
    for s in range(0, len(flat), chunk):
        v = np.clip(flat[s:s + chunk], 0, 1) * (n - 1)
        i = np.minimum(np.floor(v).astype(np.int64), n - 2)
        f = v - i
        acc = 0
        for dr in (0, 1):
            wr = f[:, 0] if dr else 1 - f[:, 0]
            for dg in (0, 1):
                wg = f[:, 1] if dg else 1 - f[:, 1]
                for db in (0, 1):
                    wb = f[:, 2] if db else 1 - f[:, 2]
                    acc = acc + (wr * wg * wb)[:, None] * t[i[:, 2] + db, i[:, 1] + dg, i[:, 0] + dr]
        out[s:s + chunk] = acc
    return out.reshape(np.shape(x))


def _neutral_inverse(t):
    """Per-channel start point: invert the LUT's neutral (grey) axis."""
    xs = np.linspace(0, 1, 4097)
    ys = apply_lut(t, np.repeat(xs[:, None], 3, axis=1)).mean(axis=1)
    ys = np.maximum.accumulate(ys)
    keep = np.concatenate([[True], np.diff(ys) > 1e-9])
    return lambda y: np.interp(y, ys[keep], xs[keep])


def _lm_solve(t, y, x0, iters=80, lo=0.0, mu=None, prior=None):
    """Damped Gauss–Newton per sample with step acceptance: x in [lo,1]^3 with LUT(x) ~ y.
    A weak pull (mu) towards the smooth start x0 picks, among the many LogC4 values the LUT's gamut
    compression maps to almost the same colour, the one nearest x0, so neighbouring colours get
    neighbouring log values instead of scattering into blotches."""
    mu = REG_MU if mu is None else mu
    prior = (x0 if prior is None else prior).astype(np.float64).copy()
    x = np.clip(x0.astype(np.float64).copy(), lo, 1.0)
    f = apply_lut(t, x)
    cost = lambda f_, x_: ((f_ - y) ** 2).sum(-1) + mu * ((x_ - prior) ** 2).sum(-1)
    err = cost(f, x)
    lam = np.full(len(x), 1e-3)
    eye = np.eye(3)
    for _ in range(iters):
        J = np.empty((len(x), 3, 3))
        for k in range(3):
            h = np.where(x[:, k] > 1 - 2e-4, -1e-4, 1e-4)            # stay inside the cube
            xe = x.copy(); xe[:, k] += h
            J[:, :, k] = (apply_lut(t, xe) - f) / h[:, None]
        JT = np.swapaxes(J, 1, 2)
        H = JT @ J + mu * eye
        A = H + lam[:, None, None] * (eye + np.einsum("nii->ni", H)[:, :, None] * eye)
        g = (JT @ (f - y)[..., None])[..., 0] + mu * (x - prior)
        xn = np.clip(x - np.linalg.solve(A, g[..., None])[..., 0], lo, 1.0)
        fn = apply_lut(t, xn)
        en = cost(fn, xn)
        ok = en < err
        x[ok], f[ok], err[ok] = xn[ok], fn[ok], en[ok]
        lam = np.clip(np.where(ok, lam / 3, lam * 4), 1e-9, 1e6)
    return x, np.sqrt(((f - y) ** 2).sum(-1))


_INIT_CACHE = {}


def _global_init(t, bins=40, dense=97):
    """Coarse global inverse: a dense sampling of LogC4 inputs is pushed through the LUT and binned
    in the Rec.709 cube; each bin keeps the input nearest the smooth neutral-axis guess, and empty
    bins take a filled neighbour. Starting the solve from here avoids the local minima that the
    LUT's gamut compression creates for bright saturated colours."""
    key = (id(t), bins, dense)
    if key in _INIT_CACHE:
        return _INIT_CACHE[key]
    g = np.linspace(0, 1, dense)
    r, gg, b = np.meshgrid(g, g, g, indexing="ij")
    X = np.stack([r, gg, b], axis=-1).reshape(-1, 3)
    F = np.clip(apply_lut(t, X), 0, 1)
    idx = np.minimum((F * bins).astype(np.int64), bins - 1)
    flat = (idx[:, 0] * bins + idx[:, 1]) * bins + idx[:, 2]
    centre = (idx + 0.5) / bins
    score = np.abs(X - _neutral_inverse(t)(centre)).sum(-1)
    order = np.lexsort((score, flat))
    first = np.concatenate([[True], np.diff(flat[order]) != 0])
    table = np.full((bins, bins, bins, 3), np.nan)
    table.reshape(-1, 3)[flat[order][first]] = X[order][first]
    for _ in range(bins):                                        # fill empty bins from neighbours
        empty = np.isnan(table[..., 0])
        if not empty.any():
            break
        pad = np.pad(table, ((1, 1), (1, 1), (1, 1), (0, 0)), constant_values=np.nan)
        for d in ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)):
            nb = np.roll(pad, d[1], axis=d[0])[1:-1, 1:-1, 1:-1]
            fill = np.isnan(table[..., 0]) & ~np.isnan(nb[..., 0])
            table[fill] = nb[fill]
    table = table.reshape(-1, 3)

    def lookup(y):
        q = np.minimum((np.clip(y, 0, 1) * bins).astype(np.int64), bins - 1)
        return table[(q[:, 0] * bins + q[:, 1]) * bins + q[:, 2]]
    _INIT_CACHE[key] = lookup
    return lookup


def to_logc4(srgb, t):
    """Display Rec.709/sRGB code values -> LogC4 that maps back through the LUT.
    Solved once per distinct 8-bit colour: from the global start, then, where that is still off,
    again from the neutral-axis start; the better of the two is kept."""
    q = np.clip(np.round(np.asarray(srgb) * 255), 0, 255).astype(np.int32).reshape(-1, 3)
    codes = (q[:, 0] << 16) | (q[:, 1] << 8) | q[:, 2]
    uniq, back = np.unique(codes, return_inverse=True)
    y = np.stack([(uniq >> 16) & 255, (uniq >> 8) & 255, uniq & 255], axis=1) / 255.0
    prior = _neutral_inverse(t)(y)
    start = _global_init(t)(y)
    start = np.where(np.isnan(start), prior, start)
    x, err = _lm_solve(t, y, start, prior=prior)
    redo = err > 1 / 255
    if redo.any():
        x2, err2 = _lm_solve(t, y[redo], prior[redo], prior=prior[redo])
        better = err2 < err[redo]
        sub = np.where(redo)[0][better]
        x[sub], err[sub] = x2[better], err2[better]
    return x[back].reshape(np.shape(srgb))


# ---------------------------------------------------------------- ARRI colour (camera-style encode)
AWG4 = [(0.7347, 0.2653), (0.1424, 0.8576), (0.0991, -0.0308)]
_REC709 = [(0.64, 0.33), (0.30, 0.60), (0.15, 0.06)]


def _rgb_to_xyz(prim, white=(0.3127, 0.3290)):
    P = np.array([[x / y, 1.0, (1 - x - y) / y] for x, y in prim]).T
    W = np.array([white[0] / white[1], 1.0, (1 - white[0] - white[1]) / white[1]])
    return P * np.linalg.solve(P, W)


M_709_TO_AWG4 = np.linalg.inv(_rgb_to_xyz(AWG4)) @ _rgb_to_xyz(_REC709)
Y_AWG4 = _rgb_to_xyz(AWG4)[1]
_LC4_A = (2 ** 18 - 16) / 117.45
_LC4_B = (1023 - 95) / 1023
_LC4_C = 95 / 1023
_LC4_S = (7 * np.log(2) * 2 ** (7 - 14 * _LC4_C / _LC4_B)) / (_LC4_A * _LC4_B)
_LC4_T = (2 ** (14 * (-_LC4_C / _LC4_B) + 6) - 64) / _LC4_A


def srgb_to_linear(v):
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def logc4_encode(x):
    x = np.asarray(x, dtype=np.float64)
    return np.where(x >= _LC4_T, (np.log2(np.maximum(_LC4_A * x + 64, 1e-12)) - 6) / 14 * _LC4_B + _LC4_C,
                    (x - _LC4_T) / _LC4_S)


def logc4_decode(e):
    e = np.asarray(e, dtype=np.float64)
    return np.where(e >= 0, (2 ** (14 * (e - _LC4_C) / _LC4_B + 6) - 64) / _LC4_A, e * _LC4_S + _LC4_T)


CHROMA_GRID = 65          # sRGB grid of the saturation-matched encode table
ENCODE_VERSION = 5        # bump when the encode maths change (invalidates the disk cache)
_SGRID = {}


def _chroma_basis():
    """Orthonormal basis of the AWG4 plane of constant luminance (Y . d = 0)."""
    y = Y_AWG4 / np.linalg.norm(Y_AWG4)
    e1 = np.array([1.0, -1.0, 0.0]); e1 -= (e1 @ y) * y; e1 /= np.linalg.norm(e1)
    return e1, np.cross(y, e1)


def _arri_encode(srgb, t, s=1.0, black=ARRI_BLACK, headroom=ARRI_HEADROOM, xg=None, phi=0.0):
    """ALEXA-style encode: chromaticity from the original's linear light in ARRI Wide Gamut 4, its
    distance from neutral scaled by s, luminance on the LUT's neutral axis, LogC4 curve."""
    srgb = np.asarray(srgb, dtype=np.float64)
    yd = black + (1.0 - black - headroom) * np.clip(srgb @ LUMA, 0, 1)   # display luma of the original
    L = logc4_decode((xg if xg is not None else _neutral_inverse(t))(yd))  # scene-linear luminance
    awg = srgb_to_linear(np.clip(srgb, 0, 1)) @ M_709_TO_AWG4.T
    Ya = awg @ Y_AWG4
    w = np.clip(Ya / 1e-3, 0, 1)[..., None]                       # chroma fades out only at true black
    ratio = np.where(Ya[..., None] > 1e-6, awg / np.maximum(Ya, 1e-6)[..., None], 1.0)
    s = np.asarray(s, dtype=np.float64)
    s = s[..., None] if s.ndim else s
    d = ratio - 1.0                                               # chroma vector, zero luminance
    phi = np.asarray(phi, dtype=np.float64)
    if phi.any():
        e1, e2 = _chroma_basis()
        u, v = d @ e1, d @ e2
        c, sn = np.cos(phi), np.sin(phi)
        d = (u * c - v * sn)[..., None] * e1 + (u * sn + v * c)[..., None] * e2
    rgb = L[..., None] * (w * (1.0 + s * d) + (1 - w))           # luminance is unchanged by s and phi
    return np.clip(logc4_encode(np.maximum(rgb, 0)), 0, 1)


def _chroma_solve(q, t, black, headroom, xg, lock_skin=True):
    """Per colour q (sRGB, (N,3)): the AWG4 chroma scale s - and, for skin tones, the hue rotation phi
    in the constant-luminance plane - whose ARRI LUT render has exactly q's CIELAB chroma (and, on
    skin, q's hue). The original is already a rendered picture: its contrast curve has stretched its
    saturation once and the LUT's curve would stretch it again (lips, magenta, foliage ~1.2x) while
    washing out soft blues and pale highlight skin."""
    lq = srgb_to_lab(q)
    ct, hq = np.hypot(lq[:, 1], lq[:, 2]), np.arctan2(lq[:, 2], lq[:, 1])
    skin = _skin_weight(lq[:, 1], lq[:, 2])
    phi = np.zeros(len(q))

    def render(sc, ph):
        return srgb_to_lab(np.clip(apply_lut(t, _arri_encode(q, t, sc, black, headroom, xg, ph)), 0, 1))

    awg = srgb_to_linear(np.clip(q, 0, 1)) @ M_709_TO_AWG4.T
    Ya = np.maximum(awg @ Y_AWG4, 1e-6)
    d0 = awg / Ya[:, None] - 1.0
    e1, e2 = _chroma_basis()

    def scale(ph):
        # search only inside the AWG4 gamut: past the point where a channel reaches zero light, a second,
        # clipped "solution" with the same chroma exists and neighbouring colours would jump between them
        u, v = d0 @ e1, d0 @ e2
        d = (u * np.cos(ph) - v * np.sin(ph))[:, None] * e1 + (u * np.sin(ph) + v * np.cos(ph))[:, None] * e2
        neg = np.where(d < -1e-9, -1.0 / np.minimum(d, -1e-9), np.inf).min(axis=1)
        lo, hi = np.zeros(len(q)), np.minimum(6.0, 0.98 * neg)
        for _ in range(18):
            mid = (lo + hi) / 2
            lb = render(mid, ph)
            big = np.hypot(lb[:, 1], lb[:, 2]) > ct
            hi, lo = np.where(big, mid, hi), np.where(big, lo, mid)
        return (lo + hi) / 2

    sc = scale(phi)
    for _ in range(4 if lock_skin else 0):                        # hue lock on skin: phi -= hue error
        lb = render(sc, phi)
        err = np.angle(np.exp(1j * (np.arctan2(lb[:, 2], lb[:, 1]) - hq)))
        phi = np.clip(phi - skin * np.where(ct > 1.5, err, 0), -0.5, 0.5)
    return scale(phi), phi


def _encode_lut(t, black=ARRI_BLACK, headroom=ARRI_HEADROOM, n=CHROMA_GRID, lock_skin=True):
    """sRGB -> LogC4 as a 3D table [r][g][b]: every node is the exact saturation-matched ALEXA encode
    of its colour. Interpolating finished log values (not the scale) stays exact near grey, where the
    scale itself is ill-defined. A function of colour only: no spatial artifacts. Cached on disk."""
    key = (id(t), black, headroom, n, lock_skin)
    if key in _SGRID:
        return _SGRID[key]
    h = hashlib.sha1(np.ascontiguousarray(t).tobytes() + repr((black, headroom, n, lock_skin, ENCODE_VERSION)).encode()).hexdigest()[:16]
    cache = os.path.join(tempfile.gettempdir(), "genlog_cache", f"encode_{h}.npy")
    if os.path.isfile(cache):
        grid = np.load(cache)
    else:
        g = np.linspace(0, 1, n)
        q = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
        xg = _neutral_inverse(t)
        sc, phi = _chroma_solve(q, t, black, headroom, xg, lock_skin)
        # deep shadows keep the plain encode: matching chroma there pulls near-black colours below the
        # floor, and the crushed zones are opened by the Seedream fill anyway
        kl = np.clip((srgb_to_lab(q)[:, 0] - 10) / 15, 0, 1)
        grid = _arri_encode(q, t, 1 + kl * (sc - 1), black, headroom, xg, kl * phi).reshape(n, n, n, 3)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        np.save(cache, grid)
    _SGRID[key] = grid
    return grid


def _interp3(grid, x):
    """Trilinear lookup of an [r][g][b](,...) grid at (..., 3) colours in 0..1."""
    n = grid.shape[0]
    v = np.clip(np.asarray(x, dtype=np.float64).reshape(-1, 3), 0, 1) * (n - 1)
    i = np.minimum(np.floor(v).astype(np.int64), n - 2)
    f = v - i
    acc = 0
    for dr in (0, 1):
        wr = f[:, 0] if dr else 1 - f[:, 0]
        for dg in (0, 1):
            wg = f[:, 1] if dg else 1 - f[:, 1]
            for db in (0, 1):
                wb = f[:, 2] if db else 1 - f[:, 2]
                wt = wr * wg * wb
                val = grid[i[:, 0] + dr, i[:, 1] + dg, i[:, 2] + db]
                acc = acc + (wt[:, None] if val.ndim > 1 else wt) * val
    return acc.reshape(np.shape(x)[:-1] + grid.shape[3:])


def to_logc4_arri_scene(srgb, t, black=ARRI_BLACK, headroom=ARRI_HEADROOM, xg=None):
    """ARRI look from the scene: the original is taken as a picture rendered by a camera-style tone
    curve applied per channel, and that curve - the ARRI LUT's own neutral axis - is undone channel by
    channel. That removes the original's own contrast-driven saturation, so nothing is stretched twice,
    and gives scene-linear Rec.709 light; into AWG4 and LogC4. Through the LUT, greys and tonality come
    back exactly as the original's, and every colour - hue, saturation, skin - is ARRI's own rendering
    of that scene, as if it had been shot on an ALEXA."""
    srgb = np.asarray(srgb, dtype=np.float64)
    v = black + (1.0 - black - headroom) * np.clip(srgb, 0, 1)
    lin = logc4_decode((xg if xg is not None else _neutral_inverse(t))(v))
    return np.clip(logc4_encode(np.maximum(lin @ M_709_TO_AWG4.T, 0)), 0, 1)


def to_logc4_arri_look(srgb, t, floor=ARRI_LOOK_FLOOR, xg=None, raw=False, extra_sat=1.0, extra_hue=0.0):
    if not raw:                                                   # the table: ARRI colour + ARRI skin locus
        return np.clip(_interp3(_look_table(t), srgb), 0, 1)
    """Full ARRI look: nothing is matched to the original. The original is read as a standard Rec.709
    camera picture: only that camera's standard curve (BT.709 OETF) is undone per channel, so middle
    grey lands at 18% scene reflectance as on an ALEXA. Scene-linear Rec.709 -> AWG4 -> LogC4. The
    official LUT then applies ARRI's own S-curve (contrast, toe, highlight roll-off), saturation, hues
    and skin. The only additions: a tiny flare so the darkest black renders at `floor` instead of zero."""
    v = np.clip(np.asarray(srgb, dtype=np.float64), 0, 1)
    lin = np.where(v < 0.081, v / 4.5, ((v + 0.099) / 1.099) ** (1 / 0.45))
    # a camera's knee squeezes the highlights above diffuse white into the top of the code range; undo
    # it smoothly (C1 at the knee) so clipped-looking whites become 2 stops of highlight for ARRI's
    # roll-off. ONE factor for all three channels, taken from the brightest channel: done per channel it
    # stretched red more than green/blue on bright skin and turned faces pink
    k = ARRI_LOOK_KNEE
    m = v.max(axis=-1, keepdims=True)
    lm = np.where(m < 0.081, m / 4.5, ((m + 0.099) / 1.099) ** (1 / 0.45))
    lin = lin * (lm + (ARRI_LOOK_WHITE - 1.0) * np.clip((m - k) / (1 - k), 0, 1) ** 2) / np.maximum(lm, 1e-6)
    flare = float(logc4_decode((xg if xg is not None else _neutral_inverse(t))(np.array([floor])))[0])
    awg = lin @ M_709_TO_AWG4.T
    # calibration against ARRI's own ALEXA 35 reference frame (Helen & John: true LogC4 + its Rec.709):
    # the Rec.709 camera curve undone per channel takes out more saturation than ARRI's rendering puts
    # back; this exposure / saturation / hue trim (in AWG4, around luminance) makes ALEXA material
    # round-trip with ARRI's colour (v3.8, hue-preserving knee): saturation 0.995, skin +0.7..+1.3 deg, dE 4.4 -> 2.97; floor 0.03 = ARRI's own black depth
    y = (awg @ Y_AWG4)[..., None]
    d = awg - y
    e1, e2 = _chroma_basis()
    u, w = d @ e1, d @ e2
    ang = np.radians(ARRI_LOOK_HUE) + np.asarray(extra_hue, dtype=np.float64)
    c, sn = np.cos(ang), np.sin(ang)
    d = (u * c - w * sn)[..., None] * e1 + (u * sn + w * c)[..., None] * e2
    xs = np.asarray(extra_sat, dtype=np.float64)
    awg = ARRI_LOOK_GAIN * (y + ARRI_LOOK_SAT * (xs[..., None] if xs.ndim else xs) * d)
    return np.clip(logc4_encode(np.maximum(awg + max(flare, 0.0), 0)), 0, 1)


def _arri_skin_curve():
    """ARRI's skin locus: CIELAB chroma and hue of real skin through the official LUT, per output
    lightness. Measured on ARRI's ALEXA 35 reference frame (Helen & John, fair and dark skin): their
    true LogC4 skin, exposed from -1 to +2.5 stops, rendered by the LUT (references/arri_skin_curve.json)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "arri_skin_curve.json")
    c = np.array(json.load(open(path)), dtype=np.float64)
    return c[:, 0], c[:, 1], c[:, 2]


def _look_table(t, n=CHROMA_GRID):
    """Full-ARRI encode as an sRGB -> LogC4 table. Every colour is ARRI's own rendering, except skin
    tones: their chroma and hue through the LUT are pulled (SKIN_PULL) toward ARRI's skin locus at the
    same lightness, by a chroma scale and a small rotation in the constant-luminance AWG4 plane (so
    lightness does not move). A function of colour only, cached on disk."""
    key = ("look", id(t), n, ARRI_LOOK_GAIN, ARRI_LOOK_SAT, ARRI_LOOK_HUE, ARRI_LOOK_FLOOR, ARRI_LOOK_KNEE, ARRI_LOOK_WHITE, SKIN_PULL)
    if key in _SGRID:
        return _SGRID[key]
    h = hashlib.sha1(np.ascontiguousarray(t).tobytes() + repr(key[2:] + (ENCODE_VERSION,)).encode()).hexdigest()[:16]
    cache = os.path.join(tempfile.gettempdir(), "genlog_cache", f"look_{h}.npy")
    if os.path.isfile(cache):
        grid = np.load(cache)
    else:
        g = np.linspace(0, 1, n)
        q = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
        xg = _neutral_inverse(t)
        grid = to_logc4_arri_look(q, t, xg=xg, raw=True)
        lab = srgb_to_lab(np.clip(apply_lut(t, grid), 0, 1))
        L, C = lab[:, 0], np.hypot(lab[:, 1], lab[:, 2])
        hd = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
        w = (np.clip((hd - 30) / 8, 0, 1) * np.clip((72 - hd) / 8, 0, 1) * np.clip((C - 4) / 4, 0, 1)
             * np.clip((40 - C) / 8, 0, 1) * np.clip((L - 8) / 8, 0, 1))
        sel = w > 0.01
        if sel.any():
            cl, cc, ch = _arri_skin_curve()
            Ls, Cs, Hs, ws = L[sel], C[sel], hd[sel], w[sel]
            c_goal = Cs + ws * SKIN_PULL * (np.interp(Ls, cl, cc) - Cs)
            h_goal = np.radians(Hs + ws * 0.5 * SKIN_PULL * (np.interp(Ls, cl, ch) - Hs))
            qs = q[sel]
            def render(sc, ph):
                lg = to_logc4_arri_look(qs, t, xg=xg, raw=True, extra_sat=sc, extra_hue=ph)
                return lg, srgb_to_lab(np.clip(apply_lut(t, lg), 0, 1))
            sc, ph = np.ones(len(qs)), np.zeros(len(qs))
            for _ in range(6):                                    # chroma by secant-like ratio, hue by error
                _, lb = render(sc, ph)
                cb = np.maximum(np.hypot(lb[:, 1], lb[:, 2]), 1e-3)
                sc = np.clip(sc * (c_goal / cb) ** 0.8, 0.3, 3.0)
                err = np.angle(np.exp(1j * (np.arctan2(lb[:, 2], lb[:, 1]) - h_goal)))
                ph = np.clip(ph - err, -0.4, 0.4)
            grid[sel] = render(sc, ph)[0]
        grid = grid.reshape(n, n, n, 3)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        np.save(cache, grid)
    _SGRID[key] = grid
    return grid


def to_logc4_arri_camera(srgb, t, black=ARRI_BLACK, headroom=ARRI_HEADROOM):
    """ARRI colour from the scene for natural colours (skin, foliage, skies, interiors), but strongly
    saturated colours - neon, coloured light, a red room - keep their saturation and hue. Undoing the
    curve channel by channel puts such colours, whose other channels the original crushed to zero, on
    the very edge of the gamut, and the LUT's gamut compression would then turn deep crimson into
    washed pink. Blend weight from the original's CIELAB chroma: ARRI below C* 40, the original's
    saturation from C* 70 up; both encodes are smooth in colour, so is the blend."""
    srgb = np.asarray(srgb, dtype=np.float64)
    lab = srgb_to_lab(np.clip(srgb, 0, 1))
    wgt = np.clip((np.hypot(lab[..., 1], lab[..., 2]) - CAMERA_KEEP_C0) / (CAMERA_KEEP_C1 - CAMERA_KEEP_C0), 0, 1)[..., None]
    scene = to_logc4_arri_scene(srgb, t, black, headroom)
    if not wgt.any():
        return scene
    return (1 - wgt) * scene + wgt * to_logc4_arri(srgb, t, black, headroom, skin_hue="arri")


def to_logc4_arri(srgb, t, black=ARRI_BLACK, headroom=ARRI_HEADROOM, match_chroma=True, skin_hue="original"):
    """Encode the picture the way an ALEXA would see it, so the ARRI LUT renders ARRI colour:
    chromaticity from the original's linear light, taken into ARRI Wide Gamut 4 and coded with the
    LogC4 curve; luminance chosen on the LUT's neutral axis so the tonality through the LUT follows
    the original, with whites kept below clipping and blacks just above zero; saturation matched per
    colour so that through the LUT it equals the original's, and skin keeps its exact hue."""
    if not match_chroma:
        return _arri_encode(srgb, t, 1.0, black, headroom)
    return np.clip(_interp3(_encode_lut(t, black, headroom, lock_skin=skin_hue == "original"), srgb), 0, 1)


def smooth_steps(log, t, sigma):
    """Take the original's 8-bit staircase out of the log, so gradients - skin above all - stay smooth
    when the log is graded: blur, but keep only changes that are invisible after the LUT."""
    base = apply_lut(t, log)
    # not in the deep shadows: the LUT's toe is so flat there that blurring passes the 1/255 test while
    # pulling dark greys down onto the floor (and crushed zones are opened by the Seedream fill anyway)
    zone = np.clip((base @ LUMA - 0.04) / 0.04, 0, 1)[..., None]
    out = log
    for s in (sigma * 2, sigma, sigma / 3):
        cand = out + zone * (gblur(out, s) - out)
        ok = (np.abs(apply_lut(t, cand) - base) <= 1.0 / 255).all(axis=-1)
        out = np.where(ok[..., None], cand, out)
    return out


# ---------------------------------------------------------------- image maths
def gblur(img, sigma):
    """Gaussian-like blur: three box passes per axis (cumulative sums), reflect edges."""
    if sigma <= 0.5:
        return img.copy()
    r = max(1, int(round((math.sqrt(4 * sigma * sigma + 1) - 1) / 2)))
    out = img.astype(np.float64)
    for axis in (0, 1):
        for _ in range(3):
            pad = [(0, 0)] * out.ndim
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(out, pad, mode="reflect"), axis=axis)
            hi = np.take(c, range(2 * r + 1, c.shape[axis]), axis=axis)
            lo = np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis=axis)
            out = (hi - lo) / (2 * r + 1)
    return out


def srgb_to_lab(rgb):
    v = np.asarray(rgb, dtype=np.float64)
    lin = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def lab_to_srgb(lab):
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    fy = (L + 16) / 116
    f = np.stack([fy + a / 500, fy, fy - b / 200], axis=-1)
    xyz = np.where(f ** 3 > 216 / 24389, f ** 3, (116 * f - 16) / (24389 / 27)) * np.array([0.95047, 1.0, 1.08883])
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    lin = np.clip(xyz @ np.linalg.inv(M).T, 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


BAND_CENTRES = np.array([3, 10, 20, 32, 45, 58, 70, 82, 92, 98.0])


NEUTRAL_C = 10.0                  # a pixel counts as "should be grey" only below this Lab chroma
NEUTRAL_COLOUR_C = 22.0           # pixels this chromatic (skin, lips, coloured light) keep their hue: no cast removal
NEUTRAL_MIN_SHARE = 0.02          # a lightness band is corrected only if this share of it is near-grey
NEUTRAL_MAX_CAST = 6.0            # never shift a band by more than this (a cast, not a recolour)


def _skin_weight(a, b):
    """1 on skin tones (CIELAB hue 20-80 degrees, tapered, with at least a little colour), else 0.
    Pale skin in highlights is almost as colourless as a grey: without this it is taken for a cast."""
    h = np.degrees(np.arctan2(b, a)) % 360
    c = np.hypot(a, b)
    return (np.clip((h - 12) / 8, 0, 1) * np.clip((88 - h) / 8, 0, 1)
            * np.clip((c - 3) / 3, 0, 1) * np.clip((45 - c) / 8, 0, 1))   # real skin stays below C* ~40


def _band_cast(L, a, b, centres=BAND_CENTRES, width=7.0):
    """Per lightness band: the colour cast of the pixels that are nearly grey already (chroma below
    NEUTRAL_C). Skin, coloured light and coloured objects are never taken for a cast: a band with
    too few near-grey pixels is left out, and the shift is capped at NEUTRAL_MAX_CAST."""
    C = np.hypot(a, b)
    out = []
    for c in centres:
        band = np.abs(L - c) < width
        nb = band.sum()
        sel = band & (C < NEUTRAL_C) & (_skin_weight(a, b) < 0.5)
        if nb < 200 or sel.sum() < max(200, NEUTRAL_MIN_SHARE * nb):
            continue
        ca, cb = float(np.median(a[sel])), float(np.median(b[sel]))
        m = np.hypot(ca, cb)
        if m > NEUTRAL_MAX_CAST:
            ca, cb = ca * NEUTRAL_MAX_CAST / m, cb * NEUTRAL_MAX_CAST / m
        out.append((c, ca, cb))
    return np.array(out).reshape(-1, 3)


def neutralize(srgb, strength=1.0, passes=4):
    """Remove the colour grade: per lightness band, shift Lab a*/b* so the least-chromatic pixels
    (greys) become neutral (white balance and split toning alike), repeated until the residual
    cast is gone, then pull the near-neutral deepest blacks and brightest whites fully to neutral."""
    if strength <= 0:
        return srgb, {"strength": 0}
    lab = srgb_to_lab(srgb)
    L, a0, b0 = lab[..., 0], lab[..., 1], lab[..., 2]
    a, b = a0.copy(), b0.copy()
    total = {}
    for _ in range(passes):                                      # estimate (iteratively) ...
        cast = _band_cast(L[::2, ::2], a[::2, ::2], b[::2, ::2])
        if not len(cast) or np.abs(cast[:, 1:]).max() < 0.3:
            break
        a = a - np.interp(L, cast[:, 0], cast[:, 1])
        b = b - np.interp(L, cast[:, 0], cast[:, 2])
        for c, x, y in cast:
            px, py = total.get(int(c), (0.0, 0.0))
            total[int(c)] = (px + x, py + y)
    a, b = a0, b0                                                # ... then apply the capped total once
    if total:
        cs = np.array(sorted(total))
        tx = np.array([total[c][0] for c in cs]); ty = np.array([total[c][1] for c in cs])
        m = np.maximum(np.hypot(tx, ty) / NEUTRAL_MAX_CAST, 1.0)
        tx, ty = tx / m, ty / m
        total = {int(c): (float(x), float(y)) for c, x, y in zip(cs, tx, ty)}
        # the cast is measured on greys and taken off greys only: full at C* <= NEUTRAL_C, fading to
        # nothing at NEUTRAL_COLOUR_C, so skin, lips and coloured light keep their own hue
        wc = (strength * np.clip((NEUTRAL_COLOUR_C - np.hypot(a0, b0)) / (NEUTRAL_COLOUR_C - NEUTRAL_C), 0, 1)
              * (1 - _skin_weight(a0, b0)))
        a = a - wc * np.interp(L, cs, tx)
        b = b - wc * np.interp(L, cs, ty)
    C = np.hypot(a, b)
    keep = np.clip((L - 2) / 8, 0, 1) * np.clip((99.5 - L) / 4, 0, 1)        # 0 at black / white
    near_neutral = np.clip((2 * NEUTRAL_C - C) / NEUTRAL_C, 0, 1)
    k = 1 - strength * (1 - keep) * near_neutral
    out = lab_to_srgb(np.stack([L, a * k, b * k], axis=-1))
    info = {"strength": strength,
            "cast_removed_ab_by_L": [[c, round(strength * x, 2), round(strength * y, 2)] for c, (x, y) in sorted(total.items())]}
    return out, info


def neutrality(srgb):
    """Median a*/b* of the least-chromatic pixels in blacks (L<20), greys (20-80), whites (>80)."""
    lab = srgb_to_lab(srgb[::2, ::2])
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(a, b)
    res = {}
    for name, lo, hi in (("blacks", 0, 20), ("greys", 20, 80), ("whites", 80, 101)):
        sel = (L >= lo) & (L < hi)
        if sel.sum() < 200:
            continue
        low = sel & (C <= np.percentile(C[sel], 10))
        res[name] = [round(float(np.median(a[low])), 2), round(float(np.median(b[low])), 2)]
    return res


def dequantize(log, orig, t, sigma):
    """The LUT's highlight roll-off stretches 8-bit steps of the original into visible contours in
    the log. Smooth them where the original is bright, keeping only changes that stay within
    one 8-bit step of the original once put back through the LUT (invisible after the LUT)."""
    zone = np.clip((orig @ LUMA - 0.7) / 0.15, 0, 1)[..., None]
    if zone.max() == 0:
        return log
    out = log
    for s in (sigma * 2, sigma, sigma / 3):
        cand = out + zone * (gblur(out, s) - out)
        ok = (np.abs(apply_lut(t, cand) - orig) <= 1.0 / 255).all(axis=-1)
        out = np.where(ok[..., None], cand, out)
    return out


def crushed_mask(orig, sigma):
    """1 where the original is crushed to black (no recorded detail), feathered."""
    m = np.clip((0.06 - orig.max(axis=-1)) / 0.04, 0, 1)
    return np.clip(gblur(m, sigma), 0, 1)


def match_levels(seed, target, mask):
    """Seedream luma onto the target's luma through a monotone curve fitted inside the crushed zone,
    so the rebuilt texture gets the LogC4 amplitude and sits on the LogC4 black floor."""
    ys, yt = seed @ LUMA, target @ LUMA
    sel = mask > 0.5
    if sel.sum() < 64:
        return seed
    q = [1, 5, 25, 50, 75, 95, 99]
    xs, xt = np.percentile(ys[sel], q), np.percentile(yt[sel], q)
    # crushed zones are flat in the target: give the texture a gentle slope above the floor
    span = max(xs[-1] - xs[0], 1e-4)
    xt = np.maximum(xt, LOGC4_BLACK + 0.06 * (xs - xs[0]) / span)
    keep = np.concatenate([[True], np.diff(xs) > 1e-5])
    y1 = np.interp(ys, xs[keep], np.maximum.accumulate(xt[keep]))
    return seed + (y1 - ys)[..., None]


def calibrate(gen, target, sigma):
    """The generator's 'log' only looks flat; its numbers are not LogC4/AWG4. Map it onto the true
    LogC4 of this frame (target): a monotone luma curve by quantiles, then a root-polynomial colour
    fit learnt on blurred images (so texture differences do not bias it). The generator's own
    rendering and fine texture ride on top, now with LogC4 levels and AWG4 colour."""
    yg, yt = gen @ LUMA, target @ LUMA
    P = np.linspace(0.2, 99.8, 60)
    xs, xt = np.percentile(yg, P), np.percentile(yt, P)
    keep = np.concatenate([[True], np.diff(xs) > 1e-5])
    xs, xt = xs[keep], np.maximum.accumulate(xt[keep])
    g1 = gen + (np.interp(yg, xs, xt) - yg)[..., None]

    def feat(X):
        rp = lambda i, j: np.sqrt(np.clip(X[:, [i]] * X[:, [j]], 0, None))
        return np.concatenate([X, rp(0, 1), rp(0, 2), rp(1, 2), np.ones((len(X), 1))], axis=1)
    bg = gblur(g1, sigma)[::4, ::4].reshape(-1, 3)
    bt = gblur(target, sigma)[::4, ::4].reshape(-1, 3)
    W, *_ = np.linalg.lstsq(feat(bg), bt, rcond=None)
    out = (feat(g1.reshape(-1, 3)) @ W).reshape(g1.shape)
    # local tone/colour: the large-scale residual comes from the true LogC4 (exposure, zone casts,
    # neutral greys); the generator keeps everything finer than ~sigma/2 - its texture and rendering
    out = out + gblur(target - out, sigma / 2)
    return np.clip(out, LOGC4_BLACK - 0.02, 1.0)


# ---------------------------------------------------------------- warp mode: global curve + chroma warp
def _opp(X):
    Y = X @ LUMA
    return Y, X[..., 0] - Y, X[..., 2] - Y


def _from_opp(Y, C1, C2):
    R, B = C1 + Y, C2 + Y
    G = (Y - LUMA[0] * R - LUMA[2] * B) / LUMA[1]
    return np.stack([R, G, B], axis=-1)


def _warp_feat(C1, C2, Y):
    return np.stack([C1, C2, C1 * Y, C2 * Y, C1 * C1, C1 * C2, C2 * C2, np.ones_like(Y), Y, Y * Y], axis=-1)


def warp_fit(gen, target, step):
    """Fit ONE global transform gen -> target, like a grade in Resolve: a smooth monotone tone curve
    on luma and a smooth global chroma warp (chroma as a low-order function of chroma and luma).
    Fitted on blurred, subsampled aligned pixels; applied per pixel it has no spatial component,
    so it cannot create halos, blotches or noise."""
    g = gblur(gen, 1.5 * step)[::step, ::step].reshape(-1, 3)
    t = gblur(target, 1.5 * step)[::step, ::step].reshape(-1, 3)
    Yg, C1g, C2g = _opp(g)
    Yt, C1t, C2t = _opp(t)
    # tone curve: median target luma per generator-luma quantile bin, made monotone and smooth
    edges = np.unique(np.percentile(Yg, np.linspace(0, 100, 49)))
    idx = np.clip(np.searchsorted(edges, Yg) - 1, 0, len(edges) - 2)
    xs, ys = [], []
    for k in range(len(edges) - 1):
        sel = idx == k
        if sel.sum() >= 20:
            xs.append(np.median(Yg[sel])); ys.append(np.median(Yt[sel]))
    xs, ys = np.array(xs), np.maximum.accumulate(np.array(ys))
    if len(ys) >= 5:
        ys = np.convolve(np.pad(ys, 2, mode="edge"), np.ones(5) / 5, mode="valid")
        ys = np.maximum.accumulate(ys)
    keep = np.concatenate([[True], np.diff(xs) > 1e-5])
    xs, ys = xs[keep], ys[keep]
    # soft toe: shadows are never crushed onto the LogC4 floor - the generator's opened, rebuilt
    # shadow detail keeps its separation above the floor
    # the tones the true LogC4 would press onto the floor are spread over a narrow dark-grey band
    # [floor + TOE_OFFSET, floor + TOE_END] in the order of the generator's opened shadow detail;
    # everything above the band is untouched
    y_end = LOGC4_BLACK + TOE_END
    above = np.nonzero(ys >= y_end)[0]
    k = above[0] if len(above) else len(ys) - 1
    if k > 0:
        x0, x1 = xs[0], xs[k]
        lo_y = LOGC4_BLACK + TOE_OFFSET
        band = lo_y + (max(ys[k], y_end) - lo_y) * (xs[:k + 1] - x0) / max(x1 - x0, 1e-6)
        ys[:k + 1] = np.maximum(ys[:k + 1], band)
        ys = np.maximum.accumulate(ys)
    # chroma warp: robust (Huber-weighted) least squares
    Yn = np.interp(Yg, xs, ys)
    F = _warp_feat(C1g, C2g, Yn)
    T = np.stack([C1t, C2t], axis=-1)
    w = np.ones(len(F))
    for _ in range(4):
        W, *_ = np.linalg.lstsq(F * w[:, None], T * w[:, None], rcond=None)
        r = np.linalg.norm(F @ W - T, axis=1)
        w = np.sqrt(np.where(r < 0.02, 1.0, 0.02 / np.maximum(r, 1e-9)))
    cmax = float(np.percentile(np.hypot(C1t, C2t), 99.5)) * 1.2 + 1e-3
    return {"xs": xs, "ys": ys, "W": W, "cmax": cmax}


def warp_apply(gen, prm):
    Y, C1, C2 = _opp(gen)
    xs, ys = prm["xs"], prm["ys"]
    s_lo = (ys[1] - ys[0]) / max(xs[1] - xs[0], 1e-6) if len(xs) > 1 else 1.0
    s_hi = (ys[-1] - ys[-2]) / max(xs[-1] - xs[-2], 1e-6) if len(xs) > 1 else 1.0
    Yn = np.interp(Y, xs, ys)
    Yn = np.where(Y < xs[0], np.full_like(Y, ys[0]), Yn)
    Yn = np.where(Y > xs[-1], ys[-1] + (Y - xs[-1]) * max(s_hi, 0), Yn)
    C = _warp_feat(C1, C2, Yn) @ prm["W"]
    mag = np.hypot(C[..., 0], C[..., 1])
    C = C * np.minimum(1.0, prm["cmax"] / np.maximum(mag, 1e-9))[..., None]
    return np.clip(_from_opp(Yn, C[..., 0], C[..., 1]), LOGC4_BLACK - 0.02, 1.0)


def warp_score(log, ref, gen, orig, t, step):
    """How good a warped candidate is: tone/colour through the LUT vs the neutral reference
    (blurred), neutrality, and whether the generator kept the picture (mid-band structure)."""
    lo = log[::step, ::step]
    back = np.clip(apply_lut(t, gblur(log, step)[::step, ::step]), 0, 1)
    lab_ref = srgb_to_lab(gblur(ref, step)[::step, ::step])
    de = np.linalg.norm(srgb_to_lab(back) - lab_ref, axis=-1)
    de = de[lab_ref[..., 0] >= 15] if (lab_ref[..., 0] >= 15).any() else de   # shadows are meant to differ: they are opened
    lab = srgb_to_lab(np.clip(apply_lut(t, lo), 0, 1))
    # neutrality relative to the neutralised reference: greys must be as neutral as the reference
    # made them (casts are removed only up to NEUTRAL_MAX_CAST; coloured light is kept on purpose)
    lr = srgb_to_lab(ref[::step, ::step])
    cb, cr = _band_cast(lab[..., 0], lab[..., 1], lab[..., 2]), _band_cast(lr[..., 0], lr[..., 1], lr[..., 2])
    common = [c for c in cb[:, 0] if c in cr[:, 0]] if len(cb) and len(cr) else []
    neutral = max((float(np.hypot(*(cb[cb[:, 0] == c][0, 1:] - cr[cr[:, 0] == c][0, 1:]))) for c in common), default=0.0)
    yg, yo = gen @ LUMA, orig @ LUMA
    bp = lambda y: (gblur(y, 3) - gblur(y, 24))[::2, ::2].ravel()
    a, b = bp(yg), bp(yo)
    a, b = a - a.mean(), b - b.mean()
    structure = float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-12))
    crushed_gen = float((gblur(gen, 1)[::step, ::step].max(axis=-1) < 0.07).mean())
    crushed_log = float((lab[..., 0] < 4).mean())                 # visually pure black through the LUT
    res = {"mean_dE": round(float(de.mean()), 2), "p95_dE": round(float(np.percentile(de, 95)), 2),
           "neutral_worst_ab": round(neutral, 2), "structure": round(structure, 3),
           "crushed_in_generation": round(crushed_gen, 4), "crushed_in_log": round(crushed_log, 4)}
    res["score"] = round(res["mean_dE"] + 0.25 * res["p95_dE"] + 0.5 * neutral + 20 * (1 - structure)
                         + 60 * crushed_gen + 60 * crushed_log, 2)
    res["pass"] = res["mean_dE"] <= 4 and res["p95_dE"] <= 12 and neutral <= 2.0 and structure >= 0.9
    return res


def check_calibrated(log, ref, t, sigma):
    """For a calibrated generator log the fine texture is the generator's own, so the round trip is
    judged on blurred images (exposure, contrast, colour), plus neutrality through the LUT."""
    back = np.clip(apply_lut(t, log[::2, ::2]), 0, 1)
    bb, br = gblur(back, sigma / 2), gblur(ref[::2, ::2], sigma / 2)
    de = np.linalg.norm(srgb_to_lab(bb) - srgb_to_lab(br), axis=-1)
    lab = srgb_to_lab(back)
    cast = _band_cast(lab[..., 0], lab[..., 1], lab[..., 2])
    worst = float(np.abs(cast[:, 1:]).max()) if len(cast) else 0.0
    res = {"mode": "calibrated",
           "tone_colour_mean_dE": round(float(de.mean()), 2),
           "tone_colour_p95_dE": round(float(np.percentile(de, 95)), 2),
           "neutral_worst_ab": round(worst, 2),
           "limits": {"tone_colour_mean_dE": CAL_MEAN_DE, "tone_colour_p95_dE": CAL_P95_DE, "neutral_worst_ab": CAL_NEUTRAL_AB}}
    res["pass"] = (res["tone_colour_mean_dE"] <= CAL_MEAN_DE and res["tone_colour_p95_dE"] <= CAL_P95_DE
                   and (worst <= CAL_NEUTRAL_AB or not getattr(check, "require_neutral", True)))
    return res, back


def check(log, ref, t, mask=None):
    """Put the log back through the ARRI LUT (every 2nd pixel) and check:
    - round trip, where Seedream was not used: LUT(log) must equal the neutral reference (CIE76 ΔE);
    - rebuilt blacks, where Seedream's shadow texture was added: it must stay dark through the LUT;
    - neutrality: the greys, blacks and whites of LUT(log) must be neutral in every lightness band."""
    lo, rf = log[::2, ::2], ref[::2, ::2]
    back = np.clip(apply_lut(t, lo), 0, 1)
    lab_back = srgb_to_lab(back)
    de = np.linalg.norm(lab_back - srgb_to_lab(rf), axis=-1)
    m = np.zeros(de.shape) if mask is None else mask[::2, ::2]
    exact = de[m < 0.02] if (m < 0.02).any() else de
    rebuilt = (lab_back[..., 0] - srgb_to_lab(rf)[..., 0])[m >= 0.02]
    cast = _band_cast(lab_back[..., 0], lab_back[..., 1], lab_back[..., 2])
    lr = srgb_to_lab(rf)
    cref = _band_cast(lr[..., 0], lr[..., 1], lr[..., 2])
    common = [c for c in cast[:, 0] if len(cref) and c in cref[:, 0]] if len(cast) else []
    worst = max((float(np.hypot(*(cast[cast[:, 0] == c][0, 1:] - cref[cref[:, 0] == c][0, 1:]))) for c in common), default=0.0)
    res = {
        "round_trip_mean_dE": round(float(exact.mean()), 2),
        "round_trip_p99_dE": round(float(np.percentile(exact, 99)), 2),
        "round_trip_share_over_3dE": round(float((exact > 3).mean()), 4),
        "rebuilt_share": round(float((m >= 0.02).mean()), 4),
        "rebuilt_p99_lift_Lstar": round(float(np.percentile(rebuilt, 99)), 1) if rebuilt.size else None,
        "neutral_worst_ab": round(worst, 2),
        "neutral_by_L": [[int(c), round(float(x), 2), round(float(y), 2)] for c, x, y in cast],
        "limits": {"round_trip_mean_dE": CHECK_MEAN_DE, "round_trip_p99_dE": CHECK_DETAIL_P99_DE,
                   "round_trip_share_over_3dE": CHECK_DETAIL_SHARE_3DE, "rebuilt_p99_lift_Lstar": CHECK_REBUILT_L,
                   "neutral_worst_ab": CHECK_NEUTRAL_AB},
    }
    res["pass"] = (res["round_trip_mean_dE"] <= CHECK_MEAN_DE
                   and res["round_trip_p99_dE"] <= CHECK_DETAIL_P99_DE
                   and res["round_trip_share_over_3dE"] <= CHECK_DETAIL_SHARE_3DE
                   and (res["rebuilt_p99_lift_Lstar"] is None or res["rebuilt_p99_lift_Lstar"] <= CHECK_REBUILT_L)
                   and (worst <= CHECK_NEUTRAL_AB or not getattr(check, "require_neutral", True)))
    return res, back


def check_arri(log, ref, t):
    """ARRI-colour mode: colours are meant to be ARRI's, so the LUT result is judged on tonality
    (lightness follows the original), clipping, crushed blacks and neutral greys."""
    lo, rf = log[::2, ::2], ref[::2, ::2]
    back = np.clip(apply_lut(t, lo), 0, 1)
    lb, lr = srgb_to_lab(back), srgb_to_lab(rf)
    yd = ARRI_BLACK + (1 - ARRI_BLACK - ARRI_HEADROOM) * np.clip(rf @ LUMA, 0, 1)
    lt = srgb_to_lab(np.repeat(yd[..., None], 3, axis=-1))[..., 0]
    dl = np.abs(gblur(lb[..., 0], 2) - gblur(lt, 2))
    cb, cr = _band_cast(lb[..., 0], lb[..., 1], lb[..., 2]), _band_cast(lr[..., 0], lr[..., 1], lr[..., 2])
    common = [c for c in cb[:, 0] if len(cr) and c in cr[:, 0]] if len(cb) else []
    neutral = max((float(np.hypot(*(cb[cb[:, 0] == c][0, 1:] - cr[cr[:, 0] == c][0, 1:]))) for c in common), default=0.0)
    res = {"mode": "arri colour",
           "tone_mean_dL": round(float(dl.mean()), 2), "tone_p95_dL": round(float(np.percentile(dl, 95)), 2),
           "clipped_share": round(float((back.max(axis=-1) >= 0.998).mean()), 4),
           "black_share": round(float((lb[..., 0] < CHECK_BLACK_L).mean()), 4),
           "neutral_worst_ab": round(neutral, 2)}
    # saturation through the LUT against the original, overall and on skin tones (CIELAB hue 25-70)
    cb_, cr_ = np.hypot(lb[..., 1], lb[..., 2]), np.hypot(lr[..., 1], lr[..., 2])
    col = (cr_ > 12) & (lr[..., 0] > 15) & (lr[..., 0] < 90)
    hr = np.degrees(np.arctan2(lr[..., 2], lr[..., 1])) % 360
    skin = col & (hr > 25) & (hr < 70) & (lr[..., 0] > 25) & (cr_ < 40)
    dh = (np.degrees(np.arctan2(lb[..., 2], lb[..., 1])) - hr + 180) % 360 - 180
    res["saturation"] = round(float(np.median(cb_[col] / cr_[col])), 3) if col.sum() > 500 else 1.0
    res["skin_saturation"] = round(float(np.median(cb_[skin] / cr_[skin])), 3) if skin.sum() > 500 else None
    res["skin_hue_shift"] = round(float(np.median(dh[skin])), 1) if skin.sum() > 500 else None
    sat_ok = (abs(res["saturation"] - 1) <= CHECK_SAT and (res["skin_saturation"] is None or
              (abs(res["skin_saturation"] - 1) <= CHECK_SAT and abs(res["skin_hue_shift"]) <= CHECK_SKIN_HUE)))
    tone_ok = (res["tone_mean_dL"] <= 3 and res["tone_p95_dL"] <= 8) or not CHECK_TONE
    res["pass"] = (tone_ok and res["clipped_share"] <= 0.003
                   and res["black_share"] <= 0.03 and neutral <= 3.0 and sat_ok)
    return res, back


def preview(path, orig, back, log, height=600):
    """orig | LUT(log) | log, side by side (all three already the same size)."""
    step = max(1, int(round(orig.shape[0] / height)))
    strip = np.concatenate([orig[::step, ::step], back[::step, ::step], log[::step, ::step]], axis=1)
    save(np.clip(strip, 0, 1), path, quality=88)


def _label(text, width):
    """A white caption bar with bold text, rendered by macOS Quick Look from an SVG."""
    hgt = max(40, int(width * 0.045))
    with tempfile.TemporaryDirectory() as td:
        svg = os.path.join(td, "l.svg")
        open(svg, "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="45">'
                             '<rect width="1000" height="45" fill="#ffffff"/><text x="14" y="32" font-family="Arial" '
                             f'font-weight="bold" font-size="28" fill="#111">{text}</text></svg>')
        subprocess.run(["qlmanage", "-t", "-s", str(width), "-o", td, svg], capture_output=True)
        png = svg + ".png"
        if not os.path.isfile(png):
            return np.ones((hgt, width, 3))
        return read_srgb(png).astype(np.float64)[:hgt, :width]


def column_sheet(orig, log, t, path):
    """original / log / log through the ARRI LUT (Rec.709), stacked with captions."""
    w = orig.shape[1]
    rec709 = np.clip(apply_lut(t, log), 0, 1)
    gap = np.ones((12, w, 3))
    parts = [_label("ОРИГИНАЛ", w), orig, gap, _label("ЛОГ — ARRI LogC4 / AWG4", w), log, gap,
             _label("ЛОГ → REC.709 через ARRI LUT", w), rec709]
    sheet = np.concatenate(parts, axis=0)
    # the preview is 8-bit: a flat log has only ~100 code values across a whole wall, so without dither
    # the JPEG shows bands that are not in the 16-bit log; triangular dither of +-1 code hides them
    rng = np.random.default_rng(0)
    sheet = sheet + (rng.random(sheet.shape) - rng.random(sheet.shape)) / 255.0
    save(np.clip(sheet, 0, 1), path, quality=95)


def measure(rgb):
    y = rgb @ LUMA
    p = np.percentile(y, [0.5, 50, 99.5])
    cb, cr = (rgb[..., 2] - y) / 1.8556, (rgb[..., 0] - y) / 1.5748
    pt = lambda v: {"code10": int(round(v * 1023)), "ire": round((v * 1023 - 64) / 876 * 100, 1)}
    return {"black_p0.5": pt(p[0]), "median": pt(p[1]), "white_p99.5": pt(p[2]),
            "mean_chroma": round(float(np.hypot(cb, cr).mean()), 4)}


# ---------------------------------------------------------------- commands
def nearest_aspect(h, w):  # kept for compatibility
    ratio = lambda a: int(a.split(":")[0]) / int(a.split(":")[1])
    return min(SEEDREAM_ASPECTS, key=lambda a: abs(math.log((w / h) / ratio(a))))


IDEOGRAM_ASPECTS = ["1:1", "1:2", "2:1", "2:3", "3:2", "4:5", "5:4", "9:16", "16:9", "5:8", "8:5", "3:4",
                    "4:3", "9:22", "22:9", "9:23", "23:9", "3:8", "8:3", "5:12", "12:5", "1:3", "3:1"]
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tif", ".tiff", ".bmp", ".avif")


def _nearest(h, w, options):
    ratio = lambda a: int(a.split(":")[0]) / int(a.split(":")[1])
    return min(options, key=lambda a: abs(math.log((w / h) / ratio(a))))


def _expand(paths):
    out = []
    for p in paths:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            out += sorted(os.path.join(p, f) for f in os.listdir(p)
                          if f.lower().endswith(IMAGE_EXT) and not f.startswith("."))
        else:
            out.append(p)
    return out


def cmd_prep(a):
    """One or more images and/or folders -> upload JPEGs + aspect ratios for both generators (JSON list)."""
    out_dir = a.out_dir or tempfile.mkdtemp(prefix="genlog_")
    os.makedirs(out_dir, exist_ok=True)
    items = []
    for i, path in enumerate(_expand(a.images)):
        try:
            src = _real(path)
            h, w = image_size(src)
        except SystemExit as e:
            items.append({"original": path, "error": str(e)})
            continue
        up = os.path.join(out_dir, f"{i:03d}_{os.path.splitext(os.path.basename(src))[0]}_upload.jpg")
        _sips("-s", "format", "jpeg", "-s", "formatOptions", "95", src, "--out", up)
        try:
            _sips("--matchTo", SRGB_ICC, up, "--out", up)
        except SystemExit:
            pass
        if max(h, w) > 4096:
            _sips("-Z", "4096", up, "--out", up)
        items.append({"original": src, "upload": up, "upload_name": os.path.basename(up), "width": w, "height": h,
                      "seedream_aspect": _nearest(h, w, SEEDREAM_ASPECTS), "ideogram_aspect": _nearest(h, w, IDEOGRAM_ASPECTS)})
    print(json.dumps(items, ensure_ascii=False, indent=1))


def _working_size(h, w, max_size):
    if max_size and max(h, w) > max_size:
        k = max_size / max(h, w)
        return round(h * k), round(w * k)
    return h, w


def _deliver(a, log, ref, orig, t, extra, mask=None, calibrated_sigma=None):
    check.require_neutral = a.neutral > 0
    if getattr(a, "color", "original") == "arri":
        res, back = check_arri(log, ref, t)
    elif calibrated_sigma:
        res, back = check_calibrated(log, ref, t, calibrated_sigma)
    else:
        res, back = check(log, ref, t, mask)
    prev = a.preview or os.path.join(tempfile.gettempdir(), os.path.splitext(os.path.basename(a.original))[0] + "_lutcheck.jpg")
    preview(prev, orig[::2, ::2], back, log[::2, ::2])
    report = {"check": res, "check_preview": prev, "log": measure(log), "original_neutrality": neutrality(orig), **extra}
    if not res["pass"] and not a.force:
        report["saved"] = None
        report["error"] = "LUT check failed (round trip or neutrality through the ARRI LUT). Not saved."
        print(json.dumps(report, ensure_ascii=False, indent=1))
        sys.exit(2)
    path = out_path_for(a.original, a.format, a.out_dir)
    save(log, path)
    report["saved"] = path
    print(json.dumps(report, ensure_ascii=False, indent=1))


def cmd_fix(a):
    lut_path = find_lut(a.lut)
    t = load_cube(lut_path)
    h, w = _working_size(*image_size(a.original), a.max_size)
    orig = read_srgb(a.original, size=(h, w)).astype(np.float64)
    ref, ninfo = neutralize(orig, a.neutral)

    def load_gen(p):
        sh, sw = image_size(p)
        crop = (sh, round(sh * w / h)) if sw / sh > w / h else (round(sw * h / w), sw)
        return read_srgb(p, crop=crop, size=(h, w)).astype(np.float64)

    if a.color == "arri":
        # crushed blacks hold no real colour, and an ALEXA's deepest shadows are nearly neutral: a
        # saturated near-black would render darker than the floor even after the shadow fill lifts it
        cm = crushed_mask(orig, max(h, w) * 0.004)[..., None]
        ref_enc = ref + CRUSHED_DESAT * cm * ((ref @ LUMA)[..., None] - ref)
        global CHECK_SKIN_HUE, CHECK_SAT, CHECK_TONE
        if a.scene == "arri":                                     # full ARRI look: contrast, colour, skin
            target = smooth_steps(to_logc4_arri_look(ref_enc, t), t, max(h, w) * 0.002)
            CHECK_SAT, CHECK_SKIN_HUE, CHECK_TONE = 1.0, 30.0, False  # deviating from the original is the intent
            global CHECK_BLACK_L
            CHECK_BLACK_L = 2.0
        elif a.scene == "camera":                                 # ARRI's own colour from the scene
            target = smooth_steps(to_logc4_arri_camera(ref_enc, t), t, max(h, w) * 0.002)
            CHECK_SAT, CHECK_SKIN_HUE = 1.0, 15.0                 # ARRI's saturation and hues are the intent
        else:
            target = smooth_steps(to_logc4_arri(ref_enc, t, skin_hue=a.skin_hue), t, max(h, w) * 0.002)
            if a.skin_hue == "arri":                              # ARRI's own warmer skin is intended here
                CHECK_SKIN_HUE = 6.0
    else:
        target = to_logc4(ref, t)
    if a.mode == "warp":
        step = max(1, round(max(h, w) / 512))
        cands = []
        for p in a.generated:
            gen = load_gen(p)
            log = warp_apply(gen, warp_fit(gen, target, step))
            sc = warp_score(log, ref, gen, orig, t, step)
            cands.append((sc["score"], p, log, sc))
        cands.sort(key=lambda c: c[0])
        _, best_path, log, sc = cands[0]
        check.require_neutral = a.neutral > 0
        res, back = sc, np.clip(apply_lut(t, log[::2, ::2]), 0, 1)
        prev = a.preview or os.path.join(tempfile.gettempdir(), os.path.splitext(os.path.basename(a.original))[0] + "_lutcheck.jpg")
        preview(prev, orig[::2, ::2], back, log[::2, ::2])
        path = out_path_for(a.original, a.format, a.out_dir)
        save(log, path)
        column = os.path.splitext(path)[0] + "_column.jpg"
        column_sheet(orig, log, t, column)
        print(json.dumps({"saved": path, "column": column, "mode": "warp", "chosen": best_path, "check": res, "check_preview": prev,
                          "candidates": [{"file": c[1], **c[3]} for c in cands], "log": measure(log)},
                         ensure_ascii=False, indent=1))
        return
    # original mode (default): every pixel the original recorded comes from the original through the
    # exact inverse ARRI LUT (soft, no posterisation, no generator noise); only where the original is
    # crushed to black is the generator's opened shadow laid into a narrow dark band above the floor
    if a.color != "arri":
        target = dequantize(target, ref, t, max(h, w) * 0.002)
    sigma = max(h, w) * 0.004
    mask = crushed_mask(orig, sigma)                              # crushed is a property of the original
    core = mask > 0.5
    yo = orig @ LUMA
    bp = lambda y: (gblur(y, 3) - gblur(y, 24))[::2, ::2].ravel()
    bo = bp(yo); bo = bo - bo.mean()
    cands = []
    for p in a.generated:
        gen = load_gen(p)
        bg = bp(gen @ LUMA); bg = bg - bg.mean()
        structure = float((bg * bo).sum() / np.sqrt((bg * bg).sum() * (bo * bo).sum() + 1e-12))
        yg = gen @ LUMA
        detail = float((yg - gblur(yg, 2))[core].std() * 255) if core.any() else 0.0
        cands.append((20 * (1 - structure) - 0.5 * min(detail, 4.0), p, gen, structure, detail))
    cands.sort(key=lambda c: c[0])
    _, best_path, gen, structure, detail = cands[0]
    log = target
    if core.any():
        yg = gblur(gen @ LUMA, 0.7)
        lo, hi = np.percentile(yg[core], [1, 99])
        norm = np.clip((yg - lo) / max(hi - lo, 1e-4), 0, 1)
        black_lvl = ARRI_LOOK_FLOOR if (a.color == "arri" and a.scene == "arri") else ARRI_BLACK
        floor = float(_neutral_inverse(t)(np.array([black_lvl]))[0]) if a.color == "arri" else LOGC4_BLACK
        # all of Seedream's opened-shadow information goes in: its luma, normalised inside the crushed
        # zone, is laid into a band just above the black floor of the current mode. The band's height is
        # capped by the brightness of the crushed area's own rim (spread inward), so the texture is
        # compressed, never clipped, and a crushed area (a vignette, an empty corner) never comes out
        # brighter than what surrounds it.
        yt = target @ LUMA
        lo_fill = floor + SHADOW_MIN
        rimw = ((orig.max(axis=-1) > 0.06) & (orig.max(axis=-1) < 0.30)).astype(np.float64)
        cap = np.full(yt.shape, np.nan)
        for sc in (sigma * 6, sigma * 24, sigma * 96):
            den = gblur(rimw, sc)
            est = gblur(yt * rimw, sc) / np.maximum(den, 1e-9)
            cap = np.where(np.isnan(cap) & (den > 0.02), est, cap)
        cap = np.where(np.isnan(cap), lo_fill + SHADOW_BAND, cap)
        room = np.clip(cap - lo_fill, SHADOW_BAND * 0.25, SHADOW_BAND)
        band = lo_fill + room * norm
        lift = np.maximum(band - yt, 0) * mask                    # never darker than the original
        # the lift takes the colour of the frame's darkest recorded tones (red-black in a red room),
        # not a neutral grey: one global tint, luminance-preserving
        edge = (orig.max(axis=-1) > 0.06) & (orig.max(axis=-1) < 0.18)
        tint = np.ones(3)
        if edge.sum() > 500:
            dark = np.median(target[edge], axis=0) - floor
            if (dark > 0).all():
                tint = dark / max(float(dark @ LUMA), 1e-6)
                tint = 1 + SHADOW_TINT * (tint - 1)
        log = np.clip(target + lift[..., None] * tint, 0, 1)
    res_extra = {"lut": lut_path, "neutralize": ninfo, "mode": "original", "chosen": best_path,
                 "candidates": [{"file": c[1], "structure": round(c[3], 3), "shadow_detail": round(c[4], 2)} for c in cands],
                 "crushed_share": round(float(core.mean()), 4)}
    path_before = out_path_for(a.original, a.format, a.out_dir)
    _deliver(a, log, ref, orig, t, res_extra, mask)
    if os.path.isfile(path_before):
        column_sheet(orig, log, t, os.path.splitext(path_before)[0] + "_column.jpg")


def cmd_math(a):
    lut_path = find_lut(a.lut)
    t = load_cube(lut_path)
    h, w = _working_size(*image_size(a.original), a.max_size)
    orig = read_srgb(a.original, size=(h, w)).astype(np.float64)
    ref, ninfo = neutralize(orig, a.neutral)
    log = dequantize(to_logc4(ref, t), ref, t, max(ref.shape[:2]) * 0.002)
    _deliver(a, log, ref, orig, t, {"lut": lut_path, "neutralize": ninfo}, crushed_mask(ref, max(h, w) * 0.004))


def cmd_check(a):
    t = load_cube(find_lut(a.lut))
    log = read_srgb(a.log).astype(np.float64)
    orig = read_srgb(a.original, size=log.shape[:2]).astype(np.float64)
    res, back = check(log, orig, t, crushed_mask(orig, max(log.shape[:2]) * 0.004))
    prev = a.preview or os.path.join(tempfile.gettempdir(), "genlog_lutcheck.jpg")
    preview(prev, orig[::2, ::2], back, log[::2, ::2])
    print(json.dumps({"check": res, "check_preview": prev}, indent=1))


def cmd_measure(a):
    print(json.dumps(measure(read_srgb(a.image).astype(np.float64)), indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep"); p.add_argument("images", nargs="+"); p.add_argument("--out-dir"); p.set_defaults(f=cmd_prep)
    for name, fn in (("fix", cmd_fix), ("math", cmd_math)):
        p = sub.add_parser(name)
        p.add_argument("original")
        if name == "fix":
            p.add_argument("generated", nargs="+", help="one or more generator outputs for this original; the best is used")
            p.add_argument("--color", choices=["arri", "original"], default="arri",
                           help="arri (default): camera-style encode, the ARRI LUT renders ARRI colour; original: exact inverse LUT, the LUT gives back the original's colours")
            p.add_argument("--mode", choices=["original", "warp"], default="original",
                           help="original (default): log from the original via the inverse ARRI LUT, generator only opens crushed blacks; warp: the generator's own pixels through a global curve + chroma warp")
            p.add_argument("--scene", choices=["arri", "display", "camera"], default="arri",
                           help="arri (default): full ARRI look - the original read as a Rec.709 camera picture, ARRI's own contrast, saturation, hues and skin through the LUT; display: ARRI hues with saturation and tonality matched to the original; camera: undo a camera tone curve per channel for pure ARRI rendering (calmer, loses depth on saturated light)")
            p.add_argument("--skin-hue", choices=["original", "arri"], default="arri",
                           help="arri (default): ARRI's own skin rendering (slightly warmer); original: skin keeps the original's exact hue through the LUT")
            p.add_argument("--shadow-detail", type=float, default=1.0, help="strength of Seedream's rebuilt shadow texture (0 = none)")
        p.add_argument("--neutral", type=float, default=1.0, help="remove the colour grade: 1 = fully neutral greys/blacks/whites (default), 0 = keep the original's colour")
        p.add_argument("--format", choices=["png", "tif"], default="png", help="lossless 16-bit output: png (default) or tif")
        p.add_argument("--max-size", type=int, default=0, help="cap on the long side; 0 (default) = the original's full resolution")
        p.add_argument("--out-dir", default=OUT_DIR)
        p.add_argument("--lut", help="path to " + LUT_NAME)
        p.add_argument("--preview", help="where to write the orig | LUT(log) | log check strip")
        p.add_argument("--force", action="store_true", help="save even if the LUT check fails")
        p.set_defaults(f=fn)
    p = sub.add_parser("check"); p.add_argument("log"); p.add_argument("original"); p.add_argument("--lut"); p.add_argument("--preview"); p.set_defaults(f=cmd_check)
    p = sub.add_parser("measure"); p.add_argument("image"); p.set_defaults(f=cmd_measure)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
