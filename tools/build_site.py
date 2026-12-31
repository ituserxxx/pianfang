#!/usr/bin/env python3
"""从 archive/comments.json 生成可直接部署到 GitHub Pages 的纯静态 Wiki 站点。

输出目录即仓库根目录：
  index.html, .nojekyll, assets/*, wiki/*, archive/all.html
所有页面均为静态 HTML，搜索由assets/search.js 在浏览器端完成，无需任何后端或构建步骤。
"""

import collections
import datetime
import html
import json
import os
import sys
from urllib.parse import quote as urlquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_wiki import (
    ANSWER_AUTHOR, ANSWER_CONTENT, ANSWER_URL, CATEGORIES, REMEDIES,
    author_link, author_name, clean_content, classify, fmt_time,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "archive", "comments.json")

USAGES = {
    "大蒜凉开水（原方）": "小儿咳嗽、感冒发烧",
    "大蒜塞鼻孔通鼻塞": "鼻塞、流鼻涕",
    "冰糖雪梨 / 炖梨": "咳嗽、润肺",
    "烤橘子": "小儿咳嗽、寒咳",
    "白萝卜蜂蜜 / 萝卜水": "咳嗽、化痰",
    "葱白水 / 葱姜水": "风寒感冒、鼻塞",
    "生姜 / 姜茶 / 姜片": "驱寒、感冒初起",
    "川贝枇杷 / 枇杷膏": "止咳化痰",
    "侧卧通鼻法": "单侧鼻塞",
    "烤蒜 / 蒜泥敷贴": "咳嗽、局部外敷",
    "淡盐水 / 盐水漱口": "咽痛、口腔炎症",
    "热水泡脚 / 发汗": "感冒、驱寒",
    "蒸脸 / 水蒸气通鼻": "鼻塞",
    "香油 / 芝麻油": "咳嗽、润燥、外用",
    "白糖 / 冰糖水": "咳喘、润喉",
    "板蓝根 / 中成药": "感冒、咳嗽用药",
    "抗生素 / 消炎药": "是否需要使用药物的争议",
    "母乳 / 土方偏方": "民间外用/口服说法",
    "醋 / 熏醋": "空气消毒、感冒预防",
    "风油精 / 清凉油": "提神、止痒、通鼻",
    "艾草 / 艾灸 / 拔罐": "驱寒、调理",
    "仙人掌 / 芦荟外敷": "消肿、烫伤",
    "牙膏 / 酱油 / 肥皂": "烫伤、叮咬等应急",
    "鸡蛋 / 蛋清": "咽痛、消肿、外用",
    "白酒 / 酒精擦浴": "物理降温",
}

