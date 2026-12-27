#!/usr/bin/env python3
"""Long-take tools: join two overlapping clips into one continuous shot.

The method is Higgsfield's long-take recipe: the second clip replays the last
seconds of the first (given as its video reference and start image); these tools
find the one second where the two line up best, measure how far the replay is
scaled and shifted, correct it once, and blend across that second.

usage:
  python3 lt_tools.py cut      CLIP1 --from 25 --to 29 --out DIR      # the overlap segment + its first frame
  python3 lt_tools.py measure  CLIP1 CLIP2 --start 25 --len 4 [--json OUT]
  python3 lt_tools.py assemble CLIP1 CLIP2 --start 25 --at 26.5 --blend 1 --scale S --dx DX --dy DY --out FILM
  python3 lt_tools.py verify   FILM --at 26.5 [--blend 1]

`measure` prints the best second and the correction; pass its numbers to `assemble`
(or `--json` and `assemble --from-json`). Needs ffmpeg/ffprobe, Python 3.9+, numpy and
opencv-python (pip install --break-system-packages opencv-python-headless numpy).
"""
import json
import os
import subprocess
import sys
import tempfile


def need_cv():
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        print("E  需要 numpy 和 opencv：pip install opencv-python-headless numpy")
        sys.exit(1)


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stderr[-2000:])
        sys.exit(p.returncode)
    return p.stdout


def probe(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height,r_frame_rate:format=duration", "-of", "json", path])
    d = json.loads(out)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    has_audio = bool(json.loads(run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                     "stream=index", "-of", "json", path])).get("streams"))
    return {"w": st["width"], "h": st["height"], "fps": float(num) / float(den),
            "dur": float(d["format"]["duration"]), "audio": has_audio}


def frames(path, start, length, fps=12, width=480):
    """Grayscale frames from start for length seconds, resized to width."""
    import cv2
    import numpy as np
    info = probe(path)
    h = int(round(info["h"] * width / info["w"] / 2) * 2)
    with tempfile.TemporaryDirectory() as td:
        run(["ffmpeg", "-v", "error", "-ss", f"{start}", "-t", f"{length}", "-i", path,
             "-vf", f"fps={fps},scale={width}:{h},format=gray", os.path.join(td, "f%05d.png")])
        names = sorted(os.listdir(td))
        out = [cv2.imread(os.path.join(td, n), cv2.IMREAD_GRAYSCALE) for n in names]
    return [np.asarray(f, dtype=np.float32) for f in out], width / info["w"]


def cmd_cut(clip, a, b, outdir):
    os.makedirs(outdir, exist_ok=True)
    seg = os.path.join(outdir, "overlap.mp4")
    img = os.path.join(outdir, "overlap_first.png")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a}", "-t", f"{b - a}", "-i", clip, "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "16", "-c:a", "aac", seg])
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a}", "-i", clip, "-frames:v", "1", img])
    need_cv()
    import numpy as np
    fr, _ = frames(clip, a, b - a, fps=12, width=320)
    diffs = [float(np.mean(np.abs(x - y))) for x, y in zip(fr, fr[1:])]
    if diffs:
        med = float(np.median(diffs))
        cuts = [round(a + (i + 1) / 12, 2) for i, d in enumerate(diffs) if d > max(25.0, 6 * med)]
        still = med < 0.6
        if cuts:
            print(f"W  这段里像有剪切点：{cuts} 秒。换一个没有剪切的 4 秒，或换一条 take")
        if still:
            print("W  这段画面几乎不动：模型很难对准，换一段有运动的 4 秒")
    print(f"OK  {seg}（视频参考）  {img}（起始图）")
    print("下一段的提示词：先原样重演这 4 秒（同样的人、位置、动作、机位），再接着往下演。")
    return 0


