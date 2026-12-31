#!/usr/bin/env python3
"""把抓取到的知乎评论树整理成结构化 Markdown Wiki。"""

import argparse
import collections
import datetime
import html
import json
import os
import re

WIKI_TITLE = "「能不能说说你用过最神奇的民间土方？」评论 Wiki"
ANSWER_URL = "https://www.zhihu.com/question/371634287/answer/2984104837"

# 回答正文（来源：知乎回答页，作者见原文）
ANSWER_AUTHOR = "知乎答主（安徽，2023-04-14）"
ANSWER_CONTENT = """说一个我儿子用过的偏方，很神奇。我儿子现在二十多岁了，小的时候，大概三岁以前有一段时间易感冒，然后就咳嗽，咳嗽总不见好，晚上睡着也不由自主地咳嗽，我听了心里很心疼。很偶然的一次，我出差南京，在扬子晚报的中缝中看到一个偏方，专治小儿咳嗽，具体方法是用三四枚大蒜头，用刀背压裂开，不要捣碎，然后用凉开水泡三四个小时，泡好后，就喝水，大蒜不要吃。每天一到两次，可痊愈。

我回到家，就按照方法给儿子试用，没想到效果特别好，用了第一天，他晚上就不咳嗽了，用了两三天，竟然完全好了。后来他有一次发烧，我也用这个方法，早上喝了大蒜水，下午就退烧了。自此以后，这成了我儿子专用法宝。只要他有个头疼脑热，我就给他喝，基本上他六岁前没怎么吃抗生素。

但这个方法只适用于小儿，人大了后，就不太管用了，我的经验是十岁之前都能用。分享给大家。"""

# ---------- 文本清洗 ----------
TAG_RE = re.compile(r"<[^>]+>")
BR_RE = re.compile(r"<br\s*/?>", re.I)
P_RE = re.compile(r"</p\s*>", re.I)


def clean_content(raw):
    if not raw:
        return ""
    text = BR_RE.sub("\n", raw)
    text = P_RE.sub("\n", text)
    text = TAG_RE.sub("", text)
    text = html.unescape(text)
    text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln).strip()


def q(text):
    """把正文转成 Markdown 引用块，兼容多行。"""
    return "\n".join("> " + ln if ln else ">" for ln in clean_content(text).split("\n"))


def author_name(c):
    m = c.get("author", {}).get("member", {})
    return m.get("name") or "匿名用户"


def author_link(c):
    m = c.get("author", {}).get("member", {})
    token = m.get("url_token") or m.get("id")
    return f"https://www.zhihu.com/people/{token}" if token else ""


def fmt_time(ts):
    try:
        return datetime.datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def comment_url(c):
    return f"https://www.zhihu.com/question/371634287/answer/2984104837#comment-{c.get('id')}"


def meta_line(c, prefix=""):
    name = author_name(c)
    link = author_link(c)
    who = f"[{name}]({link})" if link else name
    parts = [prefix + who, fmt_time(c.get("created_time")), f"{c.get('vote_count', 0)} 赞"]
    if c.get("address_text"):
        parts.append(c["address_text"])
    if c.get("is_author"):
        parts.append("答主")
    return " · ".join(parts)


# ---------- 分类规则 ----------
CATEGORIES = [
    ("大蒜水与蒜疗法", [
        "大蒜", "蒜水", "蒜头", "蒜瓣", "蒜泥", "蒜素", "生蒜", "烤蒜", "蒜片", "蒜汁", "吃蒜", "泡蒜",
    ]),
    ("咳嗽、感冒与呼吸道土方", [
        "咳嗽", "咳", "痰", "感冒", "发烧", "退烧", "鼻塞", "鼻涕", "鼻炎", "咽喉", "嗓子", "喉咙",
        "雪梨", "冰糖", "烤橘子", "橘子", "萝卜", "蜂蜜", "川贝", "枇杷", "葱白", "生姜", "姜茶",
        "雾化", "气管", "肺炎", "扁桃体", "咽炎", "白开水", "热敷", "寒咳", "热咳",
    ]),
    ("其他病症民间土方", [
        "烫伤", "烧伤", "口腔溃疡", "溃疡", "牙疼", "牙痛", "腹泻", "拉肚子", "便秘", "胃疼", "胃病",
        "跌打", "扭伤", "淤青", "蚊虫", "叮咬", "湿疹", "脚气", "灰指甲", "结石", "痛经", "月经",
        "腰痛", "腰疼", "痔疮", "鸡眼", "瘊子", "疣", "荨麻疹", "过敏", "中耳炎", "耳鸣", "打嗝",
        "狐臭", "脱发", "白头", "冻疮", "腮腺炎", "积食", "黄疸", "落枕", "抽筋", "止痛",
    ]),
    ("医理解释、质疑与安全性讨论", [
        "科学", "原理", "抗生素", "医生", "就医", "医院", "副作用", "刺激", "过敏", "慎用", "别乱",
        "无效", "不管用", "没用", "骗子", "智商税", "辨证", "体质", "感染", "病毒", "细菌", "免疫",
        "安慰剂", "自愈", "风险", "危险", "中毒", "中毒", "膳食纤维", "大蒜素", "循证", "证据",
        "不建议", "儿童", "宝宝", "小孩", "婴儿", "月龄", "剂量", "副作用",
    ]),
    ("亲测反馈、感谢与互动", [
        "谢谢", "感谢", "收藏", "马克", "马住", "试了", "亲测", "管用", "有效", "见效", "好人",
        "平安", "哈哈", "笑死", "复制", "转发", "分享", "试试", "学到了", "涨知识", "救命",
    ]),
]