CSS = r"""/* 民间土方评论 Wiki · 全站样式 */
:root{--bg:#f7f8fa;--card:#fff;--ink:#1f2937;--muted:#6b7280;--line:#e5e7eb;--accent:#2563eb;--accent-soft:#eff6ff;--accent-dark:#1d4ed8;--warm:#b45309;--warm-soft:#fffbeb;--mark:#fef08a;--shadow:0 1px 2px rgba(15,23,42,.04),0 4px 16px rgba(15,23,42,.03)}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;font:15px/1.75 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--ink)}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.topbar{position:sticky;top:0;z-index:30;background:rgba(255,255,255,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.topbar-inner{max-width:1180px;margin:0 auto;padding:0 24px;min-height:60px;display:flex;align-items:center;gap:20px;flex-wrap:wrap}
.brand{font-weight:700;font-size:16px;color:var(--ink);white-space:nowrap}.brand:hover{text-decoration:none;color:var(--accent)}
.brand .dot{color:var(--accent)}
.nav{display:flex;gap:2px;flex:1;flex-wrap:wrap}
.nav a{padding:7px 10px;border-radius:7px;font-size:13.5px;color:#4b5563;white-space:nowrap}
.nav a:hover,.nav a.active{background:var(--accent-soft);color:var(--accent);text-decoration:none}
.top-search{display:flex;align-items:center;gap:6px;margin-left:auto}
.top-search input{width:200px;padding:7px 11px;border:1px solid var(--line);border-radius:8px;font-size:13px;background:var(--bg);outline:none}
.top-search input:focus{border-color:var(--accent);background:#fff;width:240px}
.btn{border:1px solid var(--line);background:#fff;color:var(--ink);padding:7px 13px;border-radius:8px;font-size:13px;cursor:pointer;font-family:inherit}
.btn:hover{border-color:var(--accent);color:var(--accent);text-decoration:none}
.btn-primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn-primary:hover{background:var(--accent-dark);color:#fff}
.wrap{max-width:1180px;margin:0 auto;padding:28px 24px 72px}
.hero{background:linear-gradient(135deg,#eff6ff 0%,#ffffff 65%);border:1px solid var(--line);border-radius:14px;padding:32px 36px;margin-bottom:22px;box-shadow:var(--shadow)}
.hero h1{margin:0 0 10px;font-size:27px;line-height:1.4;letter-spacing:-.02em}
.hero p{margin:0 0 18px;color:#4b5563;max-width:760px}
.hero-actions{display:flex;gap:10px;flex-wrap:wrap}
.section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:24px 28px;margin-bottom:20px;box-shadow:var(--shadow)}
.section h2{font-size:19px;margin:0 0 16px;padding-bottom:10px;border-bottom:2px solid var(--accent-soft)}
.section h3{font-size:16px;margin:24px 0 10px}
.page-head{margin-bottom:20px}
.page-head h1{font-size:25px;margin:0 0 6px}
.page-head p{margin:0;color:var(--muted);font-size:14px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.card{background:var(--bg);border:1px solid var(--line);border-radius:9px;padding:14px 16px}
.card .num{font-size:23px;font-weight:700;color:var(--accent);line-height:1.3}
.card .lbl{font-size:12px;color:var(--muted)}
.nav-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:12px}
.nav-card{display:block;padding:16px 18px;border:1px solid var(--line);border-radius:10px;background:#fff;transition:.15s}
.nav-card:hover{border-color:var(--accent);box-shadow:0 4px 14px rgba(37,99,235,.08);text-decoration:none;transform:translateY(-1px)}
.nav-card .t{font-weight:600;color:var(--ink);font-size:15px;margin-bottom:4px}
.nav-card .d{font-size:12.5px;color:var(--muted)}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.chip-link{display:inline-block;padding:4px 11px;border-radius:99px;background:var(--accent-soft);color:var(--accent);font-size:12.5px}
.chip-link:hover{background:#dbeafe;text-decoration:none}
.note{background:var(--warm-soft);border-left:3px solid var(--warm);padding:11px 15px;border-radius:0 8px 8px 0;font-size:13.5px;color:#78350f;margin:14px 0}
.quote{background:var(--bg);border-left:3px solid var(--accent);padding:12px 16px;border-radius:0 8px 8px 0;margin:8px 0;white-space:pre-wrap;word-break:break-word}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:9px 11px;border-bottom:1px solid var(--line)}
th{background:var(--bg);font-weight:600;color:var(--muted);font-size:13px}
td.num{text-align:right;font-variant-numeric:tabular-nums}
tr:hover td{background:#fafbfc}
.item{padding:14px 0;border-bottom:1px solid var(--line)}
.item:last-child{border-bottom:none}
.item-head{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:13px}
.muted{color:var(--muted)}
.vote{display:inline-block;background:var(--accent-soft);color:var(--accent);font-size:11.5px;font-weight:600;padding:1px 8px;border-radius:99px}
.tag-author{background:#fee2e2;color:#b91c1c;font-size:11px;padding:1px 6px;border-radius:99px}
.tag-cat{background:#ecfdf5;color:#047857;font-size:11px;padding:1px 7px;border-radius:99px}
.reply-to{color:var(--warm);font-size:12px}
.kids{margin-top:10px;padding-left:14px;border-left:2px solid var(--line)}
.kid{font-size:13px;padding:6px 0;color:#374151;border-bottom:1px dashed var(--line)}
.kid:last-child{border:none}
details summary{cursor:pointer;font-size:13px;color:var(--accent);margin-top:9px;padding:3px 0}
details summary:hover{text-decoration:underline}
.toolbar{display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
.toolbar input[type=search]{flex:1;min-width:240px;padding:9px 13px;border:1px solid var(--line);border-radius:8px;font-size:14px;outline:none;background:#fff}
.toolbar input[type=search]:focus{border-color:var(--accent)}
.toolbar select{padding:8px 11px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:13px;color:var(--ink);font-family:inherit}
.toolbar .toggle{display:flex;align-items:center;gap:5px;font-size:13px;color:var(--muted);cursor:pointer;user-select:none}
.page-bar{display:flex;gap:8px;align-items:center;justify-content:center;margin-top:18px;font-size:13px;color:var(--muted)}
mark{background:var(--mark);padding:0 2px;border-radius:2px}
.warn-item{font-size:13.5px;padding:12px 0;border-bottom:1px dashed var(--line)}
.warn-item:last-child{border:none}
.footer{text-align:center;color:var(--muted);font-size:12.5px;padding:20px 0 40px;border-top:1px solid var(--line);margin-top:30px}
.empty{padding:40px;text-align:center;color:var(--muted)}
@media(max-width:900px){.topbar-inner{padding:10px 16px;gap:10px}.nav{order:3;width:100%;overflow-x:auto;flex-wrap:nowrap}.top-search{margin-left:0}.top-search input,.top-search input:focus{width:160px}.wrap{padding:18px 14px 50px}.section{padding:18px}.hero{padding:22px}}
"""


