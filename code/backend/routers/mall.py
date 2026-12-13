# -*- coding: utf-8 -*-
"""时间分商城接口（多多买菜式社区商城）

功能：
- 商品分类 / 商品浏览 / 购物车（多商品结算）
- 下单：社区自提（提货码）或送货上门（配送费）
- 订单状态：待自提 → 已完成；待配送 → 配送中 → 已完成；未完成前可取消退款
- 志愿者配送：志愿者抢配送单，送达后配送费从商城系统账号转入志愿者账户
- 管理端：分类/商品/自提点/订单管理与提货码核销
- 天地图：地址地理编码（仅作增强，失败不影响下单）

资金设计：
- 用户下单时，商品金额与配送费从用户账户转入商城系统账号（__mall__）；
- 订单取消时从商城账号原路退回；
- 配送完成时，配送费从商城账号转给配送志愿者（商城只做托管，不赚用户时间分）。
"""
import json
import math
import random
import string
from datetime import date, datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

import config
from auth import get_current_user, require_role
from database import get_db
from geocode import geocode
from models import (
    CartItem, ExchangeItem, ExchangeOrder, ExchangeOrderItem, GoodsCategory,
    PickupPoint, TimeAccount, TimeTransaction, User,
)
from routers.pool import _transfer
from schemas import (
    CartAddIn, CartUpdateIn, MallCategoryIn, MallItemIn, MallOrderCreateIn,
    MallVerifyIn, PickupPointIn,
)

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

MALL_USERNAME = "__mall__"
DELIVERY_FEE = 30          # 配送费（时间分/单）
PICKUP_DAYS = 1            # 次日自提


# ---------------- 工具 ----------------
def _mall_user(db: Session) -> User:
    u = db.query(User).filter(User.username == MALL_USERNAME, User.is_system == 1).first()
    if u is None:
        raise HTTPException(status_code=500, detail="商城账户未初始化，请执行建库脚本")
    return u


def _category_out(c: GoodsCategory) -> dict:
    return {"id": c.id, "name": c.name, "sort": c.sort, "status": c.status}


def _item_out(i: ExchangeItem) -> dict:
    return {
        "id": i.id, "name": i.name, "price": int(i.price), "stock": i.stock,
        "description": i.description, "attributes": i.attributes,
        "image": i.image, "status": i.status,
        "category_id": i.category_id,
        "category_name": i.category.name if i.category else None,
        "unit": i.unit, "emoji": i.emoji, "sales": i.sales or 0, "sort": i.sort or 0,
    }


def _pickup_out(p: PickupPoint) -> dict:
    return {
        "id": p.id, "name": p.name, "address": p.address,
        "lng": float(p.lng) if p.lng is not None else None,
        "lat": float(p.lat) if p.lat is not None else None,
        "open_hours": p.open_hours, "phone": p.phone, "status": p.status,
        "creator_id": p.creator_id,
    }


def _order_item_out(oi: ExchangeOrderItem) -> dict:
    return {"id": oi.id, "item_id": oi.item_id, "item_name": oi.item_name,
            "price": int(oi.price), "quantity": oi.quantity, "subtotal": int(oi.subtotal)}


def _order_out(o: ExchangeOrder) -> dict:
    return {
        "id": o.id, "order_no": o.order_no,
        "user_id": o.user_id,
        "user_name": o.user.real_name if o.user else None,
        "user_phone": o.user.phone if o.user else None,
        "fulfillment": o.fulfillment,
        "pickup_point_id": o.pickup_point_id,
        "pickup_point_name": o.pickup_point.name if o.pickup_point else None,
        "pickup_point_address": o.pickup_point.address if o.pickup_point else None,
        "pickup_code": o.pickup_code,
        "pickup_date": o.pickup_date.isoformat() if o.pickup_date else None,
        "delivery_address": o.delivery_address,
        "goods_amount": int(o.goods_amount),
        "delivery_fee": int(o.delivery_fee),
        "total_amount": int(o.total_amount),
        "status": o.status,
        "courier_id": o.courier_id,
        "courier_name": o.courier.real_name if o.courier else None,
        "courier_fee": int(o.courier_fee or 0),
        "remark": o.remark,
        "created_at": o.created_at,
        "completed_at": o.completed_at,
        "cancelled_at": o.cancelled_at,
        "items": [_order_item_out(x) for x in (o.items or [])],
        "item_count": sum(x.quantity for x in (o.items or [])),
    }


