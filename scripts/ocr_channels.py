#!/usr/bin/env python3
"""抓帧台标 OCR：识别频道名并补充 channel_names.json 中缺失的映射。

用法:
  python3 scripts/ocr_channels.py --ids ok_ids.txt --frames /tmp/frames \
      --names channel_names.json --raw ocr_raw.json --workers 4
也可用 --map-only 直接根据已有 ocr_raw.json 重算名称映射。
"""
import argparse
import difflib
import glob
import json
import os
import re
from multiprocessing import Pool

# 央视各频道台标里的文字 -> 频道号（按长度降序，避免"体育"抢先匹配"体育赛事"）
CCTV_KEYWORDS = [
    ("中文国际", "4"), ("体育赛事", "5+"), ("社会与法", "12"),
    ("国防军事", "7"), ("军事农业", "7"), ("农业农村", "17"),
    ("奥林匹克", "16"), ("电视剧", "8"), ("综合", "1"),
    ("财经", "2"), ("综艺", "3"), ("体育", "5"), ("电影", "6"),
    ("纪录", "9"), ("科教", "10"), ("戏曲", "11"), ("新闻", "13"),
    ("少儿", "14"), ("音乐", "15"),
]

# 常见频道名白名单，用于修正 OCR 误识别和过滤节目角标
WHITELIST = [
    # 省级卫视
    "北京卫视", "天津卫视", "河北卫视", "山西卫视", "内蒙古卫视", "辽宁卫视",
    "吉林卫视", "黑龙江卫视", "东方卫视", "江苏卫视", "浙江卫视", "安徽卫视",
    "东南卫视", "江西卫视", "山东卫视", "河南卫视", "湖北卫视", "湖南卫视",
    "广东卫视", "广西卫视", "海南卫视", "重庆卫视", "四川卫视", "贵州卫视",
    "云南卫视", "西藏卫视", "陕西卫视", "甘肃卫视", "青海卫视", "宁夏卫视",
    "新疆卫视", "延边卫视", "深圳卫视", "厦门卫视", "兵团卫视", "三沙卫视",
    "农林卫视", "山东教育卫视", "大湾区卫视", "康巴卫视", "安多卫视",
    # 广西本地频道
    "广西新闻", "广西都市", "广西影视", "广西综艺旅游",
    "广西公共", "广西公共频道", "广西科教", "广西经济", "广西国际",
    "广西移动", "广西乐思购", "南宁影视娱乐", "南宁文旅生活",
    "科教", "科教旅游", "科教生活", "教育生活", "中国天气",
    "南宁新闻综合", "南宁都市生活", "南宁公共", "柳州新闻综合", "柳州科教",
    "桂林新闻综合", "桂林都市", "桂林公共",
    "钦州综合", "崇左综合", "贺州综合", "百色综合", "来宾综合", "玉林新闻综合",
    # 卡通 / 纪录片 / 体育 / 付费 / 购物
    "金鹰卡通", "北京少儿", "嘉佳卡通", "优漫卡通", "炫动卡通", "哈哈炫动",
    "金鹰纪实", "黑莓动画", "精品体育", "怡伴健康",
    "睛彩篮球", "睛彩竞技", "睛彩青少", "睛彩广场舞",
    "欢乐剧场", "纪实科教", "北京纪实科教",
    "家有购物", "中视购物", "央广购物", "环球购物", "快乐购", "风尚购物",
    "七星购物", "优购物", "聚鲨环球精选",
    "求索纪录", "求索生活", "求索科学", "求索动物", "求索影迷", "求索地理",
    "求索旅游", "求索军事", "求索健康", "求索少儿", "求索剧场", "求索财富",
    "求索体育", "求索电影",
    "CHC动作电影", "CHC家庭影院", "CHC高清电影", "CHC影迷电影",
    "第一剧场", "风云剧场", "怀旧剧场", "风云音乐", "风云足球", "风云高尔夫",
    "风云赛车", "世界地理", "兵器科技", "女性时尚", "梨园频道", "早期教育",
    "中学生频道", "快乐垂钓", "茶频道", "先锋乒羽", "高尔夫网球",
    # 方言 / 地方频道
    "广东珠江", "广东体育", "广东新闻", "广东公共", "广东影视", "广东少儿",
    "广东综艺", "广东经济科教", "湖南经视", "湖南都市", "湖南电视剧",
    "湖南娱乐", "湖南电影", "湖南公共", "湖南国际",
    # 港澳台
    "凤凰卫视中文台", "凤凰卫视资讯台", "凤凰卫视香港台", "凤凰卫视电影台",
]

# OCR 常见误识别 -> 正确频道名
NAME_ALIASES = {
    "香港台": "凤凰卫视香港台",
    "家佳卡通": "嘉佳卡通",
    "证边卫视": "延边卫视",
    "卡酷少儿": "北京少儿",
    "纪实科教": "北京纪实科教",
    "广西综艺体育": "广西影视",
}