def esc(s):
    return html.escape(s or "", quote=True)


def inline(text, limit=None):
    t = clean_content(text).replace("\n", " ")
    return t[:limit] + ("…" if limit and len(t) > limit else "")


def meta_html(c):
    name = author_name(c)
    link = author_link(c)
    who = f'<a href="{esc(link)}" target="_blank" rel="noopener">{esc(name)}</a>' if link else esc(name)
    addr = f' · {esc(c["address_text"])}' if c.get("address_text") else ""
    badge = ' <span class="tag-author">答主</span>' if c.get("is_author") else ""
    return f'{who} <span class="muted">· {fmt_time(c.get("created_time"))} · <b>{c.get("vote_count", 0)}</b> 赞{addr}</span>{badge}'


def page(title, desc, body, active="", depth=1, extra_js=""):
    prefix = "" if depth == 0 else "../"
    nav_items = [
        ("index", "首页", "index.html"),
        ("answer", "回答原文", "wiki/answer.html"),
        ("remedies", "高频偏方", "wiki/remedies.html"),
        ("topics", "主题讨论", "wiki/topics.html"),
        ("top", "高赞榜", "wiki/top.html"),
        ("safety", "安全提示", "wiki/safety.html"),
        ("search", "全站搜索", "wiki/search.html"),
        ("all", "时间归档", "archive/all.html"),
    ]
    nav_html = "\n".join(
        f'<a href="{prefix}{href}"' + (' class="active"' if key == active else '') + f'>{label}</a>'
        for key, label, href in nav_items
    )
    js = f'<script src="{prefix}assets/site.js"></script>'
    if extra_js:
        js += f'\n<script src="{prefix}assets/{extra_js}"></script>'
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{esc(desc)}">
<title>{esc(title)}</title>
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<header class="topbar"><div class="topbar-inner">
<a class="brand" href="{prefix}index.html">民间土方<span class="dot">·</span>评论 Wiki</a>
<nav class="nav">{nav_html}</nav>
<form class="top-search" action="{prefix}wiki/search.html" method="get">
<input type="search" name="q" placeholder="搜索评论、作者…" aria-label="搜索评论">
</form>
</div></header>
<main class="wrap">
{body}
<footer class="footer">数据来源：<a href="{esc(ANSWER_URL)}" target="_blank" rel="noopener">知乎原回答</a> · 仅供内容整理与检索，不构成医疗建议</footer>
</main>
{js}
</body>
</html>'''


def render_comment(c, kids=None, show_topics=False, cat_labels=None):
    topics = ""
    if show_topics and cat_labels:
        topics = " ".join(f'<span class="tag-cat">{esc(t)}</span>' for t in classify(cat_labels[c["id"]])[:1])
    body = f'<div class="item"><div class="item-head">{topics}<span class="vote">{c.get("vote_count", 0)} 赞</span> {meta_html(c)}</div>'
    body += f'<div class="quote">{esc(clean_content(c.get("content", "")))}</div>'
    ks = kids or []
    if ks:
        body += f'<details><summary>查看 {len(ks)} 条回复</summary><div class="kids">'
        for k in ks:
            rt = k.get("reply_to_author", {})
            rt_name = rt.get("member", {}).get("name", "") if isinstance(rt, dict) else ""
            rt_html = f' <span class="reply-to">回复 @{esc(rt_name)}</span>' if rt_name else ""
            body += f'<div class="kid">{meta_html(k)}{rt_html}：{esc(inline(k.get("content", "")))}</div>'
        body += '</div></details>'
    return body + '</div>'


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    main_comments, child_comments = raw["main_comments"], raw["child_comments"]
    declared = raw.get("main_total", 4149)

    by_id = {c["id"]: c for c in child_comments}
    for c in main_comments:
        by_id[c["id"]] = c
    all_unique = list(by_id.values())
    clean = {c["id"]: clean_content(c.get("content", "")) for c in all_unique}
    child_ids = {c["id"] for c in child_comments}
    main_ids = {c["id"] for c in main_comments}
    roots = [c for c in main_comments if c["id"] not in child_ids]
    roots.extend(c for c in child_comments if c.get("parent_id") not in main_ids)
    roots.sort(key=lambda c: -c.get("vote_count", 0))

    kids_by_parent = collections.defaultdict(list)
    for c in child_comments:
        kids_by_parent[c["parent_id"]].append(c)
    for v in kids_by_parent.values():
        v.sort(key=lambda c: -c.get("vote_count", 0))

    years = collections.Counter(datetime.datetime.fromtimestamp(int(c["created_time"])).year
                                for c in all_unique if c.get("created_time"))
    users = {author_name(c) for c in all_unique}
    cat_counts = collections.Counter()
    cat_items = collections.defaultdict(list)
    for c in all_unique:
        for cat in classify(clean[c["id"]]):
            cat_counts[cat] += 1
            cat_items[cat].append(c)
    for v in cat_items.values():
        v.sort(key=lambda c: -c.get("vote_count", 0))

    remedies = []
    for name, kws in REMEDIES:
        cnt = sum(1 for t in clean.values() if any(k in t for k in kws))
        if cnt:
            remedies.append([name, cnt, USAGES.get(name, "讨论中提及")])
    remedies.sort(key=lambda x: -x[1])

    # 争议与安全项（与 Markdown 版同规则）
    doubt_kws = ["不建议", "别乱", "副作用", "刺激", "风险", "危险", "没用", "不管用", "安慰剂",
                 "自愈", "中毒", "智商税", "不靠谱", "谨慎", "不要给", "别给孩子", "慎用",
                 "赶紧去医院", "赶紧就医", "不科学", "循证", "双盲", "自限性", "抗生素"]
    strong = ["不建议", "别乱", "副作用", "风险", "危险", "智商税", "不靠谱", "谨慎",
              "不要给", "别给孩子", "慎用", "没用", "不管用", "安慰剂", "不科学", "中毒",
              "赶紧去医院", "赶紧就医"]
    doubts = []
    for c in all_unique:
        body = clean[c["id"]]
        if any(k in body for k in doubt_kws) and not any(
            body.startswith(p) for p in ("我也说一个", "我有一个", "我也来说一个", "分享一个")
        ):
            w = sum(1 for k in strong if k in body) * 1000 + c.get("vote_count", 0)
            doubts.append((w, c))
    doubts.sort(key=lambda x: -x[0])
    safety, seen = [], set()
    for _, c in doubts:
        body = clean[c["id"]]
        key = body[:40]
        if key in seen or len(body) < 15:
            continue
        seen.add(key)
        safety.append(c)
        if len(safety) >= 30:
            break

    # ---------- 前端数据 ----------
    def slim(c):
        rt = c.get("reply_to_author", {})
        return {
            "id": c["id"],
            "author": author_name(c),
            "time": fmt_time(c.get("created_time")),
            "ts": c.get("created_time", 0),
            "votes": c.get("vote_count", 0),
            "addr": c.get("address_text", ""),
            "text": clean[c["id"]],
            "replyTo": rt.get("member", {}).get("name", "") if isinstance(rt, dict) else "",
            "cats": classify(clean[c["id"]]),
        }

    site_data = {
        "meta": {
            "declared": declared,
            "total": len(all_unique),
            "mainCount": len(main_comments),
            "childCount": len(child_comments),
            "rootCount": len(roots),
            "users": len(users),
            "years": [sorted(years)[0], sorted(years)[-1]],
            "answerUrl": ANSWER_URL,
        },
        "remedies": remedies[:30],
        "topics": [[name, cat_counts.get(name, 0)] for name, _ in CATEGORIES],
        "categories": [name for name, _ in CATEGORIES] + ["其他讨论"],
        "roots": [slim(c) for c in roots],
        "children": {str(pid): [slim(k) for k in vs] for pid, vs in kids_by_parent.items()},
    }

    # ---------- 写 CSS ----------
    with open(os.path.join(ROOT, "assets", "style.css"), "w", encoding="utf-8") as f:
        f.write(CSS)

    # ---------- 写 data.js ----------
    with open(os.path.join(ROOT, "assets", "data.js"), "w", encoding="utf-8") as f:
        f.write("window.WIKI_DATA=" + json.dumps(site_data, ensure_ascii=False, separators=(",", ":")) + ";\n")

    # ---------- 写 site.js ----------
    SITE_JS = r"""/* 全站公共交互 */
(function(){
  var q = document.querySelector('.top-search input');
  if(q){
    var params = new URLSearchParams(location.search);
    if(params.get('q')) q.value = params.get('q');
  }
  document.querySelectorAll('.top-search').forEach(function(form){
    form.addEventListener('submit', function(){
      if(q && !q.value.trim()){ q.value = ''; }
    });
  });
})();
"""
    with open(os.path.join(ROOT, "assets", "site.js"), "w", encoding="utf-8") as f:
        f.write(SITE_JS)

    # ---------- 写 search.js ----------
    SEARCH_JS = r"""/* 全站评论搜索与浏览（纯前端，零依赖） */
(function(){
  var D = window.WIKI_DATA;
  if(!D) return;
  var $ = function(id){ return document.getElementById(id); };
  var list = $('list'), pager = $('pager'), qInput = $('q'), catSel = $('cat'),
      sortSel = $('sort'), onlyReply = $('onlyReply'), info = $('resultInfo');
  var PAGE = 30, page = 0, filtered = [], isArchive = /archive\/all\.html/.test(location.pathname);
  if(!list) return;

  function esc(s){
    return String(s==null?'':s).replace(/[&<>"']/g,function(c){
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }
  function highlight(text, terms){
    var out = esc(text);
    terms.forEach(function(t){
      if(!t) return;
      var re = new RegExp('('+t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','gi');
      out = out.replace(re,'<mark>$1</mark>');
    });
    return out;
  }
  function meta(c, terms){
    var name = highlight(c.author, terms);
    return '<span class="muted">'+name+' · '+esc(c.time)+' · <b>'+c.votes+'</b> 赞'+(c.addr?' · '+esc(c.addr):'')+'</span>';
  }
  function termsOf(q){
    return q.trim().toLowerCase().split(/\s+/).filter(Boolean).slice(0,6);
  }
  function syncUrl(){
    var p = new URLSearchParams();
    if(qInput.value.trim()) p.set('q', qInput.value.trim());
    if(catSel.value) p.set('cat', catSel.value);
    if(sortSel.value !== (isArchive?'time_asc':'votes')) p.set('sort', sortSel.value);
    if(onlyReply.checked) p.set('reply', '1');
    if(page) p.set('p', String(page+1));
    var qs = p.toString();
    history.replaceState(null,'',location.pathname+(qs?'?'+qs:''));
  }
  function readUrl(){
    var p = new URLSearchParams(location.search);
    qInput.value = p.get('q') || '';
    catSel.value = p.get('cat') || '';
    sortSel.value = p.get('sort') || (isArchive?'time_asc':'votes');
    onlyReply.checked = p.get('reply') === '1';
    page = Math.max(0, parseInt(p.get('p')||'1',10)-1);
  }
  function apply(){
    var terms = termsOf(qInput.value), cat = catSel.value, sort = sortSel.value;
    var kids = D.children;
    filtered = D.roots.filter(function(r){
      var ks = kids[r.id] || [];
      if(cat && r.cats.indexOf(cat) < 0 && !ks.some(function(k){return k.cats.indexOf(cat)>=0;})) return false;
      if(onlyReply.checked && !ks.length) return false;
      if(!terms.length) return true;
      var hay = (r.text+' '+r.author+' '+r.addr+' '+ks.map(function(k){return k.text+' '+k.author;}).join(' ')).toLowerCase();
      return terms.every(function(t){ return hay.indexOf(t) >= 0; });
    });
    filtered.sort(function(a,b){
      if(sort==='votes') return b.votes-a.votes;
      if(sort==='time') return b.ts-a.ts;
      return a.ts-b.ts;
    });
    var totalPages = Math.max(1, Math.ceil(filtered.length/PAGE));
    if(page >= totalPages) page = totalPages-1;
    syncUrl();
    render(terms);
  }
  function render(terms){
    var kids = D.children, seg = filtered.slice(page*PAGE,(page+1)*PAGE);
    info.textContent = '命中 '+filtered.length+' 条根评论'+(terms.length?'（关键词：'+terms.join(' ')+'）':'')+
      '，共 '+D.meta.total+' 条去重评论';
    list.innerHTML = seg.map(function(r){
      var ks = kids[r.id] || [];
      var hitKids = terms.length ? ks.filter(function(k){
        var hay = (k.text+' '+k.author).toLowerCase();
        return terms.every(function(t){return hay.indexOf(t)>=0;});
      }) : [];
      var html = '<div class="item"><div class="item-head"><span class="vote">'+r.votes+' 赞</span> '+meta(r,terms)+'</div>'+
        '<div class="quote">'+highlight(r.text,terms)+'</div>';
      if(ks.length){
        var show = (hitKids.length && hitKids.length !== ks.length) ? hitKids.concat(ks.filter(function(k){return hitKids.indexOf(k)<0;})) : ks;
        html += '<details'+(hitKids.length?' open':'')+'><summary>查看 '+ks.length+' 条回复'+(hitKids.length?'（'+hitKids.length+' 条命中搜索）':'')+'</summary><div class="kids">'+
          show.map(function(k){
            return '<div class="kid">'+meta(k,terms)+(k.replyTo?' <span class="reply-to">回复 @'+esc(k.replyTo)+'</span>':'')+'：'+highlight(k.text,terms)+'</div>';
          }).join('')+'</div></details>';
      }
      return html+'</div>';
    }).join('') || '<div class="empty">没有匹配的评论，试试其他关键词</div>';
    var total = Math.max(1, Math.ceil(filtered.length/PAGE));
    pager.innerHTML = filtered.length ? '<button class="btn" id="prev"'+(page===0?' disabled':'')+'>上一页</button>'+
      ' 第 '+(page+1)+' / '+total+' 页 · 本页 '+seg.length+' 条 <button class="btn" id="next"'+(page>=total-1?' disabled':'')+'>下一页</button>' : '';
    if($('prev')) $('prev').onclick = function(){ page--; apply(); $('s6').scrollIntoView(); };
    if($('next')) $('next').onclick = function(){ page++; apply(); $('s6').scrollIntoView(); };
  }
  var timer;
  qInput.addEventListener('input',function(){ clearTimeout(timer); timer=setTimeout(function(){page=0;apply();},120); });
  catSel.addEventListener('change',function(){page=0;apply();});
  sortSel.addEventListener('change',function(){page=0;apply();});
  onlyReply.addEventListener('change',function(){page=0;apply();});
  $('expandAll').onclick = function(){ document.querySelectorAll('#list details').forEach(function(d){d.open=true;}); };
  $('collapseAll').onclick = function(){ document.querySelectorAll('#list details').forEach(function(d){d.open=false;}); };
  readUrl(); apply();
})();
"""
    with open(os.path.join(ROOT, "assets", "search.js"), "w", encoding="utf-8") as f:
        f.write(SEARCH_JS)

    # ---------- 写 .nojekyll ----------
    with open(os.path.join(ROOT, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")

    # ---------- 1. index.html ----------
    cards = "".join(
        f'<div class="card"><div class="num">{v}</div><div class="lbl">{l}</div></div>'
        for v, l in [
            (declared, "接口声明评论总数"), (len(all_unique), "已抓取去重评论"),
            (len(roots), "根评论"), (len(child_comments), "评论内回复"),
            (len(users), "参与用户"), (f"{min(years)}–{max(years)}", "年份跨度"),
        ]
    )
    nav_cards = [
        ("wiki/answer.html", "回答原文", "大蒜水偏方的完整原文与来源"),
        ("wiki/remedies.html", "高频偏方速查", "30 种高频土方与提及次数排行"),
        ("wiki/topics.html", "主题分类讨论", "按 5 大主题聚合的代表评论"),
        ("wiki/top.html", "高赞评论榜", "主榜 TOP 40 与回复 TOP 30"),
        ("wiki/safety.html", "争议与安全提示", "质疑、副作用与就医提醒摘录"),
        ("wiki/search.html", "全站搜索", "搜索全部评论正文、作者与回复"),
        ("archive/all.html", "时间线归档", "按时间顺序浏览全部根评论与回复"),
        ("archive/评论Wiki.md", "Markdown 版 Wiki", "适合离线阅读与二次编辑"),
    ]
    nav_grid = "".join(
        f'<a class="nav-card" href="{href}"><div class="t">{esc(t)}</div><div class="d">{esc(d)}</div></a>'
        for href, t, d in nav_cards
    )
    hot_chips = "".join(
        f'<a class="chip-link" href="wiki/search.html?q={urlquote(k)}">#{esc(k)}</a>'
        for k in ["大蒜", "冰糖", "烤橘子", "鼻塞", "胆结石", "荨麻疹", "抗生素", "副作用", "寒咳", "侧卧"]
    )
    year_rows = "".join(f'<tr><td>{y}</td><td class="num">{years[y]}</td></tr>' for y in sorted(years))
    index_body = f'''