# 高频偏方/实体词典：(展示名, [匹配关键词])
REMEDIES = [
    ("大蒜凉开水（原方）", ["大蒜", "蒜水", "蒜头", "蒜瓣", "凉开水", "大蒜水"]),
    ("大蒜塞鼻孔通鼻塞", ["蒜片", "鼻孔", "塞鼻", "鼻子堵", "水泥封鼻"]),
    ("冰糖雪梨 / 炖梨", ["雪梨", "冰糖雪梨", "炖梨", "梨水", "蒸梨"]),
    ("烤橘子", ["烤橘子", "烤桔子", "烧橘子", "烤桔"]),
    ("白萝卜蜂蜜 / 萝卜水", ["萝卜", "蜂蜜水", "萝卜蜂蜜", "白萝卜"]),
    ("葱白水 / 葱姜水", ["葱白", "葱姜", "葱水", "大葱"]),
    ("生姜 / 姜茶 / 姜片", ["生姜", "姜茶", "姜片", "姜水", "老姜"]),
    ("川贝枇杷 / 枇杷膏", ["川贝", "枇杷", "枇杷膏"]),
    ("侧卧通鼻法", ["侧卧", "右卧", "左卧", "肘关节画圈"]),
    ("烤蒜 / 蒜泥敷贴", ["烤蒜", "蒜泥", "敷", "贴脚心", "脚底"]),
    ("淡盐水 / 盐水漱口", ["盐水", "淡盐水", "漱口"]),
    ("热水泡脚 / 发汗", ["泡脚", "发汗", "捂汗", "热水澡"]),
    ("蒸脸 / 水蒸气通鼻", ["蒸汽", "水蒸气", "蒸脸", "热气"]),
    ("香油 / 芝麻油", ["香油", "芝麻油", "麻油"]),
    ("白糖 / 冰糖水", ["冰糖水", "白糖", "冰糖"]),
    ("板蓝根 / 中成药", ["板蓝根", "感冒药", "止咳药", "小儿氨酚", "氨溴索", "沐舒坦", "易坦静"]),
    ("抗生素 / 消炎药", ["抗生素", "消炎药", "头孢", "阿莫西林", "阿奇霉素"]),
    ("母乳 / 土方偏方", ["母乳", "人乳", "口水", "唾液"]),
    ("醋 / 熏醋", ["熏醋", "醋", "米醋", "陈醋"]),
    ("风油精 / 清凉油", ["风油精", "清凉油", "万金油"]),
    ("艾草 / 艾灸 / 拔罐", ["艾草", "艾灸", "拔罐", "刮痧", "针灸"]),
    ("仙人掌 / 芦荟外敷", ["仙人掌", "芦荟"]),
    ("牙膏 / 酱油 / 肥皂", ["牙膏", "酱油", "肥皂"]),
    ("鸡蛋 / 蛋清", ["鸡蛋", "蛋清", "蛋黄"]),
    ("白酒 / 酒精擦浴", ["白酒", "酒精", "擦身", "擦浴"]),
]

STOP_CHARS = re.compile(r"[\s\W_]+", re.U)


def classify(text):
    hits = []
    for name, kws in CATEGORIES:
        score = sum(1 for kw in kws if kw in text)
        if score:
            hits.append((name, score))
    hits.sort(key=lambda x: -x[1])
    return [h[0] for h in hits[:2]] if hits else ["其他讨论"]


