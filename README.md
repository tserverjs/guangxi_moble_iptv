# 广西移动 IPTV m3u 自动汇聚

每天 08:00 UTC（北京时间 16:00）由 GitHub Actions 自动扫描
`cdnrrs.gx.chinamobile.com` 的频道 ID 范围，重新生成 `guangxi_mobile_iptv.m3u` 并 push 回仓库。

## 文件
- `guangxi_mobile_iptv.m3u` — 最新直播合集（可直接喂给 VLC / Kodi / IPTV 播放器）
- `ok_ids.txt` — 当前有效的频道 ID 列表
- `channel_names.json` — 已知频道 ID -> 名称 映射（手动维护，未识别的以 `频道_<ID>` 命名）
- `.github/workflows/update-m3u.yml` — 定时工作流

## 手动触发
仓库 Actions 页面点 "Run workflow"，或本地：
```bash
bash scripts/scan.sh 3221225600 3221227000 ok_ids.txt
python3 scripts/gen_m3u.py ok_ids.txt channel_names.json guangxi_mobile_iptv.m3u
```

## 局域网服务（飞牛 OS / fnOS）
本机已起 8090 静态服务，访问：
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
