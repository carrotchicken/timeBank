# -*- coding: utf-8 -*-
import httpx
import pymysql

BASE = 'http://127.0.0.1:8000/api'


def req(method, path, body=None, token=None, params=None):
    r = httpx.request(method, BASE + path, json=body, params=params,
                      headers={'Authorization': 'Bearer ' + token} if token else None)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {}


def login(u, p='123456'):
    return httpx.post(BASE + '/auth/login', json={'username': u, 'password': p}).json()['access_token']


results = []


def check(name, ok, extra=''):
    results.append((name, ok))
    print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(extra) if extra else ''))


def cleanup():
    """清理临时商城测试数据（可重复执行）"""
    conn = pymysql.connect(host='127.0.0.1', port=3306, user='root', password='1234',
                           charset='utf8mb4', database='time_bank')
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username IN ('tb_buyer','tb_courier')")
    ids = [x[0] for x in cur.fetchall()]

    if not ids:
        conn.close()
        return
    fids = ','.join(['%s'] * len(ids))
    params = ids + ids
    cur.execute("SELECT id FROM users WHERE username='__mall__'")
    mall_id = cur.fetchone()[0]
    cur.execute("SELECT id FROM exchange_orders WHERE user_id IN (%s)" % fids, ids)
    order_ids = [x[0] for x in cur.fetchall()]
    if order_ids:
        oids = ','.join(['%s'] * len(order_ids))
        cur.execute("SELECT id, amount FROM time_transactions WHERE user_id=%s AND ref_type='mall' AND ref_id IN (%s)"
                    % ('%s', oids), [mall_id] + order_ids)
        mall_rows = cur.fetchall()
        delta = sum(int(r[1]) for r in mall_rows)
        if mall_rows:
            cur.execute("DELETE FROM time_transactions WHERE id IN (%s)" % ','.join(['%s'] * len(mall_rows)),
                        [r[0] for r in mall_rows])
            cur.execute("UPDATE time_accounts SET balance = balance - %s WHERE user_id=%s", (delta, mall_id))
        cur.execute("DELETE FROM exchange_order_items WHERE order_id IN (%s)" % oids, order_ids)
        cur.execute("DELETE FROM exchange_orders WHERE id IN (%s)" % oids, order_ids)
    cur.execute("DELETE FROM cart_items WHERE user_id IN (%s)" % fids, ids)
    cur.execute("DELETE FROM exchange_items WHERE name LIKE '测试商品-%%'")
    cur.execute("DELETE FROM messages WHERE from_id IN (%s) OR to_id IN (%s)" % (fids, fids), params)
    cur.execute("DELETE FROM friendships WHERE user_id IN (%s) OR friend_id IN (%s)" % (fids, fids), params)
    cur.execute("DELETE FROM time_transactions WHERE user_id IN (%s)" % fids, ids)
    cur.execute("DELETE FROM time_accounts WHERE user_id IN (%s)" % fids, ids)
    cur.execute("DELETE FROM users WHERE id IN (%s)" % fids, ids)
    conn.commit()
    conn.close()
    print('临时数据已清理')


cleanup()

# 临时账号
for u, role, name in [('tb_buyer', 'elder', '商城买家'), ('tb_courier', 'volunteer', '商城配送员')]:
    req('POST', '/auth/register', {'username': u, 'password': '123456', 'real_name': name, 'role': role})
tb, tc, ta = login('tb_buyer'), login('tb_courier'), login('admin')
_, stats_before = req('GET', '/admin/mall/stats', None, ta)
req('PUT', '/users/me/profile', {'age': 68, 'address': '北京市东城区东华门街道',
                                'emergency_contact_name': '家属', 'emergency_contact_phone': '13000000000'}, tb)
_, me = req('GET', '/users/me', None, tb)
req('POST', '/admin/users/%d/adjust' % me['id'], {'amount': 5000, 'remark': '商城测试注资'}, ta)

cats = req('GET', '/mall/categories', None, tb)[1]
pickups = req('GET', '/mall/pickup-points', None, tb)[1]
check('分类/自提点/地图坐标', len(cats) >= 6 and len(pickups['items']) >= 3 and pickups['home']['lng'] is not None,
      '分类 %d，自提点 %d，家庭坐标 %s' % (len(cats), len(pickups['items']), pickups['home']['lng']))

cat_id = cats[0]['id']
_, item1 = req('POST', '/admin/mall/items', {
    'name': '测试商品-苹果', 'price': 100, 'stock': 100, 'category_id': cat_id,
    'unit': '1kg/份', 'emoji': '🍎', 'description': '测试用', 'status': 1}, ta)