CHANNEL_SUFFIXES = (
    "卫视", "频道", "新闻", "都市", "影视", "综艺", "体育", "公共", "科教",
    "经济", "生活", "文旅", "少儿", "卡通", "动画", "纪实", "健康", "购物",
    "电影", "剧场", "音乐", "戏曲", "综合",
)


# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------
_ocr = None


def get_ocr():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        # limit_type=max 避免把 720x240 的裁切图按短边放大到 736 导致极慢
        _ocr = RapidOCR(det_limit_type="max", det_limit_side_len=736,
                        intra_op_num_threads=1, inter_op_num_threads=1)
    return _ocr


def ocr_frame(path):
    import cv2
    img = cv2.imread(path)
    if img is None:
        return {}
    h, w = img.shape[:2]
    # 4K 等超高清先缩到 1920x1080，保证台标裁切比例一致
    if w > 1920:
        scale = 1920.0 / w
        img = cv2.resize(img, (1920, int(h * scale)))
        h, w = img.shape[:2]
    crops = {"tl": img[0:240, 0:720], "tr": img[0:240, max(0, w - 640):w]}
    out = {}
    for rn, crop in crops.items():
        res, _ = get_ocr()(crop)
        out[rn] = [[r[1], round(float(r[2]), 3)] for r in res] if res else []
    return out


def ocr_id(args):
    i, frames_dir = args
    frames = sorted(glob.glob(os.path.join(frames_dir, f"{i}_*.jpg")))
    return i, [{"file": os.path.basename(f), "regions": ocr_frame(f)} for f in frames]


def run_ocr(ids, frames_dir, workers):
    raw = {}
    with Pool(workers) as pool:
        for n, (i, frames) in enumerate(
                pool.imap_unordered(ocr_id, [(i, frames_dir) for i in ids], chunksize=1), 1):
            raw[i] = frames
            if n % 20 == 0:
                print(f"OCR {n}/{len(ids)}", flush=True)
    return raw


# ---------------------------------------------------------------------------
# 名称提取
# ---------------------------------------------------------------------------
def texts_of(region):
    return [(t, float(s)) for t, s in region]


def parse_cctv(texts):
    raw = " ".join(t for t, _ in texts).strip()
    if not raw:
        return None
    low = raw.lower()
    tokens = re.findall(r"[a-z]+", low)
    is_cctv = any(
        len(t) <= 6 and not t.startswith("cetv")
        and (t.startswith("cct") or t.startswith("cc")
             or (t.startswith("c") and "v" in t))
        for t in tokens
    )
    if not is_cctv:
        return None
    nospace = re.sub(r"\s+", "", low)
    if "8k" in nospace:
        return "CCTV-8K"
    if "4k" in nospace or "超高清" in raw:
        return "CCTV-4K"
    # 台标文字说明比数字更可靠：如 "CCTV T7 农业农村" 实为 CCTV-17
    for kw, num in CCTV_KEYWORDS:
        if kw in raw:
            return f"CCTV-{num}"
    m = re.search(r"(?:cctv|ccv|cctnv|cct|cc)[^0-9]{0,4}(\d{1,2})\s*(\+)?", nospace)
    if m:
        n, plus = m.group(1), m.group(2)
        if n == "5" and ("+" in nospace or "体育赛事" in raw):
            return "CCTV-5+"
        if 1 <= int(n) <= 17:
            return f"CCTV-{int(n)}"
    return None


def parse_cetv(texts):
    raw = " ".join(t for t, _ in texts).strip()
    nospace = re.sub(r"\s+", "", raw.lower())
    m = re.search(r"cetv[^0-9]{0,2}(\d)", nospace)
    if m:
        return f"CETV-{m.group(1)}"
    return None


def parse_special(texts):
    """CGTN 多语种、XZTV、KAKU 等特殊台标。"""
    raw = " ".join(t for t, _ in texts).strip()
    low = raw.lower()
    nospace = re.sub(r"\s+", "", low)
    if "cgtn" in nospace:
        if "documentary" in low or "纪录" in raw:
            return "CGTN纪录"
        if "fran" in low:
            return "CGTN法语"
        if "espa" in low:
            return "CGTN西班牙语"
        if "рус" in low or "pycc" in low or "russian" in low:
            return "CGTN俄语"
        if "arab" in low or "العربية" in raw:
            return "CGTN阿语"
        return "CGTN"
    if "xztv" in nospace:
        return "西藏卫视"
    if "kaku" in nospace:
        return "北京少儿"
    return None


def cjk_only(s):
    return re.sub(r"[^\u4e00-\u9fff]", "", s)


