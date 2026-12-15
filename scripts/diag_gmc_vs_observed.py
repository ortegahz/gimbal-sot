import csv, os, sys, math
root, arm = sys.argv[1], sys.argv[2]
seqs = sys.argv[3].split(",")

def load_boxes(p):
    out = []
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            parts = line.replace(",", " ").split()
            if len(parts) < 4:
                continue
            try:
                x, y, w, h = [float(v) for v in parts[:4]]
            except ValueError:
                continue
            out.append((x + w / 2.0, y + h / 2.0))
    return out

def pcts(v, qs=(50, 75, 90, 95)):
    if not v:
        return {}
    s = sorted(v)
    return {q: s[min(len(s) - 1, int(round(q / 100.0 * (len(s) - 1))))] for q in qs}

for seq in seqs:
    dp = os.path.join(root, arm, "results", f"{seq}_diag.csv")
    bp = os.path.join(root, arm, "results", f"{seq}.txt")
    if not (os.path.isfile(dp) and os.path.isfile(bp)):
        print(f"{seq}: missing")
        continue
    boxes = load_boxes(bp)
    rows = list(csv.DictReader(open(dp, newline="", encoding="utf-8")))
    n = min(len(boxes), len(rows))
    dev, gmag, omag = [], [], []
    for i in range(1, n):
        r = rows[i]
        if (r.get("state_used") or r.get("state")) != "TRACK":
            continue
        if str(r.get("output", "1")).strip() != "1":
            continue
        try:
            gdx, gdy = float(r.get("gmc_dx", "nan")), float(r.get("gmc_dy", "nan"))
            ns = float(r.get("norm_score", "nan"))
        except ValueError:
            continue
        if not (gdx == gdx and gdy == gdy and ns == ns) or ns < 0.35:
            continue
        odx = boxes[i][0] - boxes[i - 1][0]
        ody = boxes[i][1] - boxes[i - 1][1]
        dev.append(math.hypot(gdx - odx, gdy - ody))
        gmag.append(math.hypot(gdx, gdy))
        omag.append(math.hypot(odx, ody))
    pd = pcts(dev)
    pg = pcts(gmag)
    po = pcts(omag)
    fr = {t: sum(1 for v in dev if v > t) / max(len(dev), 1) * 100 for t in (4, 8, 12, 20)}
    print(f"{seq}: n={len(dev)} |gmc| p50={pg.get(50,0):.1f} p90={pg.get(90,0):.1f} |obs| p50={po.get(50,0):.1f} "
          f"p90={po.get(90,0):.1f} |dev| p50={pd.get(50,0):.1f} p90={pd.get(90,0):.1f} "
          f"dev>4/8/12/20px = {fr[4]:.0f}%/{fr[8]:.0f}%/{fr[12]:.0f}%/{fr[20]:.0f}%")