def estimate(fa, fb):
    """Similarity transform taking B onto A: scale, dx, dy in B's pixels (ORB + RANSAC)."""
    import cv2
    import numpy as np
    orb = cv2.ORB_create(1500)
    ka, da = orb.detectAndCompute(fa.astype(np.uint8), None)
    kb, db = orb.detectAndCompute(fb.astype(np.uint8), None)
    if da is None or db is None or len(ka) < 12 or len(kb) < 12:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(db, da)
    if len(m) < 12:
        return None
    pb = np.float32([kb[x.queryIdx].pt for x in m])
    pa = np.float32([ka[x.trainIdx].pt for x in m])
    M, inl = cv2.estimateAffinePartial2D(pb, pa, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M is None or inl is None or inl.sum() < 10:
        return None
    s = float(np.hypot(M[0, 0], M[1, 0]))
    h, w = fb.shape
    # express as scale about the centre plus a shift
    cx, cy = w / 2, h / 2
    tx = M[0, 2] - (cx - s * cx)
    ty = M[1, 2] - (cy - s * cy)
    return s, float(tx), float(ty)


def warp(fb, s, tx, ty):
    import cv2
    import numpy as np
    h, w = fb.shape
    cx, cy = w / 2, h / 2
    M = np.float32([[s, 0, cx - s * cx + tx], [0, s, cy - s * cy + ty]])
    return cv2.warpAffine(fb, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def cmd_measure(c1, c2, start, length, jpath):
    need_cv()
    import numpy as np
    fps = 12
    A, k = frames(c1, start, length, fps=fps)
    B, _ = frames(c2, 0, length, fps=fps)
    n = min(len(A), len(B))
    if n < fps * 2:
        print("E  重叠段太短：至少 2 秒")
        return 1
    # timing offset: clip2 may run a few frames early or late
    best = None
    for off in range(-6, 7):
        errs = []
        for i in range(n):
            j = i + off
            if 0 <= j < len(B):
                errs.append(float(np.mean(np.abs(A[i] - B[j]))))
        if len(errs) > n * 0.7:
            e = float(np.mean(errs))
            if best is None or e < best[1]:
                best = (off, e)
    diag_off = best[0]
    off = 0                         # native timestamps: never shift time just to improve the match
    if abs(diag_off) > 1:
        print(f"W  第二段的重演和第一段差了约 {diag_off / fps:+.2f} 秒（{diag_off} 帧）：节奏变了的重演不要硬接，换一条 take，或当作另一个剪辑点处理")
    # transform from the middle of the overlap
    ests = []
    for i in range(n // 4, 3 * n // 4, max(1, n // 12)):
        j = i + off
        if 0 <= j < len(B):
            r = estimate(A[i], B[j])
            if r:
                ests.append(r)
    if ests:
        s = float(np.median([e[0] for e in ests]))
        tx = float(np.median([e[1] for e in ests]))
        ty = float(np.median([e[2] for e in ests]))
    else:
        s, tx, ty = 1.0, 0.0, 0.0
        print("W  没找到足够的特征点来测缩放和位移：按不校正处理")
    # error per one-second window after correction
    win = fps
    scores = []
    last = max(0, n - win - fps // 2)          # keep half a second of clip 1 after the blend
    for i0 in range(0, last + 1, max(1, fps // 4)):
        e = []
        for i in range(i0, i0 + win):
            j = i + off
            if 0 <= j < len(B):
                e.append(float(np.mean(np.abs(A[i] - warp(B[j], s, tx, ty)))))
        if e:
            scores.append((i0 / fps, float(np.mean(e))))
    t0, err = min(scores, key=lambda x: x[1])
    raw = []
    for i in range(int(t0 * fps), int(t0 * fps) + win):
        j = i + off
        if 0 <= j < len(B):
            raw.append(float(np.mean(np.abs(A[i] - B[j]))))
    full_w = probe(c2)["w"]
    res = {
        "start": start,
        "at": round(start + t0, 3),
        "blend": 1.0,
        "clip2_offset_s": 0.0,
        "timing_drift_s": round(diag_off / fps, 3),
        "scale": round(s, 4),
        "dx": round(tx / k, 1),
        "dy": round(ty / k, 1),
        "error_corrected": round(err, 2),
        "error_raw": round(float(np.mean(raw)), 2) if raw else None,
        "width": full_w,
    }
    print(f"最佳对齐的一秒：第一段 {res['at']:.2f}–{res['at'] + 1:.2f} 秒（第二段 {t0 + off / fps:.2f} 秒起）")
    print(f"第二段相对第一段：缩放 {s:.4f}，位移 {res['dx']:+.1f}, {res['dy']:+.1f} px（{full_w} 宽）；重演的节奏偏差 {res['timing_drift_s']:+.2f} 秒（只做诊断，不拿来移时间）")
    print(f"融合处误差：校正前 {res['error_raw']}，校正后 {res['error_corrected']}（0–255 的平均差，越小越好）")
    if err > 18:
        print("W  误差偏大：两段重演得不够像，融合处可能看得出来。换第二段的另一条 take 再测")
    if jpath:
        with open(jpath, "w") as fh:
            json.dump(res, fh, indent=2)
        print(f"OK  {jpath}")
    return 0


def cmd_assemble(c1, c2, start, at, blend, s, dx, dy, out, off=0.0):
    i1, i2 = probe(c1), probe(c2)
    W, H = i1["w"], i1["h"]
    # correction for clip 2: scale about the centre by s, shift by dx, dy (its own pixels -> clip 1 frame).
    # cd 1.2.5: the scaled picture is laid on a canvas with a black margin on every side it does not reach, and the
    # frame is cut from that canvas at the measured place, so a shift is applied at every scale (a pure shift at
    # scale 1 was dropped before: ffmpeg clamps a crop or pad offset that has no room). The work is done in 4:4:4,
    # where an odd offset is exact.
    sw_i, sh_i = max(2, int(round(W * s))), max(2, int(round(H * s)))
    ox = int(round((W - W * s) / 2 + dx))       # where the scaled picture's left edge lands in clip 1's frame
    oy = int(round((H - H * s) / 2 + dy))
    left, top = max(0, ox), max(0, oy)          # the black margin on each side the picture does not reach
    right, bottom = max(0, W - (ox + sw_i)), max(0, H - (oy + sh_i))
    fix2 = (f"format=yuv444p,scale={sw_i}:{sh_i},pad={left + sw_i + right}:{top + sh_i + bottom}:{left}:{top}:color=black,"
            f"crop={W}:{H}:{left - ox}:{top - oy}:exact=1")
    # how much the whole film must be cropped so neither clip shows an edge
    crop = max(max(left, right) / W, max(top, bottom) / H)
    cw, ch = int(W * (1 - 2 * crop)) // 2 * 2, int(H * (1 - 2 * crop)) // 2 * 2
    cx, cy = (W - cw) // 2, (H - ch) // 2
    if cw < W * 0.5 or ch < H * 0.5:
        print(f"E  校正量太大（缩放 {s}，位移 {dx:+.1f}, {dy:+.1f} px）：整片要裁掉一半以上，这两段接不上。换第二段的另一条 take")
        return 1
    t2 = at - start + off           # where clip 2 enters, in clip 2 time
    end1 = at + blend
    vf = (f"[0:v]trim=0:{end1},setpts=PTS-STARTPTS,format=yuv444p,crop={cw}:{ch}:{cx}:{cy}:exact=1,scale={W}:{H},setsar=1,fps={i1['fps']}[a];"
          f"[1:v]trim={t2}:{i2['dur']},setpts=PTS-STARTPTS,{fix2},crop={cw}:{ch}:{cx}:{cy}:exact=1,scale={W}:{H},setsar=1,fps={i1['fps']}[b];"
          f"[a][b]xfade=transition=fade:duration={blend}:offset={at}[v]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", c1, "-i", c2, "-filter_complex"]
    maps = ["-map", "[v]"]
    if i1["audio"] and i2["audio"]:
        vf += (f";[0:a]atrim=0:{end1},asetpts=PTS-STARTPTS[x];[1:a]atrim={t2}:{i2['dur']},asetpts=PTS-STARTPTS[y];"
               f"[x][y]acrossfade=d={blend}[aud]")
        maps += ["-map", "[aud]", "-c:a", "aac", "-b:a", "192k"]
    cmd += [vf] + maps + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", out]
    run(cmd)
    d = probe(out)["dur"]
    print(f"OK  {out}  {d:.2f} 秒；整片裁掉 {crop * 100:.1f}%（每边），第二段从它的 {t2:.2f} 秒接入，在 {at:.2f}–{at + blend:.2f} 秒融合")
    return 0


def cmd_verify(film, at, blend):
    need_cv()
    import numpy as np
    fr, _ = frames(film, max(0, at - 1.5), blend + 3, fps=24, width=320)
    diffs = [float(np.mean(np.abs(x - y))) for x, y in zip(fr, fr[1:])]
    if not diffs:
        print("E  读不到帧")
        return 1
    med = float(np.median(diffs))
    peak = max(diffs)
    t = max(0, at - 1.5) + (diffs.index(peak) + 1) / 24
    print(f"融合附近逐帧变化：中位 {med:.2f}，最大 {peak:.2f}（在 {t:.2f} 秒）")
    if peak > max(12.0, 5 * med):
        print(f"W  {t:.2f} 秒有一下跳变：看一下那一帧，必要时换融合点或换 take")
    else:
        print("OK  融合处没有明显跳变。另外整条从头看一遍：一段内部也可能自己切镜头，工具查不到")
    return 0


def arg(argv, name, cast=float, default=None):
    if name in argv:
        return cast(argv[argv.index(name) + 1])
    return default


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "cut":
        return cmd_cut(argv[1], arg(argv, "--from"), arg(argv, "--to"), arg(argv, "--out", str, "lt"))
    if cmd == "measure":
        return cmd_measure(argv[1], argv[2], arg(argv, "--start"), arg(argv, "--len", float, 4.0), arg(argv, "--json", str))
    if cmd == "assemble":
        if "--from-json" in argv:
            j = json.load(open(arg(argv, "--from-json", str)))
            return cmd_assemble(argv[1], argv[2], j["start"], j["at"], j.get("blend", 1.0), j["scale"], j["dx"], j["dy"],
                                arg(argv, "--out", str), j.get("clip2_offset_s", 0.0))
        return cmd_assemble(argv[1], argv[2], arg(argv, "--start"), arg(argv, "--at"), arg(argv, "--blend", float, 1.0),
                            arg(argv, "--scale", float, 1.0), arg(argv, "--dx", float, 0.0), arg(argv, "--dy", float, 0.0),
                            arg(argv, "--out", str), arg(argv, "--offset", float, 0.0))
    if cmd == "verify":
        return cmd_verify(argv[1], arg(argv, "--at"), arg(argv, "--blend", float, 1.0))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
