#!/usr/bin/env bash
# 批量抓取每个频道两帧画面，供 OCR 识别台标
set -u
IDS_FILE="${1:-ok_ids.txt}"
OUT_DIR="${2:-frames}"
PARALLEL="${3:-8}"
BASE="http://cdnrrs.gx.chinamobile.com/pltv/77777777/224"
Q="?servicetype=1&iashttpsessionid=ott"

mkdir -p "$OUT_DIR"

# CDN 不可达时快速退出（避免 273 个频道逐个超时等待十几分钟）
first_id=$(grep -v '^[[:space:]]*$' "$IDS_FILE" | sort -u | head -1)
code=$(curl -sS -m 8 -o /dev/null -w '%{http_code}' \
  "${BASE}/${first_id}/index.m3u8${Q}" 2>/dev/null || true)
if [ "$code" != "200" ] && [ "$code" != "302" ]; then
  echo "CDN unreachable (HTTP ${code:-000}), skip capture" >&2
  exit 0
fi

grab() {
  id="$1"
  [ -s "$OUT_DIR/${id}_1.jpg" ] && return 0
  timeout 35 ffmpeg -hide_banner -loglevel error -y \
    -i "${BASE}/${id}/index.m3u8${Q}" \
    -vf "fps=1/2" -frames:v 2 -q:v 3 \
    "$OUT_DIR/${id}_%d.jpg" >/dev/null 2>&1
  [ -s "$OUT_DIR/${id}_1.jpg" ] || echo "$id failed"
}
export -f grab
export OUT_DIR BASE Q

grep -v '^[[:space:]]*$' "$IDS_FILE" | sort -u \
  | xargs -P "$PARALLEL" -I{} bash -c 'grab "$1"' _ {}

echo "frames: $(ls "$OUT_DIR"/*_1.jpg 2>/dev/null | wc -l) / $(grep -c '[^[:space:]]' "$IDS_FILE")" >&2
