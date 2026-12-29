#!/usr/bin/env python3
"""读取 ok_ids.txt 与 channel_names.json，生成 guangxi_mobile_iptv.m3u。

分组: 央视 / 卫视 / 地方频道 / 其他频道 / 未分类（通过 group-title 写入 m3u）。
排序: 央视(CCTV-1..17，CCTV-5+ 紧跟 CCTV-5，4K/8K 在最后) -> 卫视(按常规顺序)
      -> 地方频道 -> 其他频道 -> 未分类（组内按频道 ID）。
"""
import json
import re
import sys

ids_file = sys.argv[1] if len(sys.argv) > 1 else "ok_ids.txt"
names_file = sys.argv[2] if len(sys.argv) > 2 else "channel_names.json"
out_file = sys.argv[3] if len(sys.argv) > 3 else "guangxi_mobile_iptv.m3u"
BASE = "http://cdnrrs.gx.chinamobile.com/pltv/77777777/224"
Q = "?servicetype=1&iashttpsessionid=ott"

# 卫视常规排序（未列出的卫视排在已列出的之后）
SATELLITE_ORDER = [
    "北京卫视", "天津卫视", "河北卫视", "山西卫视", "内蒙古卫视", "辽宁卫视",
    "吉林卫视", "黑龙江卫视", "东方卫视", "江苏卫视", "浙江卫视", "安徽卫视",
    "东南卫视", "江西卫视", "山东卫视", "河南卫视", "湖北卫视", "湖南卫视",
    "广东卫视", "广西卫视", "海南卫视", "重庆卫视", "四川卫视", "贵州卫视",
    "云南卫视", "西藏卫视", "陕西卫视", "甘肃卫视", "青海卫视", "宁夏卫视",
    "新疆卫视", "深圳卫视", "厦门卫视", "延边卫视", "康巴卫视", "安多卫视",
    "兵团卫视", "三沙卫视", "农林卫视", "山东教育卫视", "大湾区卫视",
    "凤凰卫视中文台", "凤凰卫视资讯台", "凤凰卫视香港台", "凤凰卫视电影台",
]
SATELLITE_RANK = {name: idx for idx, name in enumerate(SATELLITE_ORDER)}
CCTV_RE = re.compile(r"^cctv[- ]?(\d{1,2})\s*(\+)?$", re.I)

LOCAL_CHANNELS = {
    "广西新闻", "广西都市", "广西影视", "广西综艺旅游",
    "广西公共", "广西科教", "广西移动", "广西乐思购",
    "南宁新闻综合", "南宁影视娱乐", "南宁文旅生活",
    "钦州综合", "崇左综合", "贺州综合", "百色综合", "来宾综合", "玉林新闻综合",
    "新闻综合", "科教", "科教旅游", "科教生活", "教育生活",
    "广东珠江", "北京纪实科教", "北京少儿", "金鹰卡通", "金鹰纪实",
    "嘉佳卡通", "优漫卡通",
}
GROUP_ORDER = ["央视", "卫视", "地方频道", "其他频道", "未分类"]
GROUP_RANK = {g: i for i, g in enumerate(GROUP_ORDER)}


def group_of(name):
    up = name.upper()
    if up.startswith("CCTV") or up.startswith("CGTN"):
        return "央视"
    if "卫视" in name:
        return "卫视"
    if name.startswith("频道_"):
        return "未分类"
    if name in LOCAL_CHANNELS:
        return "地方频道"
    return "其他频道"


def sort_key(item):
    cid, name = item
    cid_int = int(cid)
    g = group_of(name)
    grank = GROUP_RANK[g]
    m = CCTV_RE.match(name)
    if m:
        num = int(m.group(1))
        plus = 1 if m.group(2) else 0
        return (grank, (num, plus), cid_int)
    if name == "CCTV-4K":
        return (grank, (100, 0), cid_int)
    if name == "CCTV-8K":
        return (grank, (101, 0), cid_int)
    if name.upper().startswith("CCTV"):
        return (grank, (99, 0), cid_int)
    if name.upper().startswith("CGTN"):
        return (grank, (200, 0), cid_int)
    if name in SATELLITE_RANK:
        return (grank, (SATELLITE_RANK[name], 0), cid_int)
    if name.endswith("卫视"):
        return (grank, (10000, 0), cid_int)
    return (grank, (0, 0), cid_int)


def main():
    ids = [l.strip() for l in open(ids_file) if l.strip()]
    try:
        names = json.load(open(names_file))
    except Exception:
        names = {}
    items = []
    for i in sorted(set(int(x) for x in ids)):
        s = str(i)
        nm = names.get(s) or f"频道_{s}"
        items.append((s, nm))
    items.sort(key=sort_key)
    # 保留同一频道的多路源，但去掉完全相同的 m3u8 地址
    channels, seen_urls = [], set()
    for s, nm in items:
        url = f"{BASE}/{s}/index.m3u8{Q}"
        if url in seen_urls:
            continue
        seen_urls.add(url)
        channels.append((s, nm, url))
    with open(out_file, "w") as f:
        f.write("#EXTM3U\n")
        for s, nm, url in channels:
            f.write(f'#EXTINF:-1 group-title="{group_of(nm)}",{nm}\n')
            f.write(f"{url}\n")
    print(f"wrote {out_file} with {len(channels)} channels "
          f"({len(items) - len(channels)} duplicate urls skipped)", file=sys.stderr)


if __name__ == "__main__":
    main()