<section class="hero">
<h1>「能不能说说你用过最神奇的民间土方？」<br>评论 Wiki</h1>
<p>围绕知乎回答 <a href="{esc(ANSWER_URL)}" target="_blank" rel="noopener">2984104837</a> 的评论区整理：包含根评论与评论内回复、高频偏方速查、主题分类、高赞榜及争议提示。全站支持即时搜索，纯静态、无需后端。</p>
<div class="hero-actions"><a class="btn btn-primary" href="wiki/search.html">进入全站搜索</a><a class="btn" href="archive/all.html">按时间浏览全部评论</a><a class="btn" href="archive/comments.json">下载原始 JSON</a></div>
<div class="chips">{hot_chips}</div>
</section>
<section class="section"><h2>数据概览</h2><div class="cards">{cards}</div>
<div class="note">知乎对未登录访问实行单个序列最多 420 条的浏览上限。本站通过「热门 + 最新」多排序及逐条展开回复，收录 {len(all_unique)} 条去重评论（含全部已抓取的评论内回复），未覆盖接口声明的全部 {declared} 条。</div>
<h3>按年份分布</h3><table><tr><th>年份</th><th>评论数</th></tr>{year_rows}</table></section>
<section class="section"><h2>站内目录</h2><div class="nav-grid">{nav_grid}</div></section>
'''
    write_file(os.path.join(ROOT, "index.html"), page("民间土方 · 评论 Wiki", "知乎回答评论与回复整理，支持全站搜索", index_body, "index", 0))

    # ---------- 2. wiki/answer.html ----------
    answer_body = f'''
