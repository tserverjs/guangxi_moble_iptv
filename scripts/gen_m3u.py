#!/usr/bin/env python3
"""读取 ok_ids.txt 与 channel_names.json，生成 guangxi_mobile_iptv.m3u。

排序: 央视(CCTV-1..17，CCTV-5+ 紧跟 CCTV-5，4K/8K 在最后) -> 卫视(按常规顺序)
      -> 其他已命名频道 -> 未命名频道(按频道 ID)。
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


def sort_key(item):
    cid, name = item
    cid_int = int(cid)
    m = CCTV_RE.match(name)
    if m:
        num = int(m.group(1))
        plus = 1 if m.group(2) else 0
        return (0, num, plus, cid_int)
    if name == "CCTV-4K":
        return (0, 100, 0, cid_int)
    if name == "CCTV-8K":
        return (0, 101, 0, cid_int)
    if name.upper().startswith("CCTV"):
        return (0, 99, 0, cid_int)
    if name in SATELLITE_RANK:
        return (1, SATELLITE_RANK[name], 0, cid_int)
    if name.endswith("卫视"):
        return (1, 10000, 0, cid_int)
    if not name.startswith("频道_"):
        return (2, 0, 0, cid_int)
    return (3, 0, 0, cid_int)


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
    with open(out_file, "w") as f:
        f.write("#EXTM3U\n")
        for s, nm in items:
            f.write(f"#EXTINF:-1,{nm}\n")
            f.write(f"{BASE}/{s}/index.m3u8{Q}\n")
    print(f"wrote {out_file} with {len(items)} channels", file=sys.stderr)


if __name__ == "__main__":
    main()
