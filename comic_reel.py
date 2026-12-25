"""comic_reel.py - turn one MiniMax video into the comic-to-real reel.

Run:   python comic_reel.py "C:\\path\\to\\video.mp4"
       add --scenes 8, 6 or 4 for fewer poses at the same reel length
Makes: <video>_reel.mp4 (silent unless --music) and <video>_picks.jpg
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


try:
    import cv2
    import numpy as np
    import imageio_ffmpeg
    from PIL import Image, ImageDraw, ImageFont
    log("Loading the cutout library (can take a minute the first time)...")
    from rembg import remove, new_session
except ImportError as err:
    sys.exit(f"Missing package: {err.name}\nRun this, then try again:\n"
             'python -m pip install "rembg[cpu]" opencv-python-headless imageio-ffmpeg')

W, H, FPS = 1080, 1920, 24
COMIC_SECONDS = 0.40   # how long each comic panel shows before the real clip
CLIP_SECONDS = 1.1     # how long each real clip plays
YELLOW = (255, 212, 0)
INK = (11, 11, 18)


def bgr(code):
    return np.array([int(code[i:i + 2], 16) for i in (4, 2, 0)], np.float32)


def cover(f):
    """Scale to fill 1080x1920, then centre crop."""
    h, w = f.shape[:2]
    s = max(W / w, H / h)
    nw, nh = max(W, round(w * s)), max(H, round(h * s))
    f = cv2.resize(f, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
    x, y = (nw - W) // 2, (nh - H) // 2
    return f[y:y + H, x:x + W]


def scan(path):
    """Read the video once, keeping only tiny grey copies for finding poses."""
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    small = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(f, (90, 160)), cv2.COLOR_BGR2GRAY)
        small.append(g.astype(np.float32))
        if len(small) % 100 == 0:
            log(f"  read {len(small)} frames")
    cap.release()
    return small, fps


def find_cuts(small):
    """Frame numbers where the shot changes, plus the start and end."""
    n = len(small)
    move = np.array([0.0] + [np.abs(small[i] - small[i - 1]).mean() for i in range(1, n)])
    limit = max(12.0, 6 * float(np.median(move)))
    return move, [0] + [i for i in range(1, n) if move[i] > limit] + [n]


def pick_poses(small, fps, count):
    """Steady, different-looking moments, returned in time order."""
    n = len(small)
    length = max(2, int(fps * CLIP_SECONDS))
    move, cuts = find_cuts(small)

    def steadiness(a):
        return float(move[a + 1:a + length].mean())

    def differs(a, b):
        return float(np.abs(small[a + length // 2] - small[b + length // 2]).mean())

    # windows that do not jump across a cut
    clean = [a for a in range(0, n - length)
             if not any(a < c < a + length for c in cuts)]
    if not clean:
        clean = list(range(0, n - length))

    # first: the steadiest window of every shot
    chosen, shot_len = [], {}
    for lo, hi in zip(cuts, cuts[1:]):
        inside = [a for a in clean if lo <= a and a + length <= hi]
        if inside:
            best = min(inside, key=steadiness)
            chosen.append(best)
            shot_len[best] = hi - best
    if count < 9 and len(chosen) > count:  # fewer scenes: favour long, different shots
        ranked = sorted(chosen, key=lambda a: -shot_len[a])
        chosen = []
        for min_diff in (8, 4, 0):
            for a in ranked:
                if len(chosen) < count and a not in chosen and all(differs(a, b) >= min_diff for b in chosen):
                    chosen.append(a)
    while len(chosen) > count:  # too many shots: drop the most repetitive one
        chosen.remove(min(chosen, key=lambda a: min(differs(a, b) for b in chosen if b != a)))

    # then: fill up with the steady moments that look least like those already picked
    calm = float(np.percentile([steadiness(a) for a in clean], 70))
    for gap, pool in ((int(fps * 1.4), [a for a in clean if steadiness(a) <= calm]),
                      (length, clean),
                      (length // 2, clean), (1, list(range(0, n - length)))):
        while len(chosen) < count:
            free = [a for a in pool if all(abs(a - b) >= gap for b in chosen)]
            if not free:
                break
            chosen.append(max(free, key=lambda a: min([differs(a, b) for b in chosen] or [0])))
    return sorted(chosen), length


def grab(path, wanted):
    """Read the video again and keep the full frames that are needed."""
    cap = cv2.VideoCapture(str(path))
    out, i, last = {}, 0, max(wanted)
    while i <= last:
        ok, f = cap.read()
        if not ok:
            break
        if i in wanted:
            out[i] = cover(f)
        i += 1
    cap.release()
    return out


def comic(im, mask, cell, thick):
    h, w = mask.shape
    a = cv2.GaussianBlur(mask, (0, 0), 1.0).astype(np.float32)[..., None] / 255
    sm = cv2.bilateralFilter(cv2.bilateralFilter(im, 7, 50, 7), 7, 50, 7)
    g = cv2.createCLAHE(1.8, (8, 8)).apply(cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY)).astype(np.float32)
    hsv = cv2.cvtColor(sm, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    skin = (((hue < 22) | (hue > 170)) & (sat > 45) & (val > 125) & (mask > 128)).astype(np.float32)
    skin = cv2.GaussianBlur(skin, (0, 0), 2) > .5
    bright = (g > 190) & (sat < 60) & (mask > 128)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (xx + yy) * .7071, (yy - xx) * .7071
    r = np.hypot(u % cell - cell / 2, v % cell - cell / 2)
    cover_amt = np.clip(.2 + (1 - g / 255) * .45, 0, 1)
    dots = np.clip(cell * np.sqrt(cover_amt / np.pi) - r + .5, 0, 1)[..., None]

    fig = np.empty((h, w, 3), np.float32)
    fig[:] = bgr("f4f1e6")
    fig[g < 125] = bgr("1e3fae")
    fig[g < 60] = bgr("0b0b12")
    fig[skin] = bgr("ffd9b8")
    fig = np.where(skin[..., None], fig * (1 - dots) + bgr("e8323c") * dots, fig)
    fig[skin & (g < 95)] = bgr("b5523b")
    fig[bright] = bgr("fffdf2")
    out = fig * a + bgr("ffd400") * (1 - a)

    d = cv2.GaussianBlur(g, (0, 0), 1.4) - .98 * cv2.GaussianBlur(g, (0, 0), 2.8)
    edge = ((d < -2.0) & (mask > 40)).astype(np.uint8)
    edge = cv2.morphologyEx(edge, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    edge |= (cv2.Canny(mask, 80, 160) > 0).astype(np.uint8)
    if thick > 1:
        edge = cv2.dilate(edge, np.ones((thick, thick), np.uint8))
    out[edge > 0] = 0
    return np.clip(out, 0, 255).astype(np.uint8)


def cut_out(session, im, keep_chair):
    mask = np.array(remove(Image.fromarray(im[:, :, ::-1]), session=session, only_mask=True))
    if keep_chair:  # plain backdrops only
        dark = ((cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) < 85) * 255).astype(np.uint8)
        dark[:int(H * .35)] = 0
        mask = np.maximum(mask, cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)))
    return mask


def font(size):
    for name in ("C:/Windows/Fonts/arialbd.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def slot(i, count, tw, th):
    """Top left corner of tile i inside a grid; a short last row is centred."""
    cols = 2 if count == 4 else 3
    rows = -(-count // cols)
    row = i // cols
    in_row = min(cols, count - row * cols)
    return (W - in_row * tw) // 2 + (i % cols) * tw, (H - rows * th) // 2 + row * th


def numbered_grid(frames, title):
    cols = 2 if len(frames) == 4 else 3
    tw, th = 900 // cols, 1599 // cols
    card = Image.new("RGB", (W, H), YELLOW)
    dr = ImageDraw.Draw(card)
    dr.text((W // 2, 150), title, font=font(84), fill=INK, anchor="mm")
    for i, im in enumerate(frames):
        x, y = slot(i, len(frames), tw, th)
        y = max(y, 0) + (100 if len(frames) != 6 else 0)
        tile = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA)
        card.paste(Image.fromarray(tile[:, :, ::-1]), (x, y))
        dr.rectangle([x, y, x + tw - 1, y + th - 1], outline=INK, width=5)
        dr.ellipse([x + 10, y + 10, x + 78, y + 78], fill="white", outline=INK, width=5)
        dr.text((x + 44, y + 44), str(i + 1), font=font(40), fill=INK, anchor="mm")
    return card


def main():
    ap = argparse.ArgumentParser(description="Make the comic-to-real reel from one video.")
    ap.add_argument("video")
    ap.add_argument("--times", help="start times in seconds, comma separated, one per scene")
    ap.add_argument("--scenes", type=int, choices=(4, 6, 8, 9), default=9, help="how many poses; the reel stays the same length")
    ap.add_argument("--keep-chair", default="", help="pose numbers, e.g. 3,5,8 (plain backdrop only)")
    ap.add_argument("--title", default="WHICH ONE?")
    ap.add_argument("--end", type=float, default=0.0, help="seconds of end card (0 = none)")
    ap.add_argument("--music", help="audio file to add (otherwise silent)")
    args = ap.parse_args()

    path = Path(args.video)
    if not path.is_file():
        sys.exit(f"Video not found: {path}")
    if args.music and not Path(args.music).is_file():
        sys.exit(f"Music file not found: {args.music}")

    log(f"Step 1/5: reading {path.name}")
    small, fps = scan(path)
    total = len(small) / fps
    if total < 8:
        sys.exit(f"Video is only {total:.1f}s. It needs at least 8 seconds.")

    count_poses = args.scenes
    cols = 2 if count_poses == 4 else 3
    tw, th = W // cols, H // cols
    log(f"Step 2/5: finding {count_poses} poses")
    if args.times:
        secs = [float(t) for t in args.times.split(",")]
        if len(secs) != count_poses:
            sys.exit(f"--times needs exactly {count_poses} numbers, got {len(secs)}")
        length = int(fps * CLIP_SECONDS)
        starts = [min(max(0, round(t * fps)), len(small) - length) for t in secs]
    else:
        starts, length = pick_poses(small, fps, count_poses)
        if len(starts) != count_poses:
            sys.exit(f"Only found {len(starts)} poses. Use --times to set them.")
    log("  start times: " + ",".join(f"{a / fps:.2f}" for a in starts))

    open_at = starts[0]
    nine_clip = int(int(fps * CLIP_SECONDS) / fps * FPS)
    comic_frames = round(COMIC_SECONDS * FPS)
    section = 9 * (comic_frames + nine_clip)
    edges = [round(i * section / count_poses) for i in range(count_poses + 1)]
    clip_frames = [edges[i + 1] - edges[i] - comic_frames for i in range(count_poses)]
    _, cuts = find_cuts(small)
    wanted = {open_at + k for k in range(int(1.3 * fps) + 1)}
    for a, cf in zip(starts, clip_frames):
        need = max(length, int(cf * fps / FPS) + 1)
        wanted.update(range(a, min(a + need, len(small))))
    frames = grab(path, wanted)
    last = max(frames)

    def src(start, k):
        """Source frame shown at output frame k of a clip starting at start."""
        shot_end = next(c for c in cuts if c > start)  # freeze rather than jump to the next pose
        return frames[min(start + int(k * fps / FPS), shot_end - 1, last)]

    log("Step 3/5: drawing the comic panels")
    session = new_session("u2net_human_seg")
    chair = {int(x) for x in args.keep_chair.split(",") if x.strip()}
    panels, tiles = [], []
    for n, a in enumerate(starts, 1):
        im = src(a, 0)
        mask = cut_out(session, im, n in chair)
        panels.append(comic(im, mask, 14, 3))
        tiles.append(comic(cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA),
                           cv2.resize(mask, (tw, th), interpolation=cv2.INTER_AREA),
                           6 if cols == 3 else 9, 1 if cols == 3 else 2))
        log(f"  panel {n}/{count_poses}")

    stills = [src(a, 0) for a in starts]
    tag = "" if count_poses == 9 else f"_{count_poses}"
    picks = path.with_name(f"{path.stem}{tag}_picks.jpg")
    numbered_grid([src(a, FPS // 2) for a in starts], "POSES PICKED").save(picks, quality=92)
    end_card = np.array(numbered_grid([src(a, FPS // 2) for a in starts], args.title))[:, :, ::-1]

    def grid(count):
        g = np.zeros((H, W, 3), np.uint8)
        for i in range(count):
            x, y = slot(i, count_poses, tw, th)
            g[y:y + th, x:x + tw] = tiles[i]
            cv2.rectangle(g, (x, y), (x + tw - 1, y + th - 1), (0, 0, 0), 8)
        return g

    def timeline():
        for _ in range(int(.7 * FPS)):
            yield panels[0]
        for k in range(int(1.3 * FPS)):
            yield src(open_at, k)
        for k in range(int(2.5 * FPS)):
            yield grid(min(count_poses, int(k / FPS / (.26 * 9 / count_poses)) + 1))
        for n, a in enumerate(starts):
            for _ in range(comic_frames):
                yield panels[n]
            for k in range(clip_frames[n]):
                yield src(a, k)
        for _ in range(int(args.end * FPS)):
            yield end_card

    log("Step 4/5: writing the reel")
    tag = "" if count_poses == 9 else f"_{count_poses}"
    out = path.with_name(f"{path.stem}{tag}_reel.mp4")
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo",
           "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    count = sum(1 for _ in timeline())
    if args.music:
        cmd += ["-stream_loop", "-1", "-i", args.music, "-map", "0:v", "-map", "1:a", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-t", f"{count / FPS:.3f}", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, frame in enumerate(timeline(), 1):
        proc.stdin.write(frame.tobytes())
        if i % 48 == 0 or i == count:
            log(f"  {i}/{count} frames ({100 * i // count}%)")
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed. The message above says why.")

    log(f"Step 5/5: done, {count / FPS:.1f} seconds")
    log(f"  reel:  {out}")
    log(f"  picks: {picks}")


if __name__ == "__main__":
    main()