<div class="page-head"><h1>回答原文</h1><p>来源：<a href="{esc(ANSWER_URL)}" target="_blank" rel="noopener">{esc(ANSWER_URL)}</a> · {esc(ANSWER_AUTHOR)}</p></div>
<section class="section"><h2>正文</h2><div class="quote">{esc(ANSWER_CONTENT)}</div></section>
<section class="section"><h2>评论生态速览</h2>
<p>回答发布于 2023-04-14，评论区围绕「大蒜凉开水」原方衍生出大量亲测反馈、做法变体、辨证讨论与其他民间土方分享。本 Wiki 收录 {len(all_unique)} 条去重评论，可按 <a href="remedies.html">高频偏方</a>、<a href="topics.html">主题分类</a> 或 <a href="search.html">全站搜索</a> 浏览。</p>
<a class="btn btn-primary" href="search.html?q=%E5%A4%A7%E8%92%9C">搜索「大蒜」相关评论</a></section>
'''
    write_file(os.path.join(ROOT, "wiki", "answer.html"), page("回答原文 · 民间土方评论 Wiki", "原回答全文与来源", answer_body, "answer"))

    # ---------- 3. wiki/remedies.html ----------
    rem_rows = "".join(
        f'<tr><td>{i}</td><td><b>{esc(n)}</b></td><td class="num">{c}</td><td>{esc(u)}</td>'
        f'<td><a href="search.html?q={urlquote(n.split("（")[0].split(" / ")[0])}">查看</a></td></tr>'
        for i, (n, c, u) in enumerate(remedies[:30], 1)
    )
    remedies_body = f'''