def _order_query(db: Session):
    return db.query(ExchangeOrder).options(
        joinedload(ExchangeOrder.user),
        joinedload(ExchangeOrder.pickup_point),
        joinedload(ExchangeOrder.courier),
        joinedload(ExchangeOrder.items),
    )


def _haversine(lng1: float, lat1: float, lng2: float, lat2: float) -> int:
    """两点距离（米）"""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(round(2 * r * math.asin(math.sqrt(a))))


def _gen_order_no(db: Session) -> str:
    while True:
        no = "M" + datetime.now().strftime("%Y%m%d%H%M%S") + "".join(
            random.choices(string.digits, k=4))
        if db.query(ExchangeOrder).filter(ExchangeOrder.order_no == no).first() is None:
            return no


def _gen_pickup_code(db: Session) -> str:
    for _ in range(30):
        code = "".join(random.choices(string.digits, k=6))
        if db.query(ExchangeOrder).filter(ExchangeOrder.pickup_code == code).first() is None:
            return code
    raise HTTPException(status_code=500, detail="提货码生成失败，请稍后重试")


def _cart_data(db: Session, user: User) -> dict:
    rows = db.query(CartItem).options(joinedload(CartItem.item)).filter(
        CartItem.user_id == user.id).order_by(CartItem.id).all()
    items = []
    goods_amount = 0
    count = 0
    for r in rows:
        it = r.item
        if it is None:
            continue
        subtotal = int(it.price) * r.quantity
        goods_amount += subtotal
        count += r.quantity
        items.append({
            "id": r.id, "item_id": it.id, "name": it.name,
            "price": int(it.price), "stock": it.stock, "unit": it.unit,
            "emoji": it.emoji, "category_name": it.category.name if it.category else None,
            "quantity": r.quantity, "subtotal": subtotal,
            "status": it.status,
        })
    return {"items": items, "goods_amount": goods_amount, "count": count}


# ---------------- 用户端：商品与购物车 ----------------
@router.get("/mall/categories")
def mall_categories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(GoodsCategory).filter(GoodsCategory.status == 1).order_by(
        GoodsCategory.sort, GoodsCategory.id).all()
    return [_category_out(c) for c in rows]


