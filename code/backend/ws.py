# -*- coding: utf-8 -*-
"""WebSocket 实时推送：紧急呼救事件广播（答辩技术点：实时通信）

- 连接：/api/ws?token=JWT（先校验 JWT 与账号状态，再建立连接）
- 推送：紧急呼救「触发 / 响应 / 处置 / 取消」时，实时推送给在线的管理员与志愿者；
- 跨线程：业务接口是同步函数（运行在线程池中），通过 run_coroutine_threadsafe
  把广播任务投递回主事件循环执行，保证线程安全。
"""
import asyncio
import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

import config
from database import SessionLocal
from models import User

router = APIRouter()


class ConnectionManager:
    """在线连接管理：user_id → 连接集合（允许多标签页），并记录角色用于按角色广播"""

    def __init__(self) -> None:
        self.active: dict = {}   # user_id -> set[WebSocket]
        self.roles: dict = {}    # user_id -> role

    async def connect(self, user_id: int, role: str, ws: WebSocket):
        await ws.accept()
        self.active.setdefault(user_id, set()).add(ws)
        self.roles[user_id] = role

    def disconnect(self, user_id: int, ws: WebSocket):
        conns = self.active.get(user_id)
        if conns:
            conns.discard(ws)
            if not conns:
                self.active.pop(user_id, None)
                self.roles.pop(user_id, None)

    async def send_user(self, user_id: int, payload: dict):
        for ws in list(self.active.get(user_id, ())):
            try:
                await ws.send_text(json.dumps(payload, ensure_ascii=False, default=str))
            except Exception:
                self.disconnect(user_id, ws)

    async def broadcast_roles(self, roles, payload: dict):
        for uid in [uid for uid, r in self.roles.items() if r in roles]:
            await self.send_user(uid, payload)


manager = ConnectionManager()
_main_loop: asyncio.AbstractEventLoop | None = None


def set_loop(loop) -> None:
    """应用启动时记录主事件循环（供同步接口跨线程推送）"""
    global _main_loop
    _main_loop = loop


def push(payload: dict, roles=None, user_ids=None) -> None:
    """从同步接口向在线用户推送（线程安全：投递回主事件循环执行）"""
    if _main_loop is None or not _main_loop.is_running():
        return

    async def _do():
        if roles:
            await manager.broadcast_roles(roles, payload)
        for uid in user_ids or ():
            await manager.send_user(uid, payload)

    asyncio.run_coroutine_threadsafe(_do(), _main_loop)


@router.websocket("/ws")
async def ws_endpoint(websocket: WebSocket, token: str = Query(default="")):
    """WebSocket 连接：JWT 校验通过后保持长连接（客户端每 30 秒发一次 ping 保活）"""
    try:
        payload = jwt.decode(token, config.SECRET_KEY, algorithms=[config.ALGORITHM])
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        await websocket.close(code=4401)
        return

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if user is None or user.status != 1:
            await websocket.close(code=4401)
            return
        role = user.role
    finally:
        db.close()

    await manager.connect(user_id, role, websocket)
    try:
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(user_id, websocket)