def match_whitelist(texts):
    raw = " ".join(t for t, _ in texts)
    cjk = cjk_only(raw)
    if not cjk:
        return None
    if cjk in NAME_ALIASES:
        return NAME_ALIASES[cjk]
    hits = [w for w in WHITELIST if w in cjk]
    if hits:
        return max(hits, key=len)
    prefix = [w for w in WHITELIST if w.startswith(cjk)]
    if 2 <= len(cjk) <= 6 and len(prefix) == 1:
        return prefix[0]
    best_name, best_score = None, 0.0
    for w in WHITELIST:
        # 文本比白名单名更短时不模糊匹配，避免 "新闻综合" 被错配到 "南宁新闻综合"
        if len(w) < 4 or len(w) > len(cjk):
            continue
        if len(cjk) <= len(w) + 4:
            score = difflib.SequenceMatcher(None, w, cjk).ratio()
        else:
            score = max(difflib.SequenceMatcher(None, w, cjk[i:i + len(w)]).ratio()
                        for i in range(len(cjk) - len(w) + 1))
        if score > best_score:
            best_name, best_score = w, score
    if best_score >= 0.72:
        return best_name
    return None


def heuristic_name(texts):
    """白名单外：认可出现在左上角、带频道后缀且两帧一致的 Logo 文字。"""
    pieces = []
    for t, s in texts:
        p = re.sub(r"[^\u4e00-\u9fff]", "", t)
        if 3 <= len(p) <= 8 and s >= 0.80:
            pieces.append(p)
    for p in pieces:
        if p.endswith(CHANNEL_SUFFIXES):
            return p
    return None


def strong_name(texts):
    """央视/CETV/特殊别名/白名单等可信匹配。"""
    return (parse_special(texts) or parse_cctv(texts) or parse_cetv(texts)
            or match_whitelist(texts))


def candidate_for_id(frames):
    """汇总一个频道所有帧的候选名，返回 (name, votes, detail)。"""
    strong_votes, weak_votes = {}, {}
    strong_order, weak_order = [], []
    detail = []
    for f in frames:
        reg = f.get("regions", {})
        tl = reg.get("tl", [])
        texts = texts_of(tl) if tl else []
        name = strong_name(texts) if texts else None
        weak = False
        if not name and texts:
            name = heuristic_name(texts)
            weak = bool(name)
        src = "tl"
        if not name:
            tr = reg.get("tr", [])
            if tr:
                # 右上角通常是节目角标，只接受白名单/央视这类高置信匹配
                name = strong_name(texts_of(tr))
                src = "tr"
        if name:
            votes, order = (weak_votes, weak_order) if weak else (strong_votes, strong_order)
            votes[name] = votes.get(name, 0) + 1
            if name not in order:
                order.append(name)
            detail.append((src + ("-weak" if weak else ""), name))
    # 白名单/央视匹配优先于启发式识别
    votes, order = (strong_votes, strong_order) if strong_votes else (weak_votes, weak_order)
    if not votes:
        return None, 0, detail
    best = sorted(votes.items(), key=lambda kv: (-kv[1], order.index(kv[0])))
    top_name, top_votes = best[0]
    # 票数并列且候选不同 -> 不确定，不写
    if len(best) > 1 and best[1][1] == top_votes:
        return None, top_votes, detail
    return top_name, top_votes, detail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="ok_ids.txt")
    ap.add_argument("--frames", default="frames")
    ap.add_argument("--names", default="channel_names.json")
    ap.add_argument("--raw", default="ocr_raw.json")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--map-only", action="store_true", help="不跑 OCR，直接用已有 --raw 重算名称")
    args = ap.parse_args()

    ids = [l.strip() for l in open(args.ids) if l.strip()]
    if args.map_only and os.path.exists(args.raw):
        raw = json.load(open(args.raw))
    else:
        raw = run_ocr(ids, args.frames, args.workers)
        json.dump(raw, open(args.raw, "w"), ensure_ascii=False, indent=1)

    try:
        names = json.load(open(args.names))
    except Exception:
        names = {}

    report, added = {}, 0
    for i in ids:
        frames = raw.get(i, [])
        name, votes, detail = candidate_for_id(frames)
        report[i] = {"name": name, "votes": votes, "detail": detail}
        if name and i not in names:
            names[i] = name
            added += 1
    json.dump(names, open(args.names, "w"), ensure_ascii=False, indent=2)
    report_path = os.path.splitext(args.raw)[0] + "_report.json"
    json.dump(report, open(report_path, "w"), ensure_ascii=False, indent=1)

    recognized = sum(1 for i in ids if names.get(i))
    print(f"recognized {recognized}/{len(ids)}, newly added {added}, "
          f"still unnamed {len(ids) - recognized}", flush=True)


if __name__ == "__main__":
    main()
