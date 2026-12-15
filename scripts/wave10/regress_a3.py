#!/usr/bin/env python3
"""第十波 B 回归对账：改动前代码的 A3（--old）与改动后代码的 A3（--new）逐序列对账。

判据（docs/23 §5）：``results/<seq>.txt`` 的 md5 必须**逐序列一致**（逐帧框逐位相同）
⇒ 指标 / 退化清单必然一致。不一致 ⇒ exit 1（调用方须先修回归）。

用法（服务器 ``/mnt/data/siping/gimbal_sot/code``）：
    python3 wave10/regress_a3.py --old ../out/harness/A3cur --new ../out/harness/A3new \
        --md ../out/harness/wave10b_regress.md --json ../out/harness/wave10b_regress.json
"""
import argparse
import hashlib
import json
import os
import sys

SUFFIX_SKIP = ("_out.txt", "_score.txt", "_time.txt")


def parse_args():
    p = argparse.ArgumentParser(description="A3 回归对账（md5 + 逐帧最大差）")
    p.add_argument("--old", required=True, help="改动前代码跑出的臂目录（如 A3cur）")
    p.add_argument("--new", required=True, help="改动后代码跑出的臂目录（如 A3new）")
    p.add_argument("--md", default=None)
    p.add_argument("--json", default=None)
    return p.parse_args()


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_lines(path):
    with open(path, encoding="utf-8") as fh:
        return [ln.rstrip("\n") for ln in fh if ln.strip()]


def max_abs_diff(a_lines, b_lines):
    """逐行解析成 4 字段浮点；返回 (不同行数, 最大绝对差, 行数是否相同)。"""
    if len(a_lines) != len(b_lines):
        return None, None, False
    ndiff, mx = 0, 0.0
    for la, lb in zip(a_lines, b_lines):
        if la == lb:
            continue
        ndiff += 1
        try:
            va = [float(x) for x in la.replace(",", " ").split()]
            vb = [float(x) for x in lb.replace(",", " ").split()]
            if len(va) == len(vb):
                mx = max(mx, max(abs(x - y) for x, y in zip(va, vb)))
        except ValueError:
            pass
    return ndiff, mx, True


def main():
    args = parse_args()
    old_res = os.path.join(args.old, "results")
    new_res = os.path.join(args.new, "results")
    if not os.path.isdir(old_res) or not os.path.isdir(new_res):
        print(f"[FAIL] results 目录缺失：{old_res} / {new_res}")
        return 2

    seqs = sorted(f for f in os.listdir(old_res)
                  if f.endswith(".txt") and not f.endswith(SUFFIX_SKIP))
    rows, n_same, n_diff, n_missing = [], 0, 0, 0
    for f in seqs:
        name = f[:-4]
        po, pn = os.path.join(old_res, f), os.path.join(new_res, f)
        if not os.path.isfile(pn):
            rows.append({"seq": name, "status": "MISSING", "old_md5": md5_of(po), "new_md5": None})
            n_missing += 1
            continue
        mo, mn = md5_of(po), md5_of(pn)
        if mo == mn:
            rows.append({"seq": name, "status": "SAME", "old_md5": mo, "new_md5": mn})
            n_same += 1
            continue
        ndiff, mx, same_len = max_abs_diff(read_lines(po), read_lines(pn))
        rows.append({"seq": name, "status": "DIFF", "old_md5": mo, "new_md5": mn,
                     "diff_frames": ndiff, "max_abs_diff": mx, "same_len": same_len})
        n_diff += 1

    def glob(arm_dir):
        p = os.path.join(arm_dir, "metrics_global.json")
        if not os.path.isfile(p):
            return None
        g = json.load(open(p, encoding="utf-8"))
        return {"auc": g.get("auc"), "lost_rate_any": g.get("lost_rate_any"),
                "num_sequences": g.get("num_sequences"), "coverage": g.get("coverage")}

    out = {"old": args.old, "new": args.new, "n_seq": len(seqs),
           "n_same": n_same, "n_diff": n_diff, "n_missing": n_missing,
           "old_global": glob(args.old), "new_global": glob(args.new),
           "pass": bool(n_diff == 0 and n_missing == 0 and len(seqs) > 0),
           "rows": rows}

    print(f"序列 {len(seqs)} 条：md5 一致 {n_same} / 不一致 {n_diff} / 缺失 {n_missing}")
    for r in rows:
        if r["status"] != "SAME":
            print(f"  [{r['status']}] {r['seq']}  diff_frames={r.get('diff_frames')} "
                  f"max_abs_diff={r.get('max_abs_diff')} same_len={r.get('same_len')}")
    print(f"old global: {out['old_global']}")
    print(f"new global: {out['new_global']}")
    print("回归对账：" + ("PASS（逐序列 md5 全一致）" if out["pass"] else "FAIL（存在不一致 ⇒ 先修回归）"))

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
    if args.md:
        md = ["# 第十波 B · A3 回归对账（机器生成）", "",
              f"- old = `{args.old}`（改动前代码）｜new = `{args.new}`（改动后代码）",
              f"- 序列 {len(seqs)} 条：md5 一致 **{n_same}** / 不一致 **{n_diff}** / 缺失 **{n_missing}**",
              f"- 结论：**{'PASS' if out['pass'] else 'FAIL'}**",
              f"- old global：`{out['old_global']}`", f"- new global：`{out['new_global']}`", ""]
        bad = [r for r in rows if r["status"] != "SAME"]
        if bad:
            md += ["| 序列 | 状态 | 不同帧数 | 最大绝对差 | old md5 | new md5 |", "|:--|:--|--:|--:|:--|:--|"]
            for r in bad:
                md.append(f"| {r['seq']} | {r['status']} | {r.get('diff_frames')} | "
                          f"{r.get('max_abs_diff')} | `{r['old_md5']}` | `{r['new_md5']}` |")
        else:
            md.append("（全部序列 `results/<seq>.txt` md5 一致 ⇒ 逐帧框逐位相同）")
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write("\n".join(md) + "\n")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
