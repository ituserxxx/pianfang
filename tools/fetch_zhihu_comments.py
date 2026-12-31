#!/usr/bin/env python3
"""抓取知乎回答下的全部主评论及评论内的回复（子评论）。

回答: https://www.zhihu.com/question/371634287/answer/2984104837
主评论流(按热度/时间混合): https://www.zhihu.com/api/v4/answers/{answer_id}/comments
子评论(回复): https://api.zhihu.com/comments/{comment_id}/child_comments

说明：知乎对未登录访问设置了分页上限（单序列最多 420 条），
因此脚本使用多种排序变体扩大覆盖，并对每条已发现评论展开其回复。
如需 100% 全量，请配置已登录 Cookie（--cookie 或环境变量 ZHIHU_COOKIE）。

支持断点续传：进度实时写入 data/*.jsonl，重复运行会跳过已抓取的记录。
"""

import argparse
import json
import os
import random
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ANSWER_ID = "2984104837"
QUESTION_ID = "371634287"
REFERER = f"https://www.zhihu.com/question/{QUESTION_ID}/answer/{ANSWER_ID}"
MAIN_API = f"https://www.zhihu.com/api/v4/answers/{ANSWER_ID}/comments"
CHILD_API = "https://api.zhihu.com/comments/{comment_id}/child_comments"
PAGE_SIZE = 20

# 多排序组合突破匿名 420 条单序列上限
SORT_VARIANTS = [
    "",
    "order=created",
    "order=updated",
    "featured=false",
    "featured=true",
    "order=created&featured=false",
]

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": REFERER,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

WRITE_LOCK = threading.Lock()
STATS = {"main_req": 0, "child_req": 0, "retry": 0, "failed": 0}


def make_headers(cookie):
    h = dict(BASE_HEADERS)
    if cookie:
        h["Cookie"] = cookie
    return h


def fetch_json(url, headers, max_retries=8):
    """带指数退避的 JSON 请求，自动处理知乎频控。"""
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if "error" in data:
                err = data["error"]
                msg = err.get("message", "")
                code = err.get("code")
                if err.get("need_login") or code == 40353:
                    raise RuntimeError(f"知乎要求登录或触发风控: {msg} (code={code})")
                raise RuntimeError(f"接口异常: {msg} (code={code})")
            return data
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            STATS["retry"] += 1
            wait = min(2 ** attempt, 20) + random.uniform(0, 1)
            print(f"[retry {attempt + 1}/{max_retries}] {type(exc).__name__}: {exc} -> {wait:.1f}s", flush=True)
            time.sleep(wait)
        except RuntimeError:
            STATS["retry"] += 1
            wait = min(2 ** attempt, 20) + random.uniform(0, 1)
            print(f"[retry {attempt + 1}/{max_retries}] 接口受限 -> {wait:.1f}s", flush=True)
            time.sleep(wait)
    STATS["failed"] += 1
    return None


