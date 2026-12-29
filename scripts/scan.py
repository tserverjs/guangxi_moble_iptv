#!/usr/bin/env python3
"""异步扫描广西移动 IPTV 频道 ID：输出可用的频道 ID 到指定文件。

用法: python3 scripts/scan.py 3221220000 3221228000 ok_ids.new 128
"""
import asyncio
import sys

import aiohttp

BASE = "http://cdnrrs.gx.chinamobile.com/pltv/77777777/224"
Q = "?servicetype=1&iashttpsessionid=ott"


async def reachable(ses, cid, timeout=8):
    url = f"{BASE}/{cid}/index.m3u8{Q}"
    try:
        async with ses.get(url, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=timeout)) as r:
            return r.status == 200
    except Exception:
        return False


async def main(lo, hi, out, conc=128):
    conn = aiohttp.TCPConnector(limit=conc, limit_per_host=conc, ttl_dns_cache=300)
    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(connector=conn, timeout=timeout) as ses:
        # 先做连通性预检，CDN 不可达时快速失败，避免逐个 ID 等待超时
        if not await reachable(ses, 3221225654) and not await reachable(ses, 3221225767):
            print("CDN unreachable, abort scan", flush=True)
            return 2
        sem = asyncio.Semaphore(conc)
        found = []

        errors = []

        async def one(i):
            async with sem:
                url = f"{BASE}/{i}/index.m3u8{Q}"
                for attempt in range(3):
                    try:
                        async with ses.get(url, allow_redirects=True) as r:
                            if r.status == 200:
                                found.append(i)
                                return
                            if r.status in (403, 404, 410):
                                return
                    except Exception:
                        pass
                    await asyncio.sleep(0.3 * (attempt + 1))
                errors.append(i)

        await asyncio.gather(*(one(i) for i in range(lo, hi + 1)))

    found.sort()
    with open(out, "w") as f:
        for i in found:
            f.write(f"{i}\n")
    print(f"scanned {lo}..{hi} -> {len(found)} valid ids, {len(errors)} unknown/errors", flush=True)
    if errors:
        open(out + ".errors", "w").write("\n".join(map(str, sorted(errors))) + "\n")
    return 0


if __name__ == "__main__":
    lo, hi, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    conc = int(sys.argv[4]) if len(sys.argv) > 4 else 128
    sys.exit(asyncio.run(main(lo, hi, out, conc)))
