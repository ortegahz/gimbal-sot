import csv, json, os, sys, math
root, arm, gtroot, judge = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]

deg = set()
if os.path.isfile(judge):
    d = json.load(open(judge, encoding="utf-8"))
    v = d.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {}).get(arm, {})
    deg = {x.get("seq") for x in v.get("degraded_seqs", [])}

def load_gt_w(seq):
    for name in ("groundtruth_rect.txt", "groundtruth_rect.1.txt", "groundtruth.txt"):
        p = os.path.join(gtroot, seq, name)
        if os.path.isfile(p):
            ws = []
            with open(p, encoding="utf-8") as fh:
                for line in fh:
                    parts = line.replace(",", " ").split()
                    if len(parts) < 4:
                        continue
                    try:
                        ws.append(float(parts[2]))
                    except ValueError:
                        pass
            ws.sort()
            return ws[len(ws) // 2] if ws else None
    return None

def load_boxes(seq):
    p = os.path.join(root, arm, "results", f"{seq}.txt")
    out = []
    if not os.path.isfile(p):
        return out
    with open(p, encoding="utf-8") as fh:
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
            out.append((x + w / 2.0, y + h / 2.0))
    return out

rows = []
for seq in sorted(os.listdir(os.path.join(root, arm, "results"))):
    if not seq.endswith("_diag.csv"):
        continue
    name = seq[:-9]
    dp = os.path.join(root, arm, "results", seq)
    boxes = load_boxes(name)
    w = load_gt_w(name)
    if not boxes or not w:
        continue
    recs = list(csv.DictReader(open(dp, newline="", encoding="utf-8")))
    n = min(len(recs), len(boxes))
    devs = []
    for i in range(1, n):
        r = recs[i]
        if (r.get("state_used") or r.get("state")) != "TRACK":
            continue
        if boxes[i] is None or boxes[i - 1] is None:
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
        devs.append(math.hypot(gdx - odx, gdy - ody) / max(w, 1e-6))
    if not devs:
        continue
    devs.sort()
    rows.append((devs[len(devs) // 2], name, name in deg))

rows.sort(reverse=True)
print(f"{arm}: {len(rows)} 条序列")
print("dev/width p50 最高的 14 条：")
for v, name, isdeg in rows[:14]:
    print(f"  {name:20s} {v:6.3f}  {'退化' if isdeg else ''}")
degs = sorted(v for v, _, d in rows if d)
oks = sorted(v for v, _, d in rows if not d)
for tag, v in (("退化", degs), ("非退化", oks)):
    if v:
        print(f"{tag}: n={len(v)} p25={v[len(v)//4]:.3f} p50={v[len(v)//2]:.3f} p75={v[3*len(v)//4]:.3f} max={v[-1]:.3f}")
for thr in (0.08, 0.10, 0.12, 0.15, 0.20):
    hit_deg = sum(1 for v, _, d in rows if d and v > thr)
    hit_ok = sum(1 for v, _, d in rows if (not d) and v > thr)
    print(f"  thr={thr:.2f}: 退化命中 {hit_deg}/{len(degs)}  非退化误伤 {hit_ok}/{len(oks)}")
