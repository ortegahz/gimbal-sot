#!/usr/bin/env python3
"""gimbal-sot 记忆库滚动归档 + manifest 重建（**幂等**）。

用法：
    python3 memory/tools/roll_memory.py                     # 执行滚动（活区未超窗 ⇒ 什么都不做）
    python3 memory/tools/roll_memory.py --dry               # 只打印计划，不写盘
    python3 memory/tools/roll_memory.py --rebuild-manifest  # 从磁盘现状重算 NAV 块 + manifest
    python3 memory/tools/roll_memory.py --check             # 等价于 check_memory.py

退出码：0 成功 / 无需滚动 ｜ 1 失败 ｜ 2 用法错误

滚动规则（与 `memory/README.md` 一致）：
  * 活区行数 > LIVE_MAX_LINES 才动；否则**幂等空转**。
  * 从最旧的章节开始搬，直到剩余活区 ≤ LIVE_MAX_LINES；
    单卷尽量 ≤ VOLUME_TARGET_LINES，但**绝不把一节劈成两半**（一节再大也整节搬）。
  * 切点只落在 `## §N` 标题行之前；归档卷**只增不改**。
  * 搬完重建 §6 导航表（6.1 分卷索引 + 6.2 全量章节索引）并刷新 manifest。

`--rebuild-manifest` 用于「你**有意**改过索引头正文或活区」之后重锚：
它只重算 NAV 块与 manifest 的锚点字段，**不搬任何章节**。
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _memlib import (  # noqa: E402
    ARCHIVE_DIR,
    LIVE_MAX_LINES,
    MEMORY_MD,
    VOLUME_HEADER_LINES,
    VOLUME_NAME_RE,
    VOLUME_TARGET_LINES,
    Regions,
    build_nav,
    load_manifest,
    md5_file,
    md5_text,
    nlines,
    parse_sections,
    save_manifest,
    section_date,
    volume_body,
    volume_files,
    volume_header,
)


def _live_with_base(body: str, base: int) -> list[dict]:
    secs, _ = parse_sections(body, base_line=1)
    return [dict(s, start_line=base + s["start_line"] - 1) for s in secs]


def _stable_nav(regions: Regions, volumes: list[dict], body: str) -> tuple[str, list[dict]]:
    """NAV 块自身会改变行数 ⇒ 活区起始行号依赖 NAV；迭代到不动点。"""
    nav = build_nav(volumes, _live_with_base(body, 1))
    live: list[dict] = []
    for _ in range(12):
        base = nlines(regions.head_pre + nav + regions.head_post) + 1
        live = _live_with_base(body, base)
        new_nav = build_nav(volumes, live)
        if new_nav == nav:
            return nav, live
        nav = new_nav
    return nav, live


def _volume_entry(path: Path) -> dict:
    """从磁盘上的一个归档卷重建 manifest 条目。"""
    m = VOLUME_NAME_RE.match(path.name)
    if not m:
        raise SystemExit(f"[FATAL] 卷名不符合 NN_主档正文_§a-b_起-止.md：{path.name}")
    body = volume_body(path)
    secs, _ = parse_sections(body, base_line=VOLUME_HEADER_LINES + 1)
    return {
        "vol": m.group(1),
        "name": path.name,
        "path": f"archive/{path.name}",
        "sec_range": f"{m.group(2)}-{m.group(3)}",
        "date_from": m.group(4),
        "date_to": m.group(5),
        "lines": nlines(body),
        "sec_count": len(secs),
        "header_lines": VOLUME_HEADER_LINES,
        "md5": md5_file(path),
        "sections": [
            {"label": s["label"], "title": s["title"], "heading": s["heading"], "local_line": s["start_line"]}
            for s in secs
        ],
    }


def _manifest_from_state(regions: Regions, volumes: list[dict], body: str, nav: str, live: list[dict]) -> dict:
    concat = "".join(volume_body(ARCHIVE_DIR / v["name"]) for v in volumes)
    head = regions.head_pre + regions.head_post
    return {
        "version": 1,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "head_md5": md5_text(head),
        "head_lines": nlines(head),
        "live_md5": md5_text(body),
        "live_lines": nlines(body),
        "live_sections": [
            {"label": s["label"], "title": s["title"], "heading": s["heading"], "start_line": s["start_line"]}
            for s in live
        ],
        "archived_body_md5": md5_text(concat),
        "archived_body_lines": nlines(concat),
        "volumes": volumes,
    }


def _write_memory(regions: Regions, nav: str, body: str) -> None:
    MEMORY_MD.write_text(regions.head_pre + nav + regions.head_post + body + regions.tail, encoding="utf-8")


def main() -> int:
    args = set(sys.argv[1:])
    known = {"--dry", "--rebuild-manifest", "--check"}
    if args - known or len(args) > 1:
        print("用法：python3 memory/tools/roll_memory.py [--dry | --rebuild-manifest | --check]", file=sys.stderr)
        return 2

    if "--check" in args:
        import check_memory  # noqa: PLC0415

        sys.argv = ["check_memory.py"]
        return check_memory.main()

    text = MEMORY_MD.read_text(encoding="utf-8")
    regions = Regions(text)
    if not regions.ok:
        print("[FATAL] memory.md 结构标记有问题：" + "；".join(regions.errors), file=sys.stderr)
        return 1

    dry = "--dry" in args
    rebuild = "--rebuild-manifest" in args
    body = regions.body
    live_lines = nlines(body)
    sections, preamble = parse_sections(body, base_line=1)
    if preamble.strip():
        print("[FATAL] BODY 区第一个 `## §N` 之前有多余内容，先手工清理再滚动", file=sys.stderr)
        return 1

    volumes = [_volume_entry(p) for p in volume_files()]

    # ---------------- --rebuild-manifest：只重锚，不搬章节
    if rebuild:
        nav, live = _stable_nav(regions, volumes, body)
        manifest = _manifest_from_state(regions, volumes, body, nav, live)
        if dry:
            print(f"[dry] 将重写 NAV 块（{len(volumes)} 卷 / {len(live)} 活章）并刷新 manifest")
            return 0
        _write_memory(regions, nav, body)
        save_manifest(manifest)
        print(f"✅ 已重建 NAV + manifest：{len(volumes)} 卷 / 活区 {live_lines} 行 / {len(live)} 章")
        print("   接着跑：python3 memory/tools/check_memory.py")
        return 0

    # ---------------- 滚动计划
    if live_lines <= LIVE_MAX_LINES:
        print(f"无需滚动：活区 {live_lines} 行 ≤ LIVE_MAX_LINES={LIVE_MAX_LINES}（幂等空转）")
        return 0

    move: list[dict] = []
    vol_lines = 0
    for s in sections:
        remaining = live_lines - sum(x["lines"] for x in move)
        if remaining <= LIVE_MAX_LINES:
            break
        if vol_lines and vol_lines + s["lines"] > VOLUME_TARGET_LINES:
            break
        move.append(s)
        vol_lines += s["lines"]
    if not move:
        print("[FATAL] 计划为空（第一节就超过单卷目标且无法整节搬？），请人工检查", file=sys.stderr)
        return 1

    next_vol = max([int(v["vol"]) for v in volumes], default=0) + 1
    sec_range = f"{move[0]['label']}-{move[-1]['label']}"
    d_from, d_to = section_date(move[0]), section_date(move[-1])
    name = f"{next_vol:02d}_主档正文_§{sec_range}_{d_from}-{d_to}.md"
    header = volume_header(f"{next_vol:02d}", sec_range, d_from, d_to, "原活区章节")
    vol_body = "".join(s["text"] for s in move)
    if not vol_body.endswith("\n"):
        vol_body += "\n"

    moved_labels = {s["label"] for s in move}
    new_body = "".join(s["text"] for s in sections if s["label"] not in moved_labels)

    print("== roll_memory 计划 ==")
    print(f"  活区 {live_lines} 行 > {LIVE_MAX_LINES}；搬走 §{sec_range}（{len(move)} 节 / {vol_lines} 行）")
    print(f"  新卷 archive/{name}")
    print(f"  搬后活区 {nlines(new_body)} 行 / {len(sections) - len(move)} 章")
    if dry:
        print("[dry] 未写盘")
        return 0

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    vol_path = ARCHIVE_DIR / name
    if vol_path.exists():
        print(f"[FATAL] 目标卷已存在（归档只增不改）：{vol_path}", file=sys.stderr)
        return 1
    vol_path.write_text(header + vol_body, encoding="utf-8")

    volumes.append(_volume_entry(vol_path))
    nav, live = _stable_nav(regions, volumes, new_body)
    _write_memory(regions, nav, new_body)
    save_manifest(_manifest_from_state(regions, volumes, new_body, nav, live))
    print(f"✅ 已滚动：archive/{name}（{len(move)} 节）+ NAV/manifest 已刷新")
    print("   接着跑：python3 memory/tools/check_memory.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
