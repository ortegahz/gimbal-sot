"""gimbal-sot 记忆库公共解析 / 摘要工具（`check_memory.py` 与 `roll_memory.py` 共用）。

体系约定（与 `memory/README.md` 一致）：

    memory.md = 索引头 + NAV 自动块 + BODY 活章
      <!-- ===== NAV AUTO-GENERATED START ===== -->   … §6.1 / §6.2 两张表 …
      <!-- ===== NAV AUTO-GENERATED END ===== -->
      <!-- ===== MEMORY BODY START ===== -->          … ## §N（YYYY-MM-DD）· 标题 …
      <!-- ===== MEMORY BODY END ===== -->

    archive/NN_主档正文_§a-b_<起>-<止>.md = 归档卷（**只增不改**），卷首 5 行 HTML 注释。
    archive/_roll_manifest.json                    = 零丢失基准（逐卷 md5 + 拼接基准 + 活区/索引头锚点）。

所有 md5 都对 **文本内容（utf-8）** 取；归档卷另存 **文件字节 md5**（含卷首注释，改一个字节即被抓）。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

MEMORY_DIR = Path(__file__).resolve().parent.parent
MEMORY_MD = MEMORY_DIR / "memory.md"
ARCHIVE_DIR = MEMORY_DIR / "archive"
MANIFEST = ARCHIVE_DIR / "_roll_manifest.json"

NAV_START = "<!-- ===== NAV AUTO-GENERATED START ===== -->"
NAV_END = "<!-- ===== NAV AUTO-GENERATED END ===== -->"
BODY_START = "<!-- ===== MEMORY BODY START ===== -->"
BODY_END = "<!-- ===== MEMORY BODY END ===== -->"

LIVE_MAX_LINES = 1500      # 活区上限：超过就该跑 roll_memory.py
VOLUME_TARGET_LINES = 2500  # 单卷目标行数（只影响切多少节，**绝不把一节劈成两半**）
VOLUME_HEADER_LINES = 5     # 卷首 HTML 注释行数

SEC_RE = re.compile(r"^##\s+§\s*(\d+)")
DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
VOLUME_NAME_RE = re.compile(r"^(\d{2})_主档正文_§([0-9]+)-([0-9]+)_(\d{8})-(\d{8})\.md$")


# --------------------------------------------------------------------------- 摘要
def md5_text(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def md5_file(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- memory.md 分区
class Regions:
    """memory.md 的五个分区（都保留原始换行，便于无损拼回）。"""

    def __init__(self, text: str) -> None:
        self.text = text
        self.ok = True
        self.errors: list[str] = []

        def locate(marker: str) -> int:
            idx = text.find(marker)
            if idx < 0:
                self.ok = False
                self.errors.append(f"缺少标记：{marker}")
            elif text.count(marker) != 1:
                self.ok = False
                self.errors.append(f"标记出现 {text.count(marker)} 次（必须恰好 1 次）：{marker}")
            return idx

        i_nav_s = locate(NAV_START)
        i_nav_e = locate(NAV_END)
        i_body_s = locate(BODY_START)
        i_body_e = locate(BODY_END)
        if not self.ok:
            self.head_pre = self.nav = self.head_post = self.body = self.tail = ""
            return

        def end_of_line(i: int) -> int:
            j = text.find("\n", i)
            return len(text) if j < 0 else j + 1

        if not (i_nav_s < i_nav_e < i_body_s < i_body_e):
            self.ok = False
            self.errors.append("标记顺序错误（应为 NAV_START < NAV_END < BODY_START < BODY_END）")
            self.head_pre = self.nav = self.head_post = self.body = self.tail = ""
            return

        # head_pre = NAV_START 之前的全部内容（**不含** START 标记行，否则重建时会重复）
        # nav      = START 标记行 ~ END 标记行（含两端）
        self.head_pre = text[:i_nav_s]
        self.nav = text[i_nav_s : end_of_line(i_nav_e)]
        self.head_post = text[end_of_line(i_nav_e) : end_of_line(i_body_s)]
        self.body = text[end_of_line(i_body_s) : i_body_e]
        self.tail = text[i_body_e:]

    # 索引头锚点 = NAV 自动块之外的两段（NAV 块本身由脚本重建，不进锚点）
    @property
    def head(self) -> str:
        return self.head_pre + self.head_post

    def rebuild(self, nav: str) -> str:
        return self.head_pre + nav + self.head_post + self.body + self.tail


def nlines(text: str) -> int:
    return text.count("\n")


# --------------------------------------------------------------------------- 章节解析
def parse_sections(text: str, base_line: int = 1) -> tuple[list[dict], str]:
    """把一段文本切成 § 章节。

    切点只落在 `## §N` 标题行之前；非 § 的 `## ` 标题留在当前节内（**绝不把一节劈成两半**）。
    `base_line` = 该文本第 1 行在所属文件里的行号（1 起）。
    返回 (sections, preamble)；preamble = 第一个 § 标题之前的内容（正常应为空）。
    """
    lines = text.splitlines(keepends=True)
    starts: list[int] = []
    for i, line in enumerate(lines):
        if SEC_RE.match(line):
            starts.append(i)
    if not starts:
        return [], text

    sections: list[dict] = []
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(lines)
        heading = lines[s].rstrip("\n")
        m = SEC_RE.match(heading)
        label = m.group(1) if m else "?"
        sections.append(
            {
                "label": label,
                "heading": heading,
                "title": short_title(heading),
                "start_line": base_line + s,
                "lines": e - s,
                "text": "".join(lines[s:e]),
            }
        )
    preamble = "".join(lines[: starts[0]])
    return sections, preamble


def short_title(heading: str, limit: int = 60) -> str:
    """从标题行取「简标题」：去掉 `## `、`§N（日期）· ` 前缀，截断到 limit。"""
    t = heading.lstrip("#").strip()
    t = re.sub(r"^§\s*\d+\s*", "", t)
    t = re.sub(r"^[（(][^）)]*[）)]\s*", "", t)
    t = re.sub(r"^·\s*", "", t)
    t = t.replace("|", "/").strip()
    return t if len(t) <= limit else t[: limit - 1] + "…"


def section_date(section: dict) -> str:
    m = DATE_RE.search(section["heading"])
    return m.group(0).replace("-", "") if m else "00000000"


# --------------------------------------------------------------------------- 归档卷
def volume_files() -> list[Path]:
    if not ARCHIVE_DIR.is_dir():
        return []
    return sorted(p for p in ARCHIVE_DIR.glob("*.md") if p.is_file())


def volume_body(path: Path) -> str:
    """卷正文 = 去掉卷首 VOLUME_HEADER_LINES 行注释后的内容。"""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    return "".join(lines[VOLUME_HEADER_LINES:])


def volume_header(vol: str, sec_range: str, date_from: str, date_to: str, origin: str) -> str:
    return (
        "<!-- ============================================================ -->\n"
        f"<!-- 主档正文分卷 {vol} ｜ §{sec_range} ｜ {date_from} ~ {date_to} ｜ {origin} -->\n"
        "<!-- 由 `memory/tools/roll_memory.py` 从 `memory.md` 切出；本卷只增不改。 -->\n"
        "<!-- 零丢失校验：python3 memory/tools/check_memory.py -->\n"
        "<!-- ============================================================ -->\n"
    )


# --------------------------------------------------------------------------- manifest
def load_manifest() -> dict:
    if not MANIFEST.is_file():
        return {}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save_manifest(manifest: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- NAV 块
def build_nav(volumes: list[dict], live_sections: list[dict]) -> str:
    out: list[str] = [NAV_START, ""]
    out.append("### 6.1 主档正文分卷索引（`memory/archive/`）")
    out.append("")
    if volumes:
        out.append("| 卷 | §区间 | 日期区间 | 归档文件 | 正文行数 | 章节数 |")
        out.append("|:--|:--|:--|:--|--:|--:|")
        for v in volumes:
            out.append(
                f"| {v['vol']} | {v['sec_range']} | {v['date_from']} ~ {v['date_to']} "
                f"| `{v['path']}` | {v['lines']} | {v['sec_count']} |"
            )
    else:
        out.append("（暂无归档卷；活章在 `memory.md` 的 BODY 区，见 §6.2）")
    out.append("")
    out.append("### 6.2 主档正文全量章节索引（§编号 → 文件 + 行号）")
    out.append("")
    out.append("| § | 标题（简） | 文件 | 起始行 |")
    out.append("|:--|:--|:--|--:|")
    rows: list[tuple[int, str]] = []
    for v in volumes:
        for s in v["sections"]:
            rows.append((int(s["label"]), f"| §{s['label']} | {s['title']} | `{v['path']}` | {s['local_line']} |"))
    for s in live_sections:
        rows.append((int(s["label"]), f"| §{s['label']} | {s['title']} | `memory.md` | {s['start_line']} |"))
    for _, row in sorted(rows, key=lambda r: r[0]):
        out.append(row)
    out.append("")
    out.append(NAV_END)
    out.append("")
    return "\n".join(out)


NAV_ROW_RE = re.compile(r"^\|\s*§(\d+)\s*\|\s*(.*?)\s*\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*$")


def parse_nav_rows(nav: str) -> list[dict]:
    rows: list[dict] = []
    for line in nav.splitlines():
        m = NAV_ROW_RE.match(line.strip())
        if m:
            rows.append({"label": m.group(1), "title": m.group(2), "file": m.group(3), "line": int(m.group(4))})
    return rows