<div class="page-head"><h1>高频偏方与土方速查</h1><p>按评论文本关键词提及次数排序，同一条评论可计入多个词条。</p></div>
<section class="section"><table><tr><th>#</th><th>偏方 / 方法</th><th>提及次数</th><th>主要用途（依据讨论语境）</th><th>检索</th></tr>{rem_rows}</table></section>
'''
    write_file(os.path.join(ROOT, "wiki", "remedies.html"), page("高频偏方速查 · 民间土方评论 Wiki", "评论中提及最多的民间偏方排行", remedies_body, "remedies"))

    # ---------- 4. wiki/topics.html ----------
    topic_html = []
    for name, _ in CATEGORIES:
        items = cat_items.get(name, [])
        topic_html.append(f'<h3>{esc(name)} <span class="muted" style="font-weight:400">· 约 {cat_counts.get(name, 0)} 条</span></h3>')
        for c in items[:8]:
            topic_html.append(render_comment(c, kids_by_parent.get(c["id"], [])[:3]))
    topics_body = '<div class="page-head"><h1>主题分类讨论</h1><p>每条评论按关键词归入最多两个主题，展示各主题点赞最高的代表评论；可展开查看部分回复，全部内容请前往全站搜索。</p></div><section class="section">' + "".join(topic_html) + '</section>'
    write_file(os.path.join(ROOT, "wiki", "topics.html"), page("主题分类讨论 · 民间土方评论 Wiki", "按主题聚合的代表评论与回复", topics_body, "topics"))

    # ---------- 5. wiki/top.html ----------
    top_main = sorted(main_comments, key=lambda c: -c.get("vote_count", 0))[:40]
    top_child = sorted(child_comments, key=lambda c: -c.get("vote_count", 0))[:30]
    main_items = "".join(
        f'<div class="item"><div class="item-head"><span class="vote">#{i}</span> {meta_html(c)}</div>'
        f'<div class="quote">{esc(clean[c["id"]])}</div>'
        + (f'<details><summary>查看 {len(kids_by_parent[c["id"]])} 条回复（展示高赞 5 条）</summary><div class="kids">'
           + "".join(f'<div class="kid">{meta_html(k)}：{esc(inline(k.get("content", "")))}</div>' for k in kids_by_parent[c["id"]][:5])
           + '</div></details>' if kids_by_parent.get(c["id"]) else '')
        + '</div>'
        for i, c in enumerate(top_main, 1)
    )
    child_items = "".join(
        f'<div class="warn-item"><span class="vote">#{i}</span> {meta_html(c)}：{esc(inline(clean[c["id"]], 700))}</div>'
        for i, c in enumerate(top_child, 1)
    )
    top_body = f'''<div class="page-head"><h1>高赞评论榜</h1><p>按点赞数排序，包含主榜与评论内回复榜。</p></div>
