# -*- coding: utf-8 -*-
"""AI 智能助手接口（接入 DeepSeek，流式输出）

设计说明：
- 会话与消息持久化在 ai_conversations / ai_messages，每个用户只能访问自己的会话；
- 通过 DeepSeek 的 OpenAI 兼容接口（chat/completions, stream=true），后端以 SSE 转发增量内容，
  前端边接收边显示（打字机效果）；
- 系统提示词内置平台知识与面向中老年人的回答风格要求（通俗、分步骤、简短、关键操作只做引导）；
- API Key 仅保存在后端配置中，前端不接触密钥。

接口：
    GET    /ai/conversations                 我的会话列表
    POST   /ai/conversations                 新建会话
    GET    /ai/conversations/{id}/messages   会话消息
    PATCH  /ai/conversations/{id}            重命名
    DELETE /ai/conversations/{id}            删除会话
    POST   /ai/conversations/{id}/chat       发送消息（SSE 流式返回）
"""
import json
from datetime import datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

import config
from auth import get_current_user, require_role
from database import SessionLocal, get_db
from models import AiConversation, AiMessage, User
from schemas import AiChatIn, AiRenameIn

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

MAX_HISTORY = 20          # 每次携带最近 20 轮消息作为上下文
MAX_CONVERSATIONS = 100   # 每个会话数上限
MAX_DAILY_MESSAGES = 200  # 每日提问上限（防止接口被滥用）
MAX_TOKENS = 900

SYSTEM_PROMPT = """你是「社区小助手」，是"时间银行·社区互助养老与资源共享平台"里的智能助手，服务对象主要是社区里的中老年居民和志愿者。

【回答风格（非常重要）】
1. 用简单、口语化的中文回答，像社区工作人员当面讲解一样亲切；不要用专业术语和英文缩写。
2. 先给结论，再分步骤说明；步骤用 1. 2. 3. 列出，每条一句话，尽量简短。
3. 时间积分统一叫"时间分"，1 小时服务 = 60 分，只写整数，不要用小数。
4. 回答一般控制在 250 字以内，复杂问题最多 400 字；不要用 Markdown 表格。
5. 如果问题与平台无关，可以简单回答，但要尽量引导回社区互助、养老生活。

【平台知识】
- 三种角色：老人、志愿者、管理员。
- 时间分规则：提供服务 1 小时赚 60 分；发布需求按预估时长支付（如 1.5 小时 = 90 分）；服务完成后老人确认，系统把时间分真实转给志愿者。
- 赚时间分：在「服务互助」申请接单 → 完成服务 → 老人确认后到账；也可以参加社区活动认领志愿岗位，活动结束后从社区蓄水池领取补助。
- 发布需求：服务互助 → 发布服务需求 → 填类型、时间、地点、预估时长 → 管理员审核 → 志愿者申请 → 老人选定接单人。发布前要保证时间分余额足够。
- 借时间分：只能向好友借。先在「好友消息」加好友，再到「时间银行 → 我的借条」发起借分申请，约定金额、用途和还款日期；对方同意后到账。余额不足时系统也会引导去借分。
- 资源预约：资源预约 → 选择资源（轮椅、血压计、场地等）→ 选日期和时段 → 确认预约扣分；取消预约会退回。
- 时间分兑换：时间分兑换 → 选择商品 → 立即兑换，之后到社区服务中心领取。
- 平安打卡：平安打卡 → 开启关怀打卡 → 每天点一下大按钮「今日平安」。连续多天没打卡，系统会提醒社区工作人员电话或上门关怀。
- 一键呼救：老人端任意页面右下角有红色「一键呼救」按钮 → 选择情况 → 立即呼救，在线的管理员和志愿者会马上收到；志愿者点「我马上前往救助」。情况危急请先拨打 120。
- 社区活动：社区活动 → 选择活动 → 我要接龙报名（可以写备注、认领志愿岗位）；活动结束后志愿补助由公共蓄水池发放。
- 互助蓄水池：居民自愿捐赠时间分，管理员用于补助特困老人和活动志愿者，所有收支公开可查。
- 信用分：服务完成 7 天内双方互评，评分越高信用分越高；接单推荐会优先考虑信用高、同类好评多的志愿者。
- 好友消息：按账号或姓名搜索加好友、聊天。
- 有使用问题可以联系社区管理员。

【安全与边界】
- 不做医疗诊断，不推荐具体药品和剂量；身体不适请及时就医或拨打 120。
- 涉及转账、借分、发布需求等操作时，只做讲解和引导，不承诺替用户执行，让用户到对应页面操作。
- 不泄露其他居民的个人信息。
"""


def _sse(payload) -> str:
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