def append_jsonl(path, records):
    with WRITE_LOCK:
        with open(path, "a", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return out


def load_done(path):
    if not os.path.exists(path):
        return set()
    with open(path, "r", encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def mark_done(path, key):
    with WRITE_LOCK:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}\n")


def fetch_main_comments(data_dir, headers):
    path = os.path.join(data_dir, "main_comments.jsonl")
    done_path = os.path.join(data_dir, "main_variants_done.txt")
    # 配置登录 Cookie 后重新走各排序序列，尝试突破匿名 420 条上限
    done = set() if "Cookie" in headers else load_done(done_path)
    seen = {c["id"] for c in load_jsonl(path)}
    totals = None

    for variant in SORT_VARIANTS:
        if variant in done:
            continue
        offset = 0
        v_count = 0
        while True:
            sep = "&" if variant else ""
            url = f"{MAIN_API}?limit={PAGE_SIZE}&offset={offset}{sep}{variant}"
            data = fetch_json(url, headers)
            if data is None:
                raise RuntimeError(f"主评论变体 '{variant}' offset={offset} 抓取失败，可重跑续传")
            batch = data.get("data", [])
            paging = data.get("paging", {})
            totals = paging.get("totals", totals)
            STATS["main_req"] += 1
            fresh = [c for c in batch if c["id"] not in seen]
            for c in fresh:
                seen.add(c["id"])
            if fresh:
                append_jsonl(path, fresh)
            v_count += len(fresh)
            offset += PAGE_SIZE
            limit_reached = "Cookie" not in headers and offset >= 420
            if not batch or paging.get("is_end") or limit_reached:
                break
            time.sleep(0.12)
        mark_done(done_path, variant)
        print(f"[main] variant='{variant or 'default'}' 新增 {v_count} 条，累计 {len(seen)}/{totals}", flush=True)
    return load_jsonl(path), totals


def fetch_child_tree(main_id, headers, seen_child_ids):
    """抓取某条评论下的全部子回复（含分页）。"""
    collected = []
    offset = 0
    while True:
        url = CHILD_API.format(comment_id=main_id) + f"?limit={PAGE_SIZE}&offset={offset}"
        data = fetch_json(url, headers)
        STATS["child_req"] += 1
        if data is None:
            return None
        batch = data.get("data", [])
        paging = data.get("paging", {})
        fresh = [c for c in batch if c["id"] not in seen_child_ids]
        for c in fresh:
            c["parent_id"] = main_id
            seen_child_ids.add(c["id"])
        collected.extend(fresh)
        offset += PAGE_SIZE
        limit_reached = "Cookie" not in headers and offset >= 420
        if not batch or paging.get("is_end") or limit_reached:
            break
        time.sleep(0.04)
    return collected


def fetch_all_children(main_comments, data_dir, headers, workers):
    path = os.path.join(data_dir, "child_comments.jsonl")
    done_path = os.path.join(data_dir, "child_done.txt")
    existing = load_jsonl(path)
    seen_ids = {c["id"] for c in existing}
    done = set() if "Cookie" in headers else load_done(done_path)
    todo = [c for c in main_comments if str(c["id"]) not in done]
    print(f"[child] 待展开评论 {len(todo)} 条，已有子评论 {len(existing)} 条", flush=True)

    completed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch_child_tree, c["id"], headers, seen_ids): c["id"] for c in todo}
        for fut in as_completed(futures):
            cid = futures[fut]
            result = fut.result()
            if result is not None:
                if result:
                    append_jsonl(path, result)
                mark_done(done_path, str(cid))
                completed += 1
                if completed % 100 == 0:
                    print(f"[child] 已展开 {completed}/{len(todo)} 条，累计子评论 {len(seen_ids)} 条", flush=True)
            else:
                print(f"[child] 评论 {cid} 的子回复抓取失败，可重跑续传", flush=True)
    return load_jsonl(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache"))
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--cookie", default=os.environ.get("ZHIHU_COOKIE", ""),
                        help="已登录的知乎 Cookie 字符串（可选，用于突破匿名上限）")
    args = parser.parse_args()
    os.makedirs(args.data_dir, exist_ok=True)
    headers = make_headers(args.cookie)

    t0 = time.time()
    main_comments, totals = fetch_main_comments(args.data_dir, headers)
    child_comments = fetch_all_children(main_comments, args.data_dir, headers, args.workers)

    all_ids = {c["id"] for c in main_comments} | {c["id"] for c in child_comments}
    merged = {
        "question_title": "能不能说说你用过最神奇的民间土方？",
        "question_id": QUESTION_ID,
        "answer_id": ANSWER_ID,
        "answer_url": REFERER,
        "main_total": totals,
        "main_count": len(main_comments),
        "child_count": len(child_comments),
        "unique_count": len(all_ids),
        "main_comments": main_comments,
        "child_comments": child_comments,
    }
    out = os.path.join(args.data_dir, "all_comments.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)
    coverage = f"{len(all_ids) / totals * 100:.1f}%" if totals else "N/A"
    print(f"[done] 主评论流 {len(main_comments)} 条，子回复 {len(child_comments)} 条，"
          f"去重总计 {len(all_ids)} 条（接口声明 {totals}，覆盖率 {coverage}）；耗时 {time.time() - t0:.1f}s", flush=True)
    print(f"[done] 输出: {out}", flush=True)
    print(f"[stats] {STATS}", flush=True)


if __name__ == "__main__":
    main()