_, item2 = req('POST', '/admin/mall/items', {
    'name': '测试商品-鸡蛋', 'price': 50, 'stock': 100, 'category_id': cat_id,
    'unit': '10枚/盒', 'emoji': '🥚', 'description': '测试用', 'status': 1}, ta)
check('管理员创建商品', item1.get('id') and item2.get('id'))

# 购物车：多商品
_, cart = req('POST', '/mall/cart', {'item_id': item1['id'], 'quantity': 2}, tb)
_, cart = req('POST', '/mall/cart', {'item_id': item2['id'], 'quantity': 3}, tb)
check('购物车多商品合计', cart['goods_amount'] == 350 and cart['count'] == 5, cart)

# 送货上门
code, order = req('POST', '/mall/orders', {'fulfillment': 'delivery', 'remark': '请放在门口'}, tb)
check('送货上门下单（含配送费30）',
      code == 200 and order['status'] == 'pending_delivery' and order['total_amount'] == 380,
      order.get('message', order.get('order_no')))
_, me2 = req('GET', '/users/me', None, tb)
check('买家扣分 5000→4620', int(me2['balance']) == 4620, me2['balance'])
check('下单后购物车清空', req('GET', '/mall/cart', None, tb)[1]['count'] == 0)

# 志愿者配送
_, tasks = req('GET', '/mall/delivery-tasks', None, tc)
check('配送任务可见', any(t['id'] == order['id'] for t in tasks['pending']))
code, claim = req('POST', '/mall/delivery-tasks/%d/claim' % order['id'], None, tc)
check('志愿者接单', code == 200 and claim['order']['status'] == 'delivering')
code, done = req('POST', '/mall/delivery-tasks/%d/complete' % order['id'], None, tc)
_, courier = req('GET', '/users/me', None, tc)
check('送达后配送费到账(+30)', code == 200 and int(courier['balance']) == 30, courier['balance'])

# 自提订单
req('POST', '/mall/cart', {'item_id': item1['id'], 'quantity': 1}, tb)
code, pickup_order = req('POST', '/mall/orders', {
    'fulfillment': 'pickup', 'pickup_point_id': pickups['items'][0]['id']}, tb)
check('自提下单生成提货码', code == 200 and pickup_order['pickup_code'] and pickup_order['status'] == 'pending_pickup',
      pickup_order.get('pickup_code'))
code, verify = req('POST', '/admin/mall/verify', {'code': pickup_order['pickup_code']}, ta)
check('管理员提货码核销', code == 200 and verify['order']['status'] == 'completed')

# 取消退款
req('POST', '/mall/cart', {'item_id': item1['id'], 'quantity': 2}, tb)
_, cancel_order = req('POST', '/mall/orders', {
    'fulfillment': 'pickup', 'pickup_point_id': pickups['items'][0]['id']}, tb)
_, me3 = req('GET', '/users/me', None, tb)
before = int(me3['balance'])
code, cancelled = req('POST', '/mall/orders/%d/cancel' % cancel_order['id'], None, tb)
_, me4 = req('GET', '/users/me', None, tb)
check('取消订单退款', code == 200 and cancelled['status'] == 'cancelled' and int(me4['balance']) == before + 200,
      '%s -> %s' % (before, me4['balance']))
_, items = req('GET', '/mall/items', None, tb)
i1 = next(x for x in items if x['id'] == item1['id'])
check('取消后库存恢复（97，销量3）', i1['stock'] == 97 and i1['sales'] == 3, i1)

# 统计（按增量校验，避免受演示/历史订单影响）
_, stats = req('GET', '/admin/mall/stats', None, ta)
check('商城统计（订单/完成/取消/商品分/托管余额增量）',
      stats['total_orders'] - stats_before['total_orders'] == 3
      and stats['completed'] - stats_before['completed'] == 2
      and stats['cancelled'] - stats_before['cancelled'] == 1
      and stats['gmv'] - stats_before['gmv'] == 450
      and stats['mall_balance'] - stats_before['mall_balance'] == 450,
      {k: (stats_before.get(k), stats.get(k)) for k in ['total_orders', 'completed', 'cancelled', 'gmv', 'mall_balance']})

# 天地图地理编码
code, geo = req('GET', '/mall/geocode', None, ta, params={'address': '北京市东城区天安门广场'})
check('天地图地理编码', code == 200 and geo.get('lng') and geo.get('lat'), geo)

print('结果: %d/%d 通过' % (sum(1 for _, ok in results if ok), len(results)))
if not all(ok for _, ok in results):
    print('失败项:', [n for n, ok in results if not ok])


cleanup()