def _conv_out(c: AiConversation) -> dict:
    return {"id": c.id, "title": c.title,
            "created_at": c.created_at, "updated_at": c.updated_at}


def _get_conv(db: Session, conv_id: int, user: User) -> AiConversation:
    c = db.get(AiConversation, conv_id)
    if c is None or c.user_id != user.id:
        raise HTTPException(status_code=404, detail="会话不存在")
    return c


@router.get("/ai/conversations")
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的会话列表（按最近更新排序）"""
    rows = db.query(AiConversation).filter(
        AiConversation.user_id == user.id
    ).order_by(AiConversation.updated_at.desc()).limit(MAX_CONVERSATIONS).all()
    return [_conv_out(c) for c in rows]


@router.post("/ai/conversations")
def create_conversation(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = db.query(func.count(AiConversation.id)).filter(
        AiConversation.user_id == user.id).scalar() or 0
    if count >= MAX_CONVERSATIONS:
        raise HTTPException(status_code=400, detail="会话数量已达上限，请删除一些旧会话")
    c = AiConversation(user_id=user.id, title="新对话")
    db.add(c)
    db.commit()
    db.refresh(c)
    return _conv_out(c)


@router.get("/ai/conversations/{conv_id}/messages")
def get_messages(conv_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    _get_conv(db, conv_id, user)
    rows = db.query(AiMessage).filter(
        AiMessage.conversation_id == conv_id).order_by(AiMessage.id.asc()).all()
    return [{"id": m.id, "role": m.role, "content": m.content,
             "created_at": m.created_at} for m in rows]


@router.patch("/ai/conversations/{conv_id}")
def rename_conversation(conv_id: int, data: AiRenameIn,
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = _get_conv(db, conv_id, user)
    c.title = data.title.strip()
    db.commit()
    return _conv_out(c)


@router.delete("/ai/conversations/{conv_id}")
def delete_conversation(conv_id: int, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    c = _get_conv(db, conv_id, user)
    db.query(AiMessage).filter(AiMessage.conversation_id == conv_id).delete()
    db.delete(c)
    db.commit()
    return {"message": "会话已删除"}


@router.post("/ai/conversations/{conv_id}/chat")
def chat(conv_id: int, data: AiChatIn, user: User = Depends(get_current_user),
         db: Session = Depends(get_db)):
    """发送消息，流式返回 AI 回复（SSE）"""
    conv = _get_conv(db, conv_id, user)

    if data.regenerate:
        # 重新生成：删除上一条助手回复，沿用已有的用户提问
        last = db.query(AiMessage).filter(
            AiMessage.conversation_id == conv_id, AiMessage.role == "assistant"
        ).order_by(AiMessage.id.desc()).first()
        if last is None:
            raise HTTPException(status_code=400, detail="没有可重新生成的回复")
        db.delete(last)
        db.commit()
    else:
        text = (data.content or "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="请输入问题")
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_count = db.query(func.count(AiMessage.id)).filter(
            AiMessage.conversation_id.in_(
                db.query(AiConversation.id).filter(AiConversation.user_id == user.id)),
            AiMessage.role == "user",
            AiMessage.created_at >= today,
        ).scalar() or 0
        if today_count >= MAX_DAILY_MESSAGES:
            raise HTTPException(status_code=429, detail="今日提问次数已达上限，请明天再试")

        db.add(AiMessage(conversation_id=conv_id, role="user", content=text))
        if (conv.title or "新对话") == "新对话":
            conv.title = text[:24] + ("…" if len(text) > 24 else "")
        conv.updated_at = datetime.now()
        db.commit()

    # 组装上下文：系统提示 + 最近若干条消息
    rows = db.query(AiMessage).filter(
        AiMessage.conversation_id == conv_id).order_by(AiMessage.id.asc()).all()
    rows = rows[-MAX_HISTORY * 2:]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [{"role": m.role, "content": m.content} for m in rows]

    async def gen():
        full = ""
        try:
            if not config.DEEPSEEK_API_KEY:
                yield _sse({"content": "AI 助手尚未配置密钥，请联系管理员。"})
                yield "data: [DONE]\n\n"
                return
            timeout = httpx.Timeout(90.0, connect=10.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream(
                    "POST", f"{config.DEEPSEEK_BASE_URL}/chat/completions",
                    headers={"Authorization": f"Bearer {config.DEEPSEEK_API_KEY}"},
                    json={
                        "model": config.DEEPSEEK_MODEL,
                        "messages": messages,
                        "stream": True,
                        "temperature": 0.7,
                        "max_tokens": MAX_TOKENS,
                    },
                ) as resp:
                    if resp.status_code != 200:
                        body = (await resp.aread()).decode("utf-8", "ignore")[:300]
                        msg = "AI 服务暂时不可用，请稍后再试。"
                        if resp.status_code in (401, 403):
                            msg = "AI 服务密钥无效，请联系管理员检查配置。"
                        elif resp.status_code == 402:
                            msg = "AI 服务额度不足，请联系管理员充值后再试。"
                        yield _sse({"content": msg})
                        print("[AI] DeepSeek 返回 %s：%s" % (resp.status_code, body))
                        yield "data: [DONE]\n\n"
                        return

                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            break
                        try:
                            chunk = json.loads(payload)
                        except json.JSONDecodeError:
                            continue
                        delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content") or ""
                        if delta:
                            full += delta
                            yield _sse({"content": delta})
            yield "data: [DONE]\n\n"
        except httpx.HTTPError as e:
            print("[AI] 网络错误：%s" % e)
            yield _sse({"content": "\n\n（网络连接失败，请检查网络后重试，或联系社区管理员。）"})
            yield "data: [DONE]\n\n"
        finally:
            # 保存助手回复（包括用户中途停止生成时的部分内容），使用独立会话避免请求会话已关闭
            if full.strip():
                db2 = SessionLocal()
                try:
                    db2.add(AiMessage(conversation_id=conv_id, role="assistant", content=full))
                    conv2 = db2.get(AiConversation, conv_id)
                    if conv2 is not None:
                        conv2.updated_at = datetime.now()
                    db2.commit()
                finally:
                    db2.close()

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------- 管理端：AI 使用记录（社区服务管理与安全审计） ----------------
def _admin_conv_out(c: AiConversation, message_count: int = 0) -> dict:
    u = c.user
    return {
        "id": c.id, "user_id": c.user_id,
        "username": u.username if u else None,
        "real_name": u.real_name if u else None,
        "role": u.role if u else None,
        "avatar": u.avatar if u else None,
        "title": c.title, "message_count": message_count,
        "created_at": c.created_at, "updated_at": c.updated_at,
    }


@admin_router.get("/ai/stats")
def admin_ai_stats(db: Session = Depends(get_db)):
    """AI 使用统计：使用人数、会话数、消息数、今日使用"""
    conv_count = db.query(func.count(AiConversation.id)).scalar() or 0
    msg_count = db.query(func.count(AiMessage.id)).scalar() or 0
    user_count = db.query(func.count(func.distinct(AiConversation.user_id))).scalar() or 0
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_msgs = db.query(func.count(AiMessage.id)).filter(
        AiMessage.created_at >= today).scalar() or 0
    today_users = db.query(func.count(func.distinct(AiConversation.user_id))).join(
        AiMessage, AiMessage.conversation_id == AiConversation.id
    ).filter(AiMessage.created_at >= today).scalar() or 0
    return {
        "user_count": user_count,
        "conversation_count": conv_count,
        "message_count": msg_count,
        "today_user_count": today_users,
        "today_message_count": today_msgs,
    }


@admin_router.get("/ai/conversations")
def admin_ai_conversations(keyword: str = None, role: str = None,
                           page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                           db: Session = Depends(get_db)):
    """所有用户的 AI 会话列表（可按用户/标题搜索、按角色筛选）"""
    q = db.query(AiConversation).options(joinedload(AiConversation.user)).join(
        User, AiConversation.user_id == User.id).filter(User.is_system == 0)
    if keyword:
        q = q.filter(or_(
            User.real_name.contains(keyword),
            User.username.contains(keyword),
            AiConversation.title.contains(keyword),
        ))
    if role:
        q = q.filter(User.role == role)
    total = q.count()
    rows = q.order_by(AiConversation.updated_at.desc()).offset(
        (page - 1) * size).limit(size).all()
    ids = [c.id for c in rows]
    counts = dict(db.query(AiMessage.conversation_id, func.count(AiMessage.id)).filter(
        AiMessage.conversation_id.in_(ids)).group_by(AiMessage.conversation_id).all()) if ids else {}
    return {"total": total,
            "items": [_admin_conv_out(c, counts.get(c.id, 0)) for c in rows]}


@admin_router.get("/ai/conversations/{conv_id}/messages")
def admin_ai_messages(conv_id: int, db: Session = Depends(get_db)):
    """查看某个会话的完整聊天记录"""
    c = db.query(AiConversation).options(joinedload(AiConversation.user)).filter(
        AiConversation.id == conv_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    rows = db.query(AiMessage).filter(
        AiMessage.conversation_id == conv_id).order_by(AiMessage.id.asc()).all()
    return {
        "conversation": _admin_conv_out(c, len(rows)),
        "messages": [{"id": m.id, "role": m.role, "content": m.content,
                      "created_at": m.created_at} for m in rows],
    }
