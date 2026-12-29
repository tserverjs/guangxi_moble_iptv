#!/usr/bin/env python3
"""读取 ok_ids.txt 与 channel_names.json，生成 guangxi_mobile_iptv.m3u。"""
import json, sys
ids_file   = sys.argv[1] if len(sys.argv)>1 else "ok_ids.txt"
names_file = sys.argv[2] if len(sys.argv)>2 else "channel_names.json"
out_file   = sys.argv[3] if len(sys.argv)>3 else "guangxi_mobile_iptv.m3u"
BASE = "http://cdnrrs.gx.chinamobile.com/pltv/77777777/224"
Q    = "?servicetype=1&iashttpsessionid=ott"
ids   = [l.strip() for l in open(ids_file) if l.strip()]
try: names = json.load(open(names_file))
except Exception: names = {}
with open(out_file,"w") as f:
    f.write("#EXTM3U\n")
    for i in sorted(int(x) for x in ids):
        s=str(i); nm=names.get(s,f"频道_{s}")
        f.write(f"#EXTINF:-1,{nm}\n")
        f.write(f"{BASE}/{s}/index.m3u8{Q}\n")
print(f"wrote {out_file} with {len(ids)} channels", file=sys.stderr)