def build_comment_node(c, children_by_parent):
    """生成评论树节点（用于归档与精华展示）。"""
    node = []
    node.append(f"#### {meta_line(c)}")
    if c.get("reply_to_author"):
        rt = c["reply_to_author"].get("member", {}).get("name", "")
        if rt:
            node.append(f"*回复对象：{rt}*")
    node.append("")
    node.append(q(c.get("content", "")))
    node.append("")
    kids = children_by_parent.get(c["id"], [])
    if kids:
        node.append(f"**回复（{len(kids)} 条）**")
        node.append("")
        for k in sorted(kids, key=lambda x: -x.get("vote_count", 0)):
            rt = k.get("reply_to_author", {}).get("member", {}).get("name", "")
            rt_txt = f" 回复 @{rt}" if rt else ""
            body = clean_content(k.get("content", "")).replace("\n", " ")
            node.append(f"- {meta_line(k, prefix='- ')}{rt_txt}：{body}")
        node.append("")
    return "\n".join(node)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "archive", "comments.json"))
    parser.add_argument("--out-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "archive"))
    parser.add_argument("--archive-size", type=int, default=250)
    args = parser.parse_args()

    with open(args.data, "r", encoding="utf-8") as f:
        raw = json.load(f)

    main_comments = raw["main_comments"]
    child_comments = raw["child_comments"]
    # 按 id 去重合并（知乎接口存在主评论流与子评论流重叠的情况）
    by_id = {}
    for c in child_comments:
        by_id[c["id"]] = c
    for c in main_comments:
        by_id[c["id"]] = c
    all_unique = list(by_id.values())
    child_ids = {c["id"] for c in child_comments}
    overlap = len(child_ids & {c["id"] for c in main_comments})

    children_by_parent = collections.defaultdict(list)
    for c in child_comments:
        children_by_parent[c.get("parent_id")].append(c)

    # 文本清洗缓存
    clean_cache = {c["id"]: clean_content(c.get("content", "")) for c in all_unique}
    full_text = "\n".join(clean_cache.values())

    # 时间分布
    year_counts = collections.Counter(datetime.datetime.fromtimestamp(int(c["created_time"])).year
                                      for c in all_unique if c.get("created_time"))

    # 分类统计与代表评论
    cat_counts = collections.Counter()
    cat_examples = collections.defaultdict(list)
    for c in all_unique:
        cats = classify(clean_cache[c["id"]])
        for cat in cats:
            cat_counts[cat] += 1
            cat_examples[cat].append(c)

    # 偏方提及统计
    remedy_counts = []
    for name, kws in REMEDIES:
        cnt = sum(1 for t in clean_cache.values() if any(k in t for k in kws))
        if cnt:
            remedy_counts.append((name, cnt))
    remedy_counts.sort(key=lambda x: -x[1])

    # 高赞榜
    top_main = sorted(main_comments, key=lambda c: -c.get("vote_count", 0))[:40]
    top_child = sorted(child_comments, key=lambda c: -c.get("vote_count", 0))[:30]
    active_authors = collections.Counter(author_name(c) for c in all_unique).most_common(15)

    os.makedirs(args.out_dir, exist_ok=True)
    archive_dir = os.path.join(args.out_dir, "archive")
    os.makedirs(archive_dir, exist_ok=True)

    # ---------- 1. 全量归档分片 ----------
    # 主评论流是扁平混合流（含部分回复），归档时只以根评论为条目，避免重复
    main_ids = {c["id"] for c in main_comments}
    roots = [c for c in main_comments if c["id"] not in child_ids]
    orphan_children = [c for c in child_comments if c.get("parent_id") not in main_ids]
    if orphan_children:
        roots.extend(orphan_children)
    sorted_roots = sorted(roots, key=lambda c: c.get("created_time", 0))
    archive_files = []
    chunk = args.archive_size
    total_parts = max(1, (len(sorted_roots) + chunk - 1) // chunk)
    for part in range(total_parts):
        seg = sorted_roots[part * chunk:(part + 1) * chunk]
        fn = f"part-{part + 1:02d}.md"
        archive_files.append((fn, len(seg)))
        lines = [f"# 评论归档（已抓取部分） · 第 {part + 1}/{total_parts} 部分", "",
                 f"按评论时间升序排列，包含每条根评论及其全部回复。来源：[原回答]({ANSWER_URL})", "",
                 "---", ""]
        for idx, c in enumerate(seg, start=part * chunk + 1):
            lines.append(f"### #{idx} · {meta_line(c)}")
            rt = c.get("reply_to_author", {}).get("member", {}).get("name", "")
            if rt:
                lines.append(f"*回复对象：{rt}*")
            lines.append("")
            lines.append(q(c.get("content", "")))
            lines.append("")
            kids = children_by_parent.get(c["id"], [])
            if kids:
                lines.append(f"**回复（{len(kids)} 条）**")
                lines.append("")
                for k in sorted(kids, key=lambda x: x.get("created_time", 0)):
                    rt_name = k.get("reply_to_author", {}).get("member", {}).get("name", "")
                    rt_txt = f" 回复 @{rt_name}" if rt_name else ""
                    body = clean_content(k.get("content", "")).replace("\n", " ")
                    lines.append(f"- {meta_line(k)}{rt_txt}：{body}")
                lines.append("")
            lines.append("---")
            lines.append("")
        with open(os.path.join(archive_dir, fn), "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    # ---------- 2. 主 Wiki ----------
    L = []
    A = L.append
    A(f"# {WIKI_TITLE}")
    A("")
    A(f"> 来源：[{ANSWER_URL}]({ANSWER_URL}) · 数据抓取时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    A("")
    A("## 目录")
    A("")
    A("- [一、数据概览](#一数据概览)")
    A("- [二、回答原文](#二回答原文)")
    A("- [三、高频偏方与土方速查](#三高频偏方与土方速查)")
    A("- [四、按主题整理的讨论](#四按主题整理的讨论)")
    A("- [五、高赞评论榜](#五高赞评论榜)")
    A("- [六、争议与安全提示](#六争议与安全提示)")
    A("- [七、评论归档索引](#七评论归档索引)")
    A("")
    A("## 一、数据概览")
    A("")
    declared = raw.get("main_total") or 0
    coverage = f"{len(all_unique) / declared * 100:.1f}%" if declared else "N/A"
    A("| 指标 | 数值 |")
    A("| --- | ---: |")
    A(f"| 接口声明评论总数 | {declared} |")
    A(f"| 已抓取去重评论总数 | {len(all_unique)}（覆盖率 {coverage}） |")
    A(f"| 评论流（热门 + 最新多排序） | {len(main_comments)} |")
    A(f"| 评论内回复（子评论） | {len(child_comments)} |")
    A(f"| 根评论数 | {len(roots)} |")
    A(f"| 主/子评论重叠条数 | {overlap} |")
    A(f"| 参与讨论用户数 | {len({author_name(c) for c in all_unique})} |")
    A(f"| 时间跨度 | {min(year_counts)} — {max(year_counts)} 年 |")
    A("")
    A("> **抓取范围说明**：知乎对未登录访问实行单个序列最多 420 条的浏览上限，"
      "本 Wiki 通过「热门」「最新」等多种排序及逐条展开回复，尽可能扩大覆盖，"
      "但仍无法匿名获取全部 4149 条评论。若需 100% 全量，"
      "可配置已登录知乎 Cookie 后重新运行抓取脚本（见文末说明）。")
    A("")
    A("按年份分布的评论数：")
    A("")
    A("| 年份 | 评论数 |")
    A("| --- | ---: |")
    for y in sorted(year_counts):
        A(f"| {y} | {year_counts[y]} |")
    A("")
    A("发言最多的用户（按去重后评论数）：" + "、".join(f"{n}（{c}）" for n, c in active_authors[:10]))
    A("")
    A("## 二、回答原文")
    A("")
    A(f"**作者**：{ANSWER_AUTHOR}")
    A("")
    A(q(ANSWER_CONTENT))
    A("")
    A("## 三、高频偏方与土方速查")
    A("")
    A("下表按评论中提及次数排序，仅统计评论文本中明确出现的关键词；同一条评论可计入多个词条。")
    A("")
    A("| 排名 | 偏方 / 方法 | 提及次数 | 主要用途（依据讨论语境） |")
    A("| ---: | --- | ---: | --- |")
    usages = {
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
    for i, (name, cnt) in enumerate(remedy_counts[:30], 1):
        A(f"| {i} | {name} | {cnt} | {usages.get(name, '讨论中提及')} |")
    A("")
    A("## 四、按主题整理的讨论")
    A("")
    A("> 说明：每条评论按关键词自动归入最多两个主题，按点赞数展示该主题下最具代表性的评论及回复。")
    A("")
    for cat, _ in CATEGORIES:
        examples = sorted(cat_examples.get(cat, []), key=lambda c: -c.get("vote_count", 0))[:8]
        A(f"### {cat}")
        A("")
        A(f"相关评论约 **{cat_counts.get(cat, 0)}** 条。代表讨论：")
        A("")
        for c in examples:
            body = clean_cache[c["id"]].replace("\n", " ")
            if len(body) > 420:
                body = body[:420] + "……"
            A(f"- {meta_line(c)}：[原文]({comment_url(c)})")
            A(f"  > {body}")
        A("")
    A("## 五、高赞评论榜")
    A("")
    A("### 主评论 TOP 40")
    A("")
    for i, c in enumerate(top_main, 1):
        A(f"#### {i}. {meta_line(c)}")
        A("")
        A(q(c.get("content", "")))
        A("")
        kids = sorted(children_by_parent.get(c["id"], []), key=lambda x: -x.get("vote_count", 0))[:3]
        if kids:
            A(f"*该评论下共 {len(children_by_parent[c['id']])} 条回复，精选高赞回复：*")
            A("")
            for k in kids:
                body = clean_cache.get(k["id"], "").replace("\n", " ")
                A(f"- {meta_line(k)}：{body}")
            A("")
    A("### 子评论（回复）TOP 30")
    A("")
    for i, c in enumerate(top_child, 1):
        body = clean_cache.get(c["id"], "").replace("\n", " ")
        A(f"{i}. {meta_line(c)}：{body}")
    A("")
    A("## 六、争议与安全提示")
    A("")
    A("以下观点摘自评论区高赞讨论，仅作信息整理，**不构成医疗建议**；婴幼儿、慢性病患者或症状持续时应及时就医。")
    A("")
    doubt_kws = ["不建议", "别乱", "副作用", "刺激", "风险", "危险", "没用", "不管用", "安慰剂",
                 "自愈", "中毒", "智商税", "不靠谱", "谨慎", "不要给", "别给孩子", "慎用",
                 "赶紧去医院", "赶紧就医", "不科学", "循证", "双盲", "自限性", "抗生素"]
    strong_kws = ["不建议", "别乱", "副作用", "风险", "危险", "智商税", "不靠谱", "谨慎",
                  "不要给", "别给孩子", "慎用", "没用", "不管用", "安慰剂", "不科学", "中毒",
                  "赶紧去医院", "赶紧就医"]
    doubts = []
    for c in all_unique:
        body = clean_cache[c["id"]]
        if any(k in body for k in doubt_kws) and not any(
            body.startswith(p) for p in ("我也说一个", "我有一个", "我也来说一个", "分享一个")
        ):
            weight = sum(1 for k in strong_kws if k in body) * 1000 + c.get("vote_count", 0)
            doubts.append((weight, c))
    doubts.sort(key=lambda x: -x[0])
    seen_text = set()
    shown = 0
    for _, c in doubts:
        body = clean_cache[c["id"]].replace("\n", " ")
        key = body[:40]
        if key in seen_text or len(body) < 15:
            continue
        seen_text.add(key)
        A(f"- {meta_line(c)}：{body[:500]}")
        shown += 1
        if shown >= 25:
            break
    A("")
    A("## 七、评论归档索引")
    A("")
    A("按时间顺序完整收录已抓取的全部根评论及其回复，无删减：")
    A("")
    A("| 分片 | 根评论条数 |")
    A("| --- | ---: |")
    for fn, n in archive_files:
        A(f"| [{fn}](archive/{fn}) | {n} |")
    A("")
    A(f"结构化原始数据：[../data/all_comments.json](../data/all_comments.json)（含评论流 {raw['main_count']} 条、子评论 {raw['child_count']} 条，去重 {len(all_unique)} 条）")
    A("")
    A("### 补全 100% 全量评论")
    A("")
    A("若需抓取接口声明的全部评论，在浏览器登录知乎后复制 Cookie（含 `z_c0`），执行：")
    A("")
    A("```bash")
    A('export ZHIHU_COOKIE="z_c0=你的Cookie值"')
    A("python3 fetch_zhihu_comments.py --workers 10")
    A("python3 build_wiki.py")
    A("```")
    A("")

    index_path = os.path.join(args.out_dir, "评论Wiki.md")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))

    print(f"[wiki] 主文档: {index_path}")
    print(f"[wiki] 归档分片: {len(archive_files)} 个，目录 {archive_dir}")
    print(f"[wiki] 主评论 {len(main_comments)}，子评论 {len(child_comments)}，去重后 {len(all_unique)}，重叠 {overlap}")


if __name__ == "__main__":
    main()
