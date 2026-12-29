# 广西移动 IPTV m3u 自动汇聚

本机 NAS 每天 16:00（cron）自动执行完整流程：
1. 用 `scripts/scan.py` 异步扫描 `3221220000-3221228000` 的频道 ID；
2. 对尚未命名的频道用 ffmpeg 抓取两帧画面；
3. 用 RapidOCR 识别左上/右上角台标，自动补充 `channel_names.json` 中缺失的频道名；
4. 重新生成 `guangxi_mobile_iptv.m3u`，提交推送回 GitHub，并同步到本机 8090 服务目录。

`.github/workflows/update-m3u.yml` 保留用于手动触发或 self-hosted runner
（GitHub 托管 runner 访问不到广西移动 CDN，无法完成扫描/抓帧）。

## 文件
- `guangxi_mobile_iptv.m3u` — 最新直播合集（可直接喂给 VLC / Kodi / IPTV 播放器）
- `ok_ids.txt` — 当前有效的频道 ID 列表
- `channel_names.json` — 频道 ID -> 名称 映射（人工维护的条目不会被 OCR 覆盖；未识别的以 `频道_<ID>` 命名）
- `scripts/scan.py` — 异步扫描有效频道 ID（默认扫描 `3221220000-3221228000`，实测有效 ID 集中在 `3221225645-3221226725`）
- `scripts/scan.sh` — 旧的 bash 扫描脚本（可留作手动小范围探测）
- `scripts/capture.sh` — 抓取每个频道的两帧画面
- `scripts/ocr_channels.py` — OCR 识别台标、更新 `channel_names.json`
- `scripts/gen_m3u.py` — 根据 ID 列表和名称映射生成 m3u：通过 `group-title` 分为 央视 / 卫视 / 地方频道 / 其他频道 / 未分类，并按 央视(1~17，5+ 紧跟 5) → 卫视(常规顺序) → 地方 → 其他 → 未分类 排序；同一频道保留多路源，但完全相同的 m3u8 地址会去重
- `.github/workflows/update-m3u.yml` — 定时/手动/推送触发的 Actions 工作流

## 手动触发
仓库 Actions 页面点 "Run workflow"，或本地：
```bash
python3 scripts/scan.py 3221220000 3221228000 ok_ids.txt 128
bash scripts/capture.sh ok_ids.txt /tmp/frames 8
python3 scripts/ocr_channels.py --ids ok_ids.txt --frames /tmp/frames \
  --names channel_names.json --raw ocr_raw.json --workers 4
python3 scripts/gen_m3u.py ok_ids.txt channel_names.json guangxi_mobile_iptv.m3u
```

OCR 临时产物 `ocr_raw.json`、`ocr_raw_report.json` 会作为工作流 artifact 上传，方便排查识别结果。

## 本机自动更新与拉取（飞牛 OS / fnOS）
本机仓库 `/vol1/1000/github/guangxi-iptv-m3u` 已配置 SSH key。

完整更新流程（扫描→抓帧→OCR→生成→推送→同步 8090）：
```
0 16 * * * /vol1/1000/github/iptv/update_from_local.sh >/dev/null 2>&1
```
日志在 `iptv/update_local.log`；抓帧/OCR 只处理 `channel_names.json` 里还没有的频道。

另外仍保留每 8 小时的远端 commit 检查同步（兼容外部改动）：
已在本机 crontab 安装定时任务，每 8 小时检查一次远端 commit 是否有变化（北京时间 00:30 / 08:30 / 16:30）：
```
30 */8 * * * /vol1/1000/github/iptv/sync_from_github.sh >/dev/null 2>&1
```
脚本先用 `git ls-remote` 检查远端 `main` 的 commit SHA：没变化就直接退出；
只有 commit 变化才 `git pull`，且 m3u 内容有变化时复制到
`/vol1/1000/github/iptv/guangxi_mobile_iptv.m3u`，日志在 `iptv/sync_from_github.log`。
也可以手动执行 `bash /vol1/1000/github/iptv/sync_from_github.sh`。
本机 8090 静态服务（`serve_8090.py`）每次请求都会读取最新文件，无需重启：
`http://192.168.1.254:8090/guangxi_mobile_iptv.m3u`

## 用 nginx 反代到 5666 路径（可选，需 root）
在飞牛 OS 的 nginx 里给 5666 站点加一条 location（`/usr/trim/nginx/conf/conf.d/` 下），
然后 `sudo nginx -s reload`：
```nginx
location = /guangxi_mobile_iptv.m3u {
    proxy_pass http://127.0.0.1:8090/guangxi_mobile_iptv.m3u;
    proxy_set_header Host $host;
}
```
生效后访问 `http://192.168.1.254:5666/guangxi_mobile_iptv.m3u` 即可。

> 注意：直播源是广西移动 CDN，仅内网/该地区可播；m3u 列表本身可正常下载。
> 如果 GitHub Actions 运行环境访问不到该 CDN，工作流会保留旧的 `ok_ids.txt` 并跳过抓帧，不影响已有列表。
