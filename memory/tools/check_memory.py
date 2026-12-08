#!/usr/bin/env python3
"""gimbal-sot 记忆库零丢失 / 结构自洽校验（**改完记忆库必跑**）。

用法：
    python3 memory/tools/check_memory.py            # 人读输出
    python3 memory/tools/check_memory.py --json     # 机器可读

退出码：0 = 全绿（可含 WARN）｜1 = 有 FAIL｜2 = 用法或环境错误

闸门：
    G1 结构标记      四个标记各 1 次且顺序正确
    G2 归档卷完整性  archive/*.md 集合 == manifest 登记集合，且逐卷文件 md5 一致（**只增不改**）
    G3 归档拼接      按 manifest 顺序拼接各卷正文 ⇒ md5 / 行数 == 基准（防丢卷 / 防顺序错）
    G4 索引头锚点    NAV 自动块之外的索引头 md5 / 行数 == 基准（防索引头被改或丢行）
    G5 活区一致      BODY 区 md5 / 行数 / 章节清单 == 基准
    G6 §6.2 索引     每行都能解析到真实 `## §N` 标题行；且 § 全覆盖、无重复
    G7 活区行数      活区 > LIVE_MAX_LINES ⇒ WARN（该跑 roll_memory.py，不算 FAIL）
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _memlib import (  # noqa: E402
    ARCHIVE_DIR,
    LIVE_MAX_LINES,
    MANIFEST,
    MEMORY_MD,
    SEC_RE,
    VOLUME_NAME_RE,
    Regions,
    load_manifest,
    md5_file,
    md5_text,
    nlines,
    parse_nav_rows,
    parse_sections,
    volume_body,
    volume_files,
)


def main() -> int:
    as_json = "--json" in sys.argv[1:]
    if any(a not in ("--json",) for a in sys.argv[1:]):
        print("用法：python3 memory/tools/check_memory.py [--json]", file=sys.stderr)
        return 2
    if not MEMORY_MD.is_file():
        print(f"[FATAL] 找不到 {MEMORY_MD}", file=sys.stderr)
        return 2

    results: list[dict] = []

    def record(gate: str, status: str, detail: str) -> None:
        results.append({"gate": gate, "status": status, "detail": detail})

    text = MEMORY_MD.read_text(encoding="utf-8")
    regions = Regions(text)
    manifest = load_manifest()

    # ---- G1 结构标记
    if regions.ok:
        record("G1", "OK", "四个标记各 1 次且顺序正确")
    else:
        record("G1", "FAIL", "；".join(regions.errors))
        return emit(results, as_json)

    if not manifest:
        record("G0", "FAIL", f"缺少 {MANIFEST}；先跑 python3 memory/tools/roll_memory.py --rebuild-manifest")
        return emit(results, as_json)

    # ---- G2 归档卷完整性
    vols = manifest.get("volumes", [])
    on_disk = {p.name: p for p in volume_files()}
    registered = {Path(v["path"]).name: v for v in vols}
    problems: list[str] = []
    for name in sorted(set(on_disk) - set(registered)):
        problems.append(f"卷未登记进 manifest：{name}")
    for name in sorted(set(registered) - set(on_disk)):
        problems.append(f"manifest 登记的卷不存在：{name}")
    for name in sorted(set(on_disk) & set(registered)):
        got = md5_file(on_disk[name])
        want = registered[name].get("md5")
        if got != want:
            problems.append(f"卷被改动（归档只增不改）：{name} md5={got} 基准={want}")
        if not VOLUME_NAME_RE.match(name):
            problems.append(f"卷名不符合 NN_主档正文_§a-b_起-止.md：{name}")
    record("G2", "FAIL" if problems else "OK", "；".join(problems) or f"{len(vols)} 卷，文件集合与 md5 全部一致")

    # ---- G3 归档拼接
    if not problems:
        concat = "".join(volume_body(ARCHIVE_DIR / Path(v["path"]).name) for v in vols)
        got_md5, got_lines = md5_text(concat), nlines(concat)
        want_md5 = manifest.get("archived_body_md5")
        want_lines = manifest.get("archived_body_lines")
        if got_md5 == want_md5 and got_lines == want_lines:
            record("G3", "OK", f"拼接 {got_lines} 行 / md5 {got_md5[:12]}… 与基准一致")
        else:
            record(
                "G3",
                "FAIL",
                f"拼接基准不符：got md5={got_md5} lines={got_lines} / 基准 md5={want_md5} lines={want_lines}",
            )
    else:
        record("G3", "SKIP", "G2 未通过，跳过拼接校验")

    # ---- G4 索引头锚点
    got_head_md5, got_head_lines = md5_text(regions.head), nlines(regions.head)
    if got_head_md5 == manifest.get("head_md5") and got_head_lines == manifest.get("head_lines"):
        record("G4", "OK", f"索引头 {got_head_lines} 行 / md5 {got_head_md5[:12]}… 与锚点一致")
    else:
        record(
            "G4",
            "FAIL",
            "索引头与锚点不符（若你**有意**改了索引头正文，跑 "
            "`python3 memory/tools/roll_memory.py --rebuild-manifest` 重锚；否则说明索引头被误改/丢行）",
        )

    # ---- G5 活区一致
    body_base = nlines(regions.head_pre + regions.nav + regions.head_post) + 1
    live_sections, preamble = parse_sections(regions.body, base_line=body_base)
    got_live_md5, got_live_lines = md5_text(regions.body), nlines(regions.body)
    g5: list[str] = []
    if got_live_md5 != manifest.get("live_md5"):
        g5.append(f"活区 md5 不符：got={got_live_md5} 基准={manifest.get('live_md5')}")
    if got_live_lines != manifest.get("live_lines"):
        g5.append(f"活区行数不符：got={got_live_lines} 基准={manifest.get('live_lines')}")
    want_live = [(s["label"], s["start_line"]) for s in manifest.get("live_sections", [])]
    got_live = [(s["label"], s["start_line"]) for s in live_sections]
    if got_live != want_live:
        g5.append(f"活区章节清单不符：got={got_live} 基准={want_live}")
    if preamble.strip():
        g5.append("BODY 区第一个 `## §N` 之前有多余内容（preamble 非空）")
    record("G5", "FAIL" if g5 else "OK", "；".join(g5) or f"活区 {got_live_lines} 行 / {len(live_sections)} 节，与基准一致")

    # ---- G6 §6.2 索引
    rows = parse_nav_rows(regions.nav)
    g6: list[str] = []
    seen: dict[str, int] = {}
    for row in rows:
        seen[row["label"]] = seen.get(row["label"], 0) + 1
        path = MEMORY_MD if row["file"] == "memory.md" else MEMORY_MD.parent / row["file"]
        if not path.is_file():
            g6.append(f"§{row['label']} 索引指向不存在的文件：{row['file']}")
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        if not (1 <= row["line"] <= len(lines)):
            g6.append(f"§{row['label']} 索引行号越界：{row['file']}:{row['line']}")
            continue
        line = lines[row["line"] - 1]
        m = SEC_RE.match(line)
        if not m or m.group(1) != row["label"]:
            g6.append(f"§{row['label']} 索引未解析到标题行：{row['file']}:{row['line']} 实际={line[:40]!r}")
    dup = sorted(k for k, v in seen.items() if v > 1)
    if dup:
        g6.append(f"§ 编号重复：{dup}")
    expected = {s["label"] for v in vols for s in v.get("sections", [])} | {s["label"] for s in live_sections}
    missing = sorted(expected - set(seen), key=int)
    extra = sorted(set(seen) - expected, key=int)
    if missing:
        g6.append(f"§6.2 缺行（章节存在但未登记）：{missing}")
    if extra:
        g6.append(f"§6.2 多行（登记了不存在的章节）：{extra}")
    record("G6", "FAIL" if g6 else "OK", "；".join(g6) or f"{len(rows)} 条索引全部可解析且全覆盖")

    # ---- G7 活区行数
    if got_live_lines > LIVE_MAX_LINES:
        record("G7", "WARN", f"活区 {got_live_lines} 行 > LIVE_MAX_LINES={LIVE_MAX_LINES}；跑 python3 memory/tools/roll_memory.py")
    else:
        record("G7", "OK", f"活区 {got_live_lines} 行 ≤ {LIVE_MAX_LINES}")

    return emit(results, as_json)


def emit(results: list[dict], as_json: bool) -> int:
    failed = [r for r in results if r["status"] == "FAIL"]
    warned = [r for r in results if r["status"] == "WARN"]
    if as_json:
        print(json.dumps({"results": results, "fail": len(failed), "warn": len(warned)}, ensure_ascii=False, indent=2))
    else:
        print("== check_memory ==")
        for r in results:
            print(f"  [{r['status']:<4}] {r['gate']}  {r['detail']}")
        print()
        if failed:
            print(f"❌ {len(failed)} 个闸门 FAIL")
        elif warned:
            print(f"⚠️  全绿但有 {len(warned)} 个 WARN")
        else:
            print("✅ 记忆库全绿（零丢失 + 结构自洽）")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
