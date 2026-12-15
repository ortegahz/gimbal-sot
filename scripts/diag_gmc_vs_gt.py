import csv, os, sys, math
root, arm, gtroot = sys.argv[1], sys.argv[2], sys.argv[3]
seqs = sys.argv[4].split(",")

def p50(v):
    if not v:
        return float("nan")
    s = sorted(v)
    return s[len(s) // 2]

def load_gt(seq):
    for name in ("groundtruth_rect.txt", "groundtruth_rect.1.txt", "groundtruth.txt"):
        p = os.path.join(gtroot, seq, name)
        if os.path.isfile(p):
            out = []
            with open(p, encoding="utf-8") as fh:
                for line in fh:
                    parts = line.replace(",", " ").split()
                    if len(parts) < 4:
                        continue
                    try:
                        x, y, w, h = [float(v) for v in parts[:4]]
                    except ValueError:
                        out.append(None)
                        continue
                    out.append((x + w / 2.0, y + h / 2.0))
            return out
    return []

for seq in seqs:
    gt = load_gt(seq)
    dp = os.path.join(root, arm, "results", f"{seq}_diag.csv")
    if not gt or not os.path.isfile(dp):
        print(f"{seq}: missing (gt={len(gt)})")
        continue
    rows = list(csv.DictReader(open(dp, newline="", encoding="utf-8")))
    n = min(len(gt), len(rows))
    gtd, gmcd, cos = [], [], []
    for i in range(1, n):
        if gt[i] is None or gt[i - 1] is None:
            continue
        r = rows[i]
        try:
            gdx, gdy = float(r.get("gmc_dx", "nan")), float(r.get("gmc_dy", "nan"))
        except ValueError:
            continue
        if not (gdx == gdx and gdy == gdy):
            continue
        tdx, tdy = gt[i][0] - gt[i - 1][0], gt[i][1] - gt[i - 1][1]
        gtd.append(math.hypot(tdx, tdy))
        gmcd.append(math.hypot(gdx, gdy))
        den = math.hypot(tdx, tdy) * math.hypot(gdx, gdy)
        if den > 1e-6:
            cos.append((tdx * gdx + tdy * gdy) / den)
    print(f"{seq}: |GT位移| p50={p50(gtd):.1f}  |GMC位移| p50={p50(gmcd):.1f}  "
          f"cos(GT,GMC) p50={p50(cos):.2f}  n={len(gtd)}")
