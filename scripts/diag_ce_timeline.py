import os, sys
root, gtroot, seq = sys.argv[1], sys.argv[2], sys.argv[3]
arms = sys.argv[4].split(",")

def load(path, gt=False):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.replace(",", " ").split()
            if len(parts) < 4:
                out.append(None)
                continue
            try:
                x, y, w, h = [float(v) for v in parts[:4]]
            except ValueError:
                out.append(None)
                continue
            out.append((x + w / 2.0, y + h / 2.0, w, h))
    return out

gtp = None
for name in ("groundtruth_rect.txt", "groundtruth_rect.1.txt", "groundtruth.txt"):
    p = os.path.join(gtroot, seq, name)
    if os.path.isfile(p):
        gtp = p
        break
gt = load(gtp) if gtp else []
print(f"{seq}: GT frames={len(gt)}  GT size p50≈{sorted([b[2] for b in gt if b])[len([b for b in gt if b])//2]:.0f}x"
      f"{sorted([b[3] for b in gt if b])[len([b for b in gt if b])//2]:.0f}" if gt else f"{seq}: no GT")
for arm in arms:
    bp = os.path.join(root, arm, "results", f"{seq}.txt")
    if not os.path.isfile(bp):
        print(f"  {arm}: missing")
        continue
    pr = load(bp)
    n = min(len(pr), len(gt))
    segs = 5
    per = max(1, n // segs)
    line = []
    bad = 0
    for s in range(segs):
        lo, hi = s * per, (n if s == segs - 1 else (s + 1) * per)
        ce = []
        for i in range(lo, hi):
            if gt[i] is None or pr[i] is None:
                continue
            ce.append(((pr[i][0] - gt[i][0]) ** 2 + (pr[i][1] - gt[i][1]) ** 2) ** 0.5)
        if ce:
            ce.sort()
            line.append(f"{ce[len(ce)//2]:.0f}")
            bad += sum(1 for v in ce if v > 20)
    print(f"  {arm}: CE p50 by 1/5 segments = {' / '.join(line)}  frames CE>20 = {bad}/{n}")
