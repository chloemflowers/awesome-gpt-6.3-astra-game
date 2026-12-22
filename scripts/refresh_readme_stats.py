#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
README 统计数据自动刷新脚本
============================================================
由 .github/workflows/auto-collect.yml 在每日同步后调用，刷新：
  1. 顶部「数据刷新」日期
  2. 多源合并表各上游的实时 star 数
  3. 「去重后合计 N 款（原始 M 条）」—— 取自 directory/directory.json
  4. 「GitHub 玩法仓库精选」表中各仓库的实时 star 数
  5. fengyiqicoder 条目的作品 / 视频演示数 —— 取自其仓库 description

设计原则：任一 GitHub API 查询失败时保留原数字，不把 README 写坏；
仅在内容确实变化时写回文件。
"""
import os
import re
import json
import time
import urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
DATA = os.path.join(ROOT, "directory", "directory.json")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
DRY_RUN = os.environ.get("DRY_RUN", "0") == "1"

# 多源合并表「说明」列中标注 star 的仓库
SOURCE_STAR_REPOS = {
    "flowith-ai/awesome-gpt-6.3-astra": "flowith-ai/awesome-gpt-6.3-astra",
    "momozi1996/awesome-gpt-6.3-astra-games": "momozi1996/awesome-gpt-6.3-astra-games",
    "fengyiqicoder/awesome-gpt-6.3-astra": "fengyiqicoder/awesome-gpt-6.3-astra",
}

# 需要查询 star 的仓库（含精选表与多源表）
REPOS = [
    "flowith-ai/awesome-gpt-6.3-astra",
    "momozi1996/awesome-gpt-6.3-astra-games",
    "fengyiqicoder/awesome-gpt-6.3-astra",
    "JackChen-me/awesome-gpt-6.3-astra-games",
    "w1379/Edinburgh-Through-the-Lens",
    "BeatAPI/awesome-3d-prompts",
    "cheercheung/awesome-gpt-6-3-astra-guide-and-use-cases",
    "VR-Jobs/ChatGPT-6.3-Astra-1000-Video-Prompts",
    "carpentry-liu/awesome-astra-3d",
    "anstapnever/astra-animation-styles",
    "BeatAPI/awesome-gpt-6-3-astra-prompts",
    "yangzhou-chaofan/awesome-gpt6-astra-game-prompts",
    "Orkas-AI/Orkas-VideoStudio",
]


def log(msg):
    print("[readme-stats]", msg, flush=True)


def fetch_repo(full_name):
    url = "https://api.github.com/repos/" + full_name
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "astra-readme-stats/1.0",
    }
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)


def collect_stats():
    stats = {}
    for name in REPOS:
        try:
            d = fetch_repo(name)
            stats[name] = {
                "stars": d.get("stargazers_count"),
                "description": d.get("description") or "",
            }
        except Exception as e:
            log(f"跳过 {name}: {e}")
        time.sleep(0.15)
    return stats


def refresh_file(path, stats, today, total, raw):
    """Refresh one README variant (Chinese / English / any future language)."""
    text = open(path, encoding="utf-8").read()
    orig = text
    is_en = os.path.basename(path) != "README.md"

    # 1) 顶部「数据刷新」日期（6 种语言兼容）
    DATE_PATTERNS = [
        r"(整理时间：\d{4}-\d{2}-\d{2}\s*·\s*数据刷新：)\d{4}-\d{2}-\d{2}",
        r"(整理時間：\d{4}-\d{2}-\d{2}\s*·\s*資料更新：)\d{4}-\d{2}-\d{2}",
        r"(Curated:\s*\d{4}-\d{2}-\d{2}\s*·\s*Stats refreshed:\s*)\d{4}-\d{2}-\d{2}",
        r"(収集日：\d{4}-\d{2}-\d{2}\s*·\s*データ更新：)\d{4}-\d{2}-\d{2}",
        r"(수집일：\d{4}-\d{2}-\d{2}\s*·\s*업데이트：)\d{4}-\d{2}-\d{2}",
        r"(Curado:\s*\d{4}-\d{2}-\d{2}\s*·\s*Actualizado:\s*)\d{4}-\d{2}-\d{2}",
    ]
    for pat in DATE_PATTERNS:
        text = re.sub(pat, lambda m: m.group(1) + today, text)

    # 2) 多源合并表「说明」列 star 数（逐行处理，兼容中英文标点）
    lines = text.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        for name, key in SOURCE_STAR_REPOS.items():
            info = stats.get(key)
            if not info or info["stars"] is None:
                continue
            m = re.match(r"^(\| \*\*" + re.escape(name) + r"\*\* \| \d+ \| )", line)
            if not m:
                continue
            head, desc = line[:m.end()], line[m.end():]
            stars_tag = str(info["stars"]) + "★"
            sm = re.match(r"^(\d+)★([，,]?\s*)", desc)
            if sm:
                desc = stars_tag + sm.group(2) + desc[sm.end():]
            else:
                desc = stars_tag + (", " if is_en else "，") + desc
            lines[idx] = head + desc
    text = "".join(lines)

    # 3) 去重后合计 / 原始条目数（6 种语言兼容）
    if isinstance(total, int):
        TOTAL_PATTERNS = [
            r"(去重后合计 \*\*)\d+( 款\*\*（原始 )\d+( 条)",
            r"(去重後合計 \*\*)\d+( 款\*\*（原始 )\d+( 條)",
            r"(\*\*)\d+( games\*\* after deduplication \()\d+( raw entries)",
            r"(重複除去後 \*\*)\d+( 款\*\*（元データ )\d+( 件)",
            r"(중복 제거 후 \*\*)\d+(개\*\*\(원본 )\d+(건)",
            r"(\*\*)\d+( juegos\*\* tras deduplicación \()\d+( entradas originales)",
        ]
        for pat in TOTAL_PATTERNS:
            text = re.sub(pat, lambda m: f"{m.group(1)}{total}{m.group(2)}{raw}{m.group(3)}", text)

    # 4) GitHub 玩法仓库精选表 star 数
    for name, info in stats.items():
        if info["stars"] is None:
            continue
        pat = r"^(\| \[" + re.escape(name) + r"\]\(https://github\.com/" + re.escape(name) + r"\) \| )(\d+|—)( \|)"
        text = re.sub(pat, lambda m, s=str(info["stars"]): m.group(1) + s + m.group(3),
                      text, flags=re.M)

    # 5) fengyiqicoder 作品 / 视频演示数（6 种语言兼容）
    fy = stats.get("fengyiqicoder/awesome-gpt-6.3-astra")
    if fy:
        m = re.search(r"(\d+)\s+live works\s*\+\s*(\d+)\s+video demos", fy["description"])
        if m:
            live, videos = m.group(1), m.group(2)
            FENGYI_PATTERNS = [
                (r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+ 个作品 \+ \d+ 个视频演示",
                 f"{live} 个作品 + {videos} 个视频演示"),
                (r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+ 個作品 \+ \d+ 個影片演示",
                 f"{live} 個作品 + {videos} 個影片演示"),
                (r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+ live works \+ \d+ video demos",
                 f"{live} live works + {videos} video demos"),
                (r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+ 作品 \+ \d+ 動画デモ",
                 f"{live} 作品 + {videos} 動画デモ"),
                (r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+개 작품 \+ \d+개 영상 데모",
                 f"{live}개 작품 + {videos}개 영상 데모"),
                (r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+ obras publicadas \+ \d+ demos de vídeo",
                 f"{live} obras publicadas + {videos} demos de vídeo"),
            ]
            for pat, repl in FENGYI_PATTERNS:
                text = re.sub(pat, lambda mm, r=repl: mm.group(1) + r, text)

    if text == orig:
        log(f"{os.path.basename(path)} 已是最新")
        return False
    if not DRY_RUN:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    log(f"{os.path.basename(path)} 统计已刷新" + (" [DRY_RUN]" if DRY_RUN else ""))
    return True


def main():
    import glob
    files = sorted(glob.glob(os.path.join(ROOT, "README*.md")))
    if not files:
        log("未找到 README 文件，跳过")
        return
    stats = collect_stats()
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    total, raw = None, None
    if os.path.exists(DATA):
        try:
            data = json.load(open(DATA, encoding="utf-8"))
            total = data.get("total")
            raw = sum(data.get("sources", {}).values())
        except Exception as e:
            log("读取 directory.json 失败: " + str(e))
    changed = 0
    for p in files:
        if refresh_file(p, stats, today, total, raw):
            changed += 1
    log(f"共处理 {len(files)} 个语言版本，{changed} 个有更新")


if __name__ == "__main__":
    main()