<section class="section"><h2>主榜 TOP 40</h2>{main_items}</section>
<section class="section"><h2>回复（子评论）TOP 30</h2>{child_items}</section>'''
    write_file(os.path.join(ROOT, "wiki", "top.html"), page("高赞评论榜 · 民间土方评论 Wiki", "点赞最高的评论与回复", top_body, "top"))

    # ---------- 6. wiki/safety.html ----------
    safety_items = "".join(
        f'<div class="warn-item">{meta_html(c)}：{esc(inline(clean[c["id"]], 900))}</div>' for c in safety
    )
    safety_body = f'''<div class="page-head"><h1>争议与安全提示</h1><p>摘自评论区中关于疗效质疑、副作用、风险与就医建议的讨论。</p></div>
<section class="section"><div class="note">以下内容仅作信息整理，<b>不构成医疗建议</b>；婴幼儿、慢性病患者或症状持续时应及时就医。</div>{safety_items}</section>'''
    write_file(os.path.join(ROOT, "wiki", "safety.html"), page("争议与安全提示 · 民间土方评论 Wiki", "评论区关于偏方风险与质疑的讨论", safety_body, "safety"))

    # ---------- 7 & 8. 搜索页与时间归档页 ----------
    cat_opts = "".join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in site_data["categories"])
    def browser_body(title, desc, default_sort, mode):
        return f'''<div class="page-head"><h1>{title}</h1><p>{desc}</p></div>
