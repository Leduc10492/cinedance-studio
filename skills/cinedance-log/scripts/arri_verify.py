#!/usr/bin/env python3
"""Verify GENLOG's ARRI maths against the official ARRI LogC4 specification (2023-05) and render
the ARRI look of a ColorChecker through the official LogC4 -> Rec.709 LUT.

  arri_verify.py [--chart out.png]     exits 1 if any check fails
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arrilog as A

# ---- official values, ARRI LogC4 Specification, sections 4.1-4.3 and Appendix B
SPEC_M_XYZ = np.array([[0.7048583204, 0.1297602952, 0.1158373115],
                       [0.2545241764, 0.7814777327, -0.0360019091],
                       [0.0000000000, 0.0000000000, 1.0890577508]])
SPEC_REFERENCE = [(0.0, 0.0929), (0.18, 0.2784)]            # relative scene linear -> LogC4 (Appendix B)
SPEC_DECODE_ZERO = -0.0181                                   # LogC4 0.0 -> linear (via AP0 row sums ~ 1)
SPEC_HW_MAX = 469.80                                         # LogC4 1.0 -> linear

# ColorChecker 24 (X-Rite, sRGB D65, 8-bit), row by row
CHECKER = [(115, 82, 68), (194, 150, 130), (98, 122, 157), (87, 108, 67), (133, 128, 177), (103, 189, 170),
           (214, 126, 44), (80, 91, 166), (193, 90, 99), (94, 60, 108), (157, 188, 64), (224, 163, 46),
           (56, 61, 150), (70, 148, 73), (175, 54, 60), (231, 199, 31), (187, 86, 149), (8, 133, 161),
           (243, 243, 242), (200, 200, 200), (160, 160, 160), (122, 122, 121), (85, 85, 85), (52, 52, 52)]
NAMES = ["dark skin", "light skin", "blue sky", "foliage", "blue flower", "bluish green", "orange",
         "purplish blue", "moderate red", "purple", "yellow green", "orange yellow", "blue", "green", "red",
         "yellow", "magenta", "cyan", "white", "neutral 8", "neutral 6.5", "neutral 5", "neutral 3.5", "black"]


def check(name, ok, detail):
    print(f"[{'OK ' if ok else 'FAIL'}] {name}: {detail}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chart", help="write the ColorChecker: input sRGB | ARRI render through the official LUT")
    a = ap.parse_args()
    ok = True
    for lin, code in SPEC_REFERENCE:
        v = float(A.logc4_encode(lin))
        ok &= check(f"LogC4 encode {lin}", abs(v - code) < 5e-5, f"{v:.5f} (spec {code})")
    ok &= check("LogC4 decode 0.0", abs(float(A.logc4_decode(0.0)) - SPEC_DECODE_ZERO) < 5e-4,
                f"{float(A.logc4_decode(0.0)):.4f} (spec {SPEC_DECODE_ZERO})")
    ok &= check("LogC4 decode 1.0", abs(float(A.logc4_decode(1.0)) - SPEC_HW_MAX) < 0.01,
                f"{float(A.logc4_decode(1.0)):.2f} (spec {SPEC_HW_MAX})")
    x = np.linspace(0.0, 50.0, 2001)
    ok &= check("LogC4 round trip", np.abs(A.logc4_decode(A.logc4_encode(x)) - x).max() < 1e-9, "decode(encode(x)) == x")
    M = A._rgb_to_xyz(A.AWG4)
    ok &= check("AWG4 -> XYZ matrix", np.abs(M - SPEC_M_XYZ).max() < 1e-9, f"max diff {np.abs(M - SPEC_M_XYZ).max():.1e} vs spec 4.3.1")
    ok &= check("AWG4 white = D65", np.allclose(np.ones(3) @ A.M_709_TO_AWG4.T, 1.0, atol=1e-9), "Rec.709 white -> AWG4 (1,1,1)")

    t = A.load_cube(A.find_lut())
    greys = np.repeat(np.linspace(0.1, 0.8, 15)[:, None], 3, axis=1)
    out = A.apply_lut(t, greys)
    lab = A.srgb_to_lab(np.clip(out, 0, 1))
    ok &= check("ARRI LUT keeps greys neutral", np.hypot(lab[:, 1], lab[:, 2]).max() < 1.5,
                f"max chroma {np.hypot(lab[:, 1], lab[:, 2]).max():.2f} on 15 LogC4 greys")

    # ColorChecker as an ALEXA sees it: linear light, exposed so neutral 5 sits at 18% grey,
    # into AWG4, LogC4-coded, rendered by ARRI's own LUT
    rgb = np.array(CHECKER) / 255.0
    lin = A.srgb_to_linear(rgb)
    k = 0.18 / (lin[21] @ A.LUMA)
    log = A.logc4_encode(np.maximum((lin * k) @ A.M_709_TO_AWG4.T, 0))
    arri = np.clip(A.apply_lut(t, log), 0, 1)
    li, la = A.srgb_to_lab(rgb), A.srgb_to_lab(arri)
    print("\nColorChecker through ARRI (L*, C*, hue°)   input  ->  ARRI")
    for i, n in enumerate(NAMES):
        ci, ca = np.hypot(*li[i, 1:]), np.hypot(*la[i, 1:])
        hi, ha = np.degrees(np.arctan2(li[i, 2], li[i, 1])) % 360, np.degrees(np.arctan2(la[i, 2], la[i, 1])) % 360
        print(f"  {n:14s} {li[i,0]:5.1f} {ci:5.1f} {hi:5.0f}   ->  {la[i,0]:5.1f} {ca:5.1f} {ha:5.0f}")
    # GENLOG's own encode (display-referred original -> saturation-matched ALEXA log): through the
    # LUT every patch must keep its own chroma, and the two skin patches their hue
    enc = np.clip(A.apply_lut(t, A.to_logc4_arri(rgb, t)), 0, 1)
    le = A.srgb_to_lab(enc)
    ci, ce = np.hypot(li[:, 1], li[:, 2]), np.hypot(le[:, 1], le[:, 2])
    col = ci > 12
    ratio = ce[col] / ci[col]
    hue = lambda lab, i: np.degrees(np.arctan2(lab[i, 2], lab[i, 1]))
    skin_dh = [abs((hue(le, i) - hue(li, i) + 180) % 360 - 180) for i in (0, 1)]
    ok &= check("GENLOG encode keeps saturation through the LUT", np.abs(ratio - 1).max() < 0.07,
                f"chroma ratio {ratio.min():.3f}..{ratio.max():.3f} on {col.sum()} coloured patches")
    ok &= check("GENLOG encode keeps skin hue", max(skin_dh) < 1.5, f"dark/light skin hue error {skin_dh[0]:.2f}, {skin_dh[1]:.2f} deg")
    # full-ARRI mode (default): skin patches keep their hue as ARRI's own rendering does (within 2.5 deg)
    lk = A.srgb_to_lab(np.clip(A.apply_lut(t, A.to_logc4_arri_look(rgb, t)), 0, 1))
    look_dh = [abs((hue(lk, i) - hue(li, i) + 180) % 360 - 180) for i in (0, 1)]
    ok &= check("full-ARRI encode keeps skin hue", max(look_dh) < 2.5, f"dark/light skin hue error {look_dh[0]:.2f}, {look_dh[1]:.2f} deg")
    if a.chart:
        cell, gap = 120, 10
        img = np.ones((4 * (cell + gap) + gap, 2 * (6 * (cell + gap)) + 3 * gap, 3))
        for i in range(24):
            r, c = divmod(i, 6)
            y, x0 = gap + r * (cell + gap), gap + c * (cell + gap)
            img[y:y + cell, x0:x0 + cell // 2] = rgb[i]
            img[y:y + cell, x0 + cell // 2:x0 + cell] = arri[i]
            x1 = 6 * (cell + gap) + 2 * gap + c * (cell + gap)
            img[y:y + cell, x1:x1 + cell] = arri[i]
        A.write_png16(a.chart, img)
        print(f"\nchart: {a.chart}  (left block: each patch half input / half ARRI; right block: ARRI render)")
    print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
