#!/usr/bin/env bash
# 扫描广西移动 IPTV 频道 ID 范围，输出有效 ID 到 ok_ids.txt
set -u
BASE="http://cdnrrs.gx.chinamobile.com/pltv/77777777/224"
Q="?servicetype=1&iashttpsessionid=ott"
LO="${1:-3221225600}"
HI="${2:-3221227000}"
OUT="${3:-ok_ids.txt}"

probe() {
  id="$1"
  code=$(curl -sSL -m 5 -o /dev/null -w "%{http_code}" "${BASE}/${id}/index.m3u8${Q}" 2>/dev/null)
  [ "$code" = "200" ] && echo "$id"
}
export -f probe; export BASE Q

seq "$LO" "$HI" | xargs -P 30 -n 1 -I{} bash -c 'probe "$@"' _ {} > "$OUT" 2>/dev/null
sort -n "$OUT" -o "$OUT"
echo "scanned $LO..$HI -> $(wc -l < "$OUT") valid ids" >&2