<section class="section" id="s6">
<div class="toolbar">
<input id="q" type="search" placeholder="搜索评论正文、作者、地点或回复…（支持空格多关键词）" aria-label="搜索评论">
<select id="cat" aria-label="主题筛选"><option value="">全部主题</option>{cat_opts}</select>
<select id="sort" aria-label="排序方式">
<option value="votes"{" selected" if default_sort=="votes" else ""}>按点赞排序</option>
<option value="time"{" selected" if default_sort=="time" else ""}>按时间（新→旧）</option>
<option value="time_asc"{" selected" if default_sort=="time_asc" else ""}>按时间（旧→新）</option>
</select>
<label class="toggle"><input type="checkbox" id="onlyReply"> 仅看有回复的评论</label>
<button class="btn" id="expandAll">展开全部回复</button>
<button class="btn" id="collapseAll">收起全部回复</button>
</div>
<p class="muted" id="resultInfo" style="margin:0 0 10px;font-size:13px"></p>
<div id="list"></div>
<div class="page-bar" id="pager"></div>
</section>'''
    write_file(os.path.join(ROOT, "wiki", "search.html"),
               page("全站搜索 · 民间土方评论 Wiki", "搜索全部评论与回复",
                    browser_body("全站评论搜索", "输入关键词即时过滤全部评论正文、作者、属地及其回复；命中回复时自动展开并高亮。", "votes", "search"),
                    "search", 1, "search.js"))
    write_file(os.path.join(ROOT, "archive", "all.html"),
               page("时间线归档 · 民间土方评论 Wiki", "按时间顺序浏览全部评论与回复",
                    browser_body("全量时间线归档", "按评论时间升序排列，收录全部已抓取的根评论及其回复，同样支持搜索与筛选。", "time_asc", "archive"),
                    "all", 1, "search.js"))

    print("[site] 静态站点已生成到仓库根目录")
    print(f"[site] 数据：{len(all_unique)} 条去重评论，{len(roots)} 根评论，{len(child_comments)} 回复")
    print("[site] 页面：index.html, wiki/{answer,remedies,topics,top,safety,search}.html, archive/all.html")


def write_file(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


if __name__ == "__main__":
    main()