@router.get("/mall/items")
def mall_items(category_id: int = None, keyword: str = None,
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(ExchangeItem).options(joinedload(ExchangeItem.category)).filter(
        ExchangeItem.status == 1)
    if category_id:
        q = q.filter(ExchangeItem.category_id == category_id)
    if keyword:
        q = q.filter(ExchangeItem.name.contains(keyword))
    rows = q.order_by(ExchangeItem.sort, ExchangeItem.id).limit(200).all()
    return [_item_out(i) for i in rows]


@router.get("/mall/pickup-points")
def mall_pickup_points(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(PickupPoint).filter(PickupPoint.status == 1).order_by(PickupPoint.id).all()
    return {
        "items": [_pickup_out(p) for p in rows],
        "home": {
            "lng": float(user.home_lng) if user.home_lng is not None else None,
            "lat": float(user.home_lat) if user.home_lat is not None else None,
            "address": user.address,
        },
    }


@router.post("/mall/pickup-points")
def suggest_pickup_point(data: PickupPointIn, user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """居民在地图上点选添加自提点（立即生效，管理员可在后台修改/停用）"""
    if data.lng is None or data.lat is None:
        raise HTTPException(status_code=400, detail="请在地图上选择位置")
    if not data.name.strip() or not data.address.strip():
        raise HTTPException(status_code=400, detail="请填写自提点名称和地址")
    count = db.query(func.count(PickupPoint.id)).filter(
        PickupPoint.creator_id == user.id).scalar() or 0
    if count >= 20:
        raise HTTPException(status_code=400, detail="您添加的自提点数量已达上限")
    p = PickupPoint(
        name=data.name.strip()[:100], address=data.address.strip()[:255],
        lng=data.lng, lat=data.lat,
        open_hours=(data.open_hours or "").strip() or None,
        phone=(data.phone or "").strip() or None,
        status=1, creator_id=user.id,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return _pickup_out(p)


@router.get("/mall/items/{item_id}")
def mall_item_detail(item_id: int, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """商品详情（含规格参数、库存、销量）"""
    i = db.query(ExchangeItem).options(joinedload(ExchangeItem.category)).filter(
        ExchangeItem.id == item_id, ExchangeItem.status == 1).first()
    if i is None:
        raise HTTPException(status_code=404, detail="商品不存在或已下架")
    out = _item_out(i)
    out["description"] = i.description
    return out


@router.get("/mall/geocode")
def mall_geocode(address: str, user: User = Depends(get_current_user)):
    """地址地理编码（天地图；失败返回空坐标，不影响下单）"""
    coords = geocode(address)
    return {"lng": coords[0] if coords else None, "lat": coords[1] if coords else None}


@router.get("/mall/poi")
def mall_poi(lng: float, lat: float, keyword: str = "多多买菜",
             radius_km: float = 8.0, user: User = Depends(get_current_user)):
    """周边 POI 搜索（天地图搜索服务）：用于展示实时定位附近的自提点/门店

    说明：天地图为外部数据源，覆盖不保证；失败或没有结果时返回空列表，
    不影响平台自提点与下单流程。
    """
    if not config.TIANDITU_KEY:
        return {"items": [], "message": "未配置天地图密钥"}
    radius_km = max(0.5, min(radius_km, 20.0))
    dlat = radius_km / 111.0
    dlng = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.25))
    bound = f"{lng - dlng:.6f},{lat - dlat:.6f},{lng + dlng:.6f},{lat + dlat:.6f}"
    post = json.dumps({
        "keyWord": keyword or "多多买菜",
        "level": 12, "mapBound": bound, "queryType": 1, "start": 0, "count": 30,
    }, ensure_ascii=False)
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                "https://api.tianditu.gov.cn/v2/search",
                params={"postStr": post, "type": "query", "tk": config.TIANDITU_KEY},
                headers={"Referer": config.TIANDITU_REFERER, "User-Agent": "Mozilla/5.0"},
            )
            if resp.status_code != 200:
                return {"items": [], "message": "天地图搜索暂不可用"}
            data = resp.json()
    except Exception:
        return {"items": [], "message": "天地图搜索暂不可用"}

    items = []
    for p in data.get("pois") or []:
        lonlat = (p.get("lonlat") or "").split(",")
        if len(lonlat) != 2:
            continue
        try:
            plng, plat = float(lonlat[0]), float(lonlat[1])
        except ValueError:
            continue
        dist = _haversine(lng, lat, plng, plat)
        if dist <= radius_km * 1000:
            items.append({
                "name": p.get("name") or keyword,
                "address": p.get("address") or "",
                "lng": plng, "lat": plat, "distance": dist,
            })
    items.sort(key=lambda x: x["distance"])
    items = items[:20]
    return {"items": items,
            "message": "" if items else "附近未找到相关自提点（天地图数据覆盖有限）"}


@router.get("/mall/cart")
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _cart_data(db, user)


@router.post("/mall/cart")
def add_cart(data: CartAddIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.get(ExchangeItem, data.item_id)
    if item is None or item.status != 1:
        raise HTTPException(status_code=404, detail="商品不存在或已下架")
    if item.stock <= 0:
        raise HTTPException(status_code=400, detail="该商品已售罄")
    row = db.query(CartItem).filter(
        CartItem.user_id == user.id, CartItem.item_id == item.id).first()
    qty = (row.quantity if row else 0) + data.quantity
    if qty > item.stock:
        raise HTTPException(status_code=400, detail=f"库存不足（当前库存 {item.stock}）")
    if row:
        row.quantity = qty
    else:
        db.add(CartItem(user_id=user.id, item_id=item.id, quantity=qty))
    db.commit()
    return _cart_data(db, user)


@router.put("/mall/cart/{item_id}")
def update_cart(item_id: int, data: CartUpdateIn, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    row = db.query(CartItem).filter(
        CartItem.user_id == user.id, CartItem.item_id == item_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="购物车中没有该商品")
    if data.quantity == 0:
        db.delete(row)
    else:
        item = db.get(ExchangeItem, item_id)
        if item and data.quantity > item.stock:
            raise HTTPException(status_code=400, detail=f"库存不足（当前库存 {item.stock}）")
        row.quantity = data.quantity
    db.commit()
    return _cart_data(db, user)


@router.delete("/mall/cart/{item_id}")
def remove_cart(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(CartItem).filter(
        CartItem.user_id == user.id, CartItem.item_id == item_id).delete()
    db.commit()
    return _cart_data(db, user)


@router.delete("/mall/cart")
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    return _cart_data(db, user)


# ---------------- 用户端：下单与订单 ----------------
@router.post("/mall/orders")
def create_order(data: MallOrderCreateIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """购物车结算：商品分 + 配送费走真实转账（商城系统账号托管）"""
    cart = db.query(CartItem).filter(CartItem.user_id == user.id).order_by(
        CartItem.item_id).all()
    if not cart:
        raise HTTPException(status_code=400, detail="购物车是空的")

    item_ids = sorted({c.item_id for c in cart})
    items = db.query(ExchangeItem).filter(
        ExchangeItem.id.in_(item_ids)).order_by(ExchangeItem.id).with_for_update().all()
    item_map = {i.id: i for i in items}
    goods_amount = 0
    for c in cart:
        it = item_map.get(c.item_id)
        if it is None or it.status != 1:
            raise HTTPException(status_code=400, detail="购物车中包含已下架商品，请刷新后重试")
        if it.stock < c.quantity:
            raise HTTPException(status_code=400, detail=f"「{it.name}」库存不足（剩余 {it.stock}）")
        goods_amount += int(it.price) * c.quantity

    pickup = None
    delivery_fee = 0
    if data.fulfillment == "pickup":
        if not data.pickup_point_id:
            raise HTTPException(status_code=400, detail="请选择自提点")
        pickup = db.get(PickupPoint, data.pickup_point_id)
        if pickup is None or pickup.status != 1:
            raise HTTPException(status_code=400, detail="自提点不可用，请重新选择")
    else:
        if not user.address:
            raise HTTPException(status_code=400,
                                detail="请先在「个人资料」中填写家庭住址，才能送货上门")
        delivery_fee = DELIVERY_FEE

    total = goods_amount + delivery_fee
    account = db.query(TimeAccount).filter(
        TimeAccount.user_id == user.id).with_for_update().first()
    balance = int(account.balance) if account else 0
    if balance < total:
        raise HTTPException(status_code=400,
                            detail=f"时间分余额不足（当前 {balance} 分，本单需 {total} 分）")

    order_no = _gen_order_no(db)
    order = ExchangeOrder(
        order_no=order_no, user_id=user.id, fulfillment=data.fulfillment,
        pickup_point_id=pickup.id if pickup else None,
        pickup_code=_gen_pickup_code(db) if data.fulfillment == "pickup" else None,
        pickup_date=(date.today() + timedelta(days=PICKUP_DAYS)) if data.fulfillment == "pickup" else None,
        delivery_address=user.address if data.fulfillment == "delivery" else None,
        goods_amount=goods_amount, delivery_fee=delivery_fee, total_amount=total,
        status="pending_pickup" if data.fulfillment == "pickup" else "pending_delivery",
        remark=(data.remark or "").strip() or None,
    )
    db.add(order)
    db.flush()

    mall = _mall_user(db)
    _transfer(
        db, user.id, mall.id, goods_amount,
        payer_txn=dict(type="mall_exchange", ref_type="mall", ref_id=order.id,
                       remark=f"商城兑换：{len(cart)} 种商品（订单 {order_no}）"),
        payee_txn=dict(type="mall_exchange", ref_type="mall", ref_id=order.id,
                       remark=f"商城收入：{user.real_name}（订单 {order_no}）"),
    )
    if delivery_fee:
        _transfer(
            db, user.id, mall.id, delivery_fee,
            payer_txn=dict(type="mall_delivery", ref_type="mall", ref_id=order.id,
                           remark=f"商城配送费（订单 {order_no}）"),
            payee_txn=dict(type="mall_delivery", ref_type="mall", ref_id=order.id,
                           remark=f"配送费托管：{user.real_name}（订单 {order_no}）"),
        )

    for c in cart:
        it = item_map[c.item_id]
        it.stock -= c.quantity
        it.sales = (it.sales or 0) + c.quantity
        db.add(ExchangeOrderItem(
            order_id=order.id, item_id=it.id, item_name=it.name,
            price=int(it.price), quantity=c.quantity, subtotal=int(it.price) * c.quantity,
        ))
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    db.refresh(order)
    return _order_out(order)


@router.get("/mall/orders/mine")
def my_orders(status: str = None, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    q = _order_query(db).filter(ExchangeOrder.user_id == user.id)
    if status:
        q = q.filter(ExchangeOrder.status == status)
    rows = q.order_by(ExchangeOrder.id.desc()).limit(100).all()
    return [_order_out(o) for o in rows]


@router.post("/mall/orders/{order_id}/cancel")
def cancel_order(order_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """取消订单：未配送/未自提前可取消，退回商品分与配送费并恢复库存"""
    o = db.query(ExchangeOrder).filter(
        ExchangeOrder.id == order_id).with_for_update().first()
    if o is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    if o.user_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="无权取消该订单")
    if o.status not in ("pending_pickup", "pending_delivery"):
        raise HTTPException(status_code=409, detail="该订单当前不可取消（已配送或已完成）")

    oi = db.query(ExchangeOrderItem).filter(ExchangeOrderItem.order_id == o.id).all()
    ids = sorted({x.item_id for x in oi})
    items = db.query(ExchangeItem).filter(
        ExchangeItem.id.in_(ids)).order_by(ExchangeItem.id).with_for_update().all()
    item_map = {i.id: i for i in items}
    for x in oi:
        it = item_map.get(x.item_id)
        if it is not None:
            it.stock += x.quantity
            it.sales = max(0, (it.sales or 0) - x.quantity)

    mall = _mall_user(db)
    if o.goods_amount:
        _transfer(
            db, mall.id, o.user_id, o.goods_amount,
            payer_txn=dict(type="mall_exchange", ref_type="mall", ref_id=o.id,
                           remark=f"商城订单取消退款（{o.order_no}）"),
            payee_txn=dict(type="mall_exchange", ref_type="mall", ref_id=o.id,
                           remark=f"商城订单退款：{o.order_no}"),
        )
    if o.delivery_fee:
        _transfer(
            db, mall.id, o.user_id, o.delivery_fee,
            payer_txn=dict(type="mall_delivery", ref_type="mall", ref_id=o.id,
                           remark=f"商城配送费退款（{o.order_no}）"),
            payee_txn=dict(type="mall_delivery", ref_type="mall", ref_id=o.id,
                           remark=f"商城配送费退回：{o.order_no}"),
        )
    o.status = "cancelled"
    o.cancelled_at = datetime.now()
    db.commit()
    db.refresh(o)
    return _order_out(o)


# ---------------- 志愿者配送 ----------------
@router.get("/mall/delivery-tasks")
def delivery_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """配送任务：待抢单 + 我已接单配送中"""
    if user.role != "volunteer":
        raise HTTPException(status_code=403, detail="只有志愿者可以参与配送")
    pending = _order_query(db).filter(
        ExchangeOrder.status == "pending_delivery",
        ExchangeOrder.user_id != user.id,
    ).order_by(ExchangeOrder.id).limit(50).all()
    mine = _order_query(db).filter(
        ExchangeOrder.courier_id == user.id,
        ExchangeOrder.status == "delivering",
    ).order_by(ExchangeOrder.id).all()
    return {"pending": [_order_out(o) for o in pending],
            "mine": [_order_out(o) for o in mine],
            "delivery_fee": DELIVERY_FEE}


@router.post("/mall/delivery-tasks/{order_id}/claim")
def claim_delivery(order_id: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if user.role != "volunteer":
        raise HTTPException(status_code=403, detail="只有志愿者可以接配送单")
    o = db.query(ExchangeOrder).filter(
        ExchangeOrder.id == order_id).with_for_update().first()
    if o is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    if o.user_id == user.id:
        raise HTTPException(status_code=400, detail="不能配送自己下的订单")
    if o.status != "pending_delivery":
        raise HTTPException(status_code=409, detail="该订单已被其他志愿者接单或已结束")
    o.status = "delivering"
    o.courier_id = user.id
    db.commit()
    db.refresh(o)
    return {"message": "接单成功，请尽快送达", "order": _order_out(o)}


@router.post("/mall/delivery-tasks/{order_id}/complete")
def complete_delivery(order_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    if user.role != "volunteer":
        raise HTTPException(status_code=403, detail="只有志愿者可以完成配送")
    o = db.query(ExchangeOrder).filter(
        ExchangeOrder.id == order_id).with_for_update().first()
    if o is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    if o.courier_id != user.id or o.status != "delivering":
        raise HTTPException(status_code=409, detail="该订单不是您的配送任务或已完成")
    if o.delivery_fee:
        mall = _mall_user(db)
        _transfer(
            db, mall.id, user.id, o.delivery_fee,
            payer_txn=dict(type="mall_delivery", ref_type="mall", ref_id=o.id,
                           remark=f"配送费支出（订单 {o.order_no}，配送志愿者 {user.real_name}）"),
            payee_txn=dict(type="mall_delivery", ref_type="mall", ref_id=o.id,
                           remark=f"配送所得：订单 {o.order_no}"),
        )
        o.courier_fee = o.delivery_fee
    o.status = "completed"
    o.completed_at = datetime.now()
    db.commit()
    db.refresh(o)
    return {"message": f"配送完成，配送费 {int(o.courier_fee)} 分已到账", "order": _order_out(o)}


# ---------------- 管理端：分类 / 商品 / 自提点 / 订单 ----------------
@admin_router.get("/mall/categories")
def admin_categories(db: Session = Depends(get_db)):
    rows = db.query(GoodsCategory).order_by(GoodsCategory.sort, GoodsCategory.id).all()
    return [_category_out(c) for c in rows]


@admin_router.post("/mall/categories")
def create_category(data: MallCategoryIn, db: Session = Depends(get_db)):
    if db.query(GoodsCategory).filter(GoodsCategory.name == data.name.strip()).first():
        raise HTTPException(status_code=409, detail="分类名称已存在")
    c = GoodsCategory(name=data.name.strip(), sort=data.sort, status=data.status)
    db.add(c)
    db.commit()
    db.refresh(c)
    return _category_out(c)


@admin_router.put("/mall/categories/{cid}")
def update_category(cid: int, data: MallCategoryIn, db: Session = Depends(get_db)):
    c = db.get(GoodsCategory, cid)
    if c is None:
        raise HTTPException(status_code=404, detail="分类不存在")
    dup = db.query(GoodsCategory).filter(
        GoodsCategory.name == data.name.strip(), GoodsCategory.id != cid).first()
    if dup:
        raise HTTPException(status_code=409, detail="分类名称已存在")
    c.name, c.sort, c.status = data.name.strip(), data.sort, data.status
    db.commit()
    return _category_out(c)


@admin_router.get("/mall/items")
def admin_items(keyword: str = None, category_id: int = None, status: int = None,
                db: Session = Depends(get_db)):
    q = db.query(ExchangeItem).options(joinedload(ExchangeItem.category))
    if keyword:
        q = q.filter(ExchangeItem.name.contains(keyword))
    if category_id:
        q = q.filter(ExchangeItem.category_id == category_id)
    if status is not None:
        q = q.filter(ExchangeItem.status == status)
    rows = q.order_by(ExchangeItem.sort, ExchangeItem.id).limit(300).all()
    return [_item_out(i) for i in rows]


@admin_router.post("/mall/items")
def create_item(data: MallItemIn, db: Session = Depends(get_db)):
    if data.category_id and db.get(GoodsCategory, data.category_id) is None:
        raise HTTPException(status_code=400, detail="分类不存在")
    i = ExchangeItem(
        name=data.name.strip(), price=data.price, stock=data.stock,
        description=(data.description or "").strip() or None,
        attributes=(data.attributes or "").strip() or None,
        image=(data.image or "").strip() or None,
        status=data.status, category_id=data.category_id,
        unit=(data.unit or "").strip() or None, emoji=(data.emoji or "").strip() or None,
        sort=data.sort,
    )
    db.add(i)
    db.commit()
    db.refresh(i)
    return _item_out(i)


@admin_router.put("/mall/items/{item_id}")
def update_item(item_id: int, data: MallItemIn, db: Session = Depends(get_db)):
    i = db.get(ExchangeItem, item_id)
    if i is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    if data.category_id and db.get(GoodsCategory, data.category_id) is None:
        raise HTTPException(status_code=400, detail="分类不存在")
    i.name, i.price, i.stock = data.name.strip(), data.price, data.stock
    i.description = (data.description or "").strip() or None
    i.attributes = (data.attributes or "").strip() or None
    i.image = (data.image or "").strip() or None
    i.status, i.category_id = data.status, data.category_id
    i.unit = (data.unit or "").strip() or None
    i.emoji = (data.emoji or "").strip() or None
    i.sort = data.sort
    db.commit()
    db.refresh(i)
    return _item_out(i)


@admin_router.get("/mall/pickup-points")
def admin_pickup_points(db: Session = Depends(get_db)):
    rows = db.query(PickupPoint).order_by(PickupPoint.id).all()
    return [_pickup_out(p) for p in rows]


@admin_router.post("/mall/pickup-points")
def create_pickup_point(data: PickupPointIn, db: Session = Depends(get_db)):
    p = PickupPoint(name=data.name.strip(), address=data.address.strip(),
                    lng=data.lng, lat=data.lat, open_hours=data.open_hours,
                    phone=data.phone, status=data.status)
    db.add(p)
    db.commit()
    db.refresh(p)
    return _pickup_out(p)


@admin_router.put("/mall/pickup-points/{pid}")
def update_pickup_point(pid: int, data: PickupPointIn, db: Session = Depends(get_db)):
    p = db.get(PickupPoint, pid)
    if p is None:
        raise HTTPException(status_code=404, detail="自提点不存在")
    p.name, p.address, p.lng, p.lat = data.name.strip(), data.address.strip(), data.lng, data.lat
    p.open_hours, p.phone, p.status = data.open_hours, data.phone, data.status
    db.commit()
    db.refresh(p)
    return _pickup_out(p)


@admin_router.get("/mall/orders")
def admin_orders(status: str = None, keyword: str = None,
                 page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                 db: Session = Depends(get_db)):
    q = _order_query(db)
    if status:
        q = q.filter(ExchangeOrder.status == status)
    if keyword:
        q = q.join(User, ExchangeOrder.user_id == User.id).filter(or_(
            ExchangeOrder.order_no.contains(keyword),
            User.real_name.contains(keyword),
            User.username.contains(keyword),
        ))
    total = q.count()
    rows = q.order_by(ExchangeOrder.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"total": total, "items": [_order_out(o) for o in rows]}


@admin_router.post("/mall/verify")
def verify_pickup(data: MallVerifyIn, db: Session = Depends(get_db)):
    """自提核销：输入 6 位提货码，订单标记已完成"""
    code = data.code.strip()
    o = db.query(ExchangeOrder).filter(
        ExchangeOrder.pickup_code == code,
        ExchangeOrder.status == "pending_pickup",
    ).with_for_update().first()
    if o is None:
        raise HTTPException(status_code=404, detail="提货码不存在或该订单已核销")
    o.status = "completed"
    o.completed_at = datetime.now()
    db.commit()
    db.refresh(o)
    return {"message": f"核销成功：{o.order_no}", "order": _order_out(o)}


@admin_router.get("/mall/stats")
def mall_stats(db: Session = Depends(get_db)):
    def count(status):
        return db.query(func.count(ExchangeOrder.id)).filter(
            ExchangeOrder.status == status).scalar() or 0

    today = date.today()
    today_orders = db.query(func.count(ExchangeOrder.id)).filter(
        func.date(ExchangeOrder.created_at) == today).scalar() or 0
    gmv = db.query(func.coalesce(func.sum(ExchangeOrder.goods_amount), 0)).filter(
        ExchangeOrder.status != "cancelled").scalar() or 0
    mall = _mall_user(db)
    acc = db.query(TimeAccount).filter(TimeAccount.user_id == mall.id).first()
    return {
        "total_orders": db.query(func.count(ExchangeOrder.id)).scalar() or 0,
        "pending_pickup": count("pending_pickup"),
        "pending_delivery": count("pending_delivery"),
        "delivering": count("delivering"),
        "completed": count("completed"),
        "cancelled": count("cancelled"),
        "today_orders": today_orders,
        "gmv": int(gmv),
        "mall_balance": int(acc.balance) if acc else 0,
        "item_count": db.query(func.count(ExchangeItem.id)).filter(ExchangeItem.status == 1).scalar() or 0,
        "pickup_count": db.query(func.count(PickupPoint.id)).filter(PickupPoint.status == 1).scalar() or 0,
    }
