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


def main():
    if not os.path.exists(README):
        log("README.md 不存在，跳过")
        return
    text = open(README, encoding="utf-8").read()
    orig = text
    stats = collect_stats()
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")

    # 1) 顶部「数据刷新」日期
    text = re.sub(
        r"(整理时间：\d{4}-\d{2}-\d{2}\s*·\s*数据刷新：)\d{4}-\d{2}-\d{2}",
        lambda m: m.group(1) + today,
        text,
    )
    if "数据刷新：" not in text:
        text = re.sub(
            r"(整理时间：\d{4}-\d{2}-\d{2})",
            lambda m: m.group(1) + " · 数据刷新：" + today,
            text,
            count=1,
        )

    # 2) 多源合并表「说明」列 star 数（逐行处理，避免误伤标点）
    lines = text.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        for name, key in SOURCE_STAR_REPOS.items():
            info = stats.get(key)
            if not info or info["stars"] is None:
                continue
            prefix = f"| **{name}** | "
            if not line.startswith(prefix):
                continue
            m = re.match(r"^(\| \*\*" + re.escape(name) + r"\*\* \| \d+ \| )", line)
            if not m:
                continue
            head, desc = line[:m.end()], line[m.end():]
            stars_tag = str(info["stars"]) + "★"
            if re.match(r"^\d+★，?", desc):
                desc = re.sub(r"^\d+★，?", stars_tag + "，", desc)
            else:
                desc = stars_tag + "，" + desc
            lines[idx] = head + desc
    text = "".join(lines)

    # 3) 去重后合计 / 原始条目数
    if os.path.exists(DATA):
        try:
            data = json.load(open(DATA, encoding="utf-8"))
            total = data.get("total")
            raw = sum(data.get("sources", {}).values())
            if isinstance(total, int):
                text = re.sub(
                    r"(去重后合计 \*\*)\d+( 款\*\*（原始 )\d+( 条)",
                    lambda m: f"{m.group(1)}{total}{m.group(2)}{raw}{m.group(3)}",
                    text,
                )
        except Exception as e:
            log("读取 directory.json 失败: " + str(e))

    # 4) GitHub 玩法仓库精选表 star 数
    for name, info in stats.items():
        if info["stars"] is None:
            continue
        pat = r"^(\| \[" + re.escape(name) + r"\]\(https://github\.com/" + re.escape(name) + r"\) \| )(\d+|—)( \|)"
        text = re.sub(pat, lambda m, s=str(info["stars"]): m.group(1) + s + m.group(3),
                      text, flags=re.M)

    # 5) fengyiqicoder 作品 / 视频演示数（从其仓库 description 解析）
    fy = stats.get("fengyiqicoder/awesome-gpt-6.3-astra")
    if fy:
        m = re.search(r"(\d+)\s+live works\s*\+\s*(\d+)\s+video demos", fy["description"])
        if m:
            live, videos = m.group(1), m.group(2)
            text = re.sub(
                r"(\| \[fengyiqicoder/awesome-gpt-6\.3-astra\]\([^)]+\) \| \d+ \| )\d+ 个作品 \+ \d+ 个视频演示",
                lambda mm: mm.group(1) + f"{live} 个作品 + {videos} 个视频演示",
                text,
            )

    if text == orig:
        log("README 统计已是最新，无需改动")
        return
    if DRY_RUN:
        log("[DRY_RUN] README 有更新但未写盘")
        return
    with open(README, "w", encoding="utf-8") as f:
        f.write(text)
    log("README 统计已刷新（star / 去重总数 / 日期）")


if __name__ == "__main__":
    main()
