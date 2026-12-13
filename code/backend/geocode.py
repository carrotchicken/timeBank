# -*- coding: utf-8 -*-
"""天地图地理编码工具（服务端调用）

说明：
- 天地图地理编码接口要求请求携带 Referer（浏览器端密钥），因此服务端代理时补上
  config.TIANDITU_REFERER；
- 任何失败（网络、额度、查无结果）都返回 None，由调用方降级处理，
  不阻塞资料保存/商城下单。
"""
import json

import httpx

import config


def geocode(address: str):
    """把地址解析为 (经度, 纬度)；失败返回 None"""
    if not address or not config.TIANDITU_KEY:
        return None
    try:
        with httpx.Client(timeout=6.0) as client:
            resp = client.post(
                "https://api.tianditu.gov.cn/geocoder",
                params={"tk": config.TIANDITU_KEY},
                data={"ds": json.dumps({"keyWord": address}, ensure_ascii=False)},
                headers={
                    "Referer": config.TIANDITU_REFERER,
                    "User-Agent": "Mozilla/5.0",
                },
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            loc = data.get("location") or {}
            lon, lat = loc.get("lon"), loc.get("lat")
            if lon is None or lat is None:
                return None
            return float(lon), float(lat)
    except Exception:
        return None
