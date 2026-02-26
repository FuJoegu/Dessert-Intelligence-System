from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

from flask import current_app
from langchain_core.tools import tool

from ..models import Dessert, Order


def _get_timezone():
    tz_name = current_app.config.get("TIMEZONE", "Asia/Shanghai")
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(tz_name)
    except Exception:
        from zoneinfo import ZoneInfo

        return ZoneInfo("Asia/Shanghai")


def _parse_amount(value: Optional[float | str | int]) -> Optional[Decimal]:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _resolve_date_range(date_keyword: Optional[str], date_value: Optional[str]):
    tz = _get_timezone()
    now_local = datetime.now(tz)
    keyword = (date_keyword or "").lower()
    keyword = keyword.replace(" ", "")

    if date_value:
        try:
            target = datetime.strptime(date_value, "%Y-%m-%d")
            start_local = target.replace(tzinfo=tz)
            end_local = start_local + timedelta(days=1)
            return start_local, end_local
        except ValueError:
            pass

    if keyword in {"today", "今天"}:
        start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start_local, start_local + timedelta(days=1)
    if keyword in {"yesterday", "昨天"}:
        end_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        return end_local - timedelta(days=1), end_local
    if keyword in {"thedaybeforeyesterday", "前天"}:
        end_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
        return end_local - timedelta(days=1), end_local
    if keyword in {"last7days", "近7天", "最近7天"}:
        end_local = now_local + timedelta(days=1)
        start_local = now_local - timedelta(days=6)
        start_local = start_local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start_local, end_local
    if keyword in {"thisweek", "本周"}:
        start_local = now_local - timedelta(days=now_local.weekday())
        start_local = start_local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start_local, start_local + timedelta(days=7)
    if keyword in {"thismonth", "本月"}:
        start_local = now_local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if start_local.month == 12:
            end_local = start_local.replace(year=start_local.year + 1, month=1)
        else:
            end_local = start_local.replace(month=start_local.month + 1)
        return start_local, end_local

    return None, None


def _format_datetime_local(value: datetime) -> str:
    tz = _get_timezone()

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(tz).strftime("%Y-%m-%d %H:%M")


@tool
def get_today() -> str:
    """获取今天的日期与当前时间（本地时区）。"""
    tz = _get_timezone()
    now_local = datetime.now(tz)
    weekday_map = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    weekday = weekday_map[now_local.weekday()]
    return (
        f"今天是{now_local.strftime('%Y-%m-%d')}（{weekday}），"
        f"当前时间{now_local.strftime('%H:%M')}"
    )


@tool
def find_orders(
    dessert_name: Optional[str] = None,
    date_keyword: Optional[str] = None,
    date: Optional[str] = None,
    amount: Optional[float] = None,
    tolerance: Optional[float] = None,
    amount_min: Optional[float] = None,
    amount_max: Optional[float] = None,
    limit: int = 5,
) -> str:
    """查询订单。支持按甜品名称、相对时间(today/yesterday/this_week/this_month)或指定日期(YYYY-MM-DD)、金额范围筛选。"""

    query = Order.query

    if dessert_name:
        query = query.filter(Order.dessert_name.like(f"%{dessert_name}%"))

    start_local, end_local = _resolve_date_range(date_keyword, date)
    if start_local and end_local:
        start_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)
        end_utc = end_local.astimezone(timezone.utc).replace(tzinfo=None)
        query = query.filter(Order.created_at >= start_utc, Order.created_at < end_utc)

    min_amount = _parse_amount(amount_min)
    max_amount = _parse_amount(amount_max)

    if amount is not None:
        center = _parse_amount(amount)
        tol = _parse_amount(tolerance) or Decimal("5")
        if center is not None:
            min_amount = center - tol
            max_amount = center + tol

    if min_amount is not None:
        query = query.filter(Order.total_amount >= min_amount)
    if max_amount is not None:
        query = query.filter(Order.total_amount <= max_amount)

    orders = query.order_by(Order.created_at.desc()).limit(limit).all()

    if not orders:
        return "未找到符合条件的订单。"

    lines = [f"共找到 {len(orders)} 笔订单："]
    for item in orders:
        lines.append(
            f"订单#{item.id} {item.dessert_name} ×{item.quantity} "
            f"金额¥{item.total_amount} 下单时间{_format_datetime_local(item.created_at)} "
            f"配送地址{item.address}"
        )
    return "\n".join(lines)


@tool
def get_order_by_id(order_id: int) -> str:
    """根据订单ID查询订单详情。"""
    order = Order.query.get(order_id)
    if not order:
        return "未找到该订单。"
    return (
        f"订单#{order.id} {order.dessert_name} ×{order.quantity} "
        f"金额¥{order.total_amount} 下单时间{_format_datetime_local(order.created_at)} "
        f"配送地址{order.address}"
    )


@tool
def search_desserts(keyword: Optional[str] = None, category: Optional[str] = None, limit: int = 6) -> str:
    """查询甜品信息。支持关键词或分类筛选，返回商品名称与价格。"""
    query = Dessert.query
    if keyword:
        query = query.filter(Dessert.name.like(f"%{keyword}%"))
    if category:
        query = query.filter(Dessert.category == category)

    items = query.order_by(Dessert.created_at.desc()).limit(limit).all()
    if not items:
        return "暂时没有匹配的甜品。"

    lines = ["可选甜品如下："]
    for item in items:
        desc = (item.description or "暂无简介").strip()
        if len(desc) > 40:
            desc = desc[:40] + "..."
        lines.append(f"{item.name}（{item.category}）¥{item.price} - {desc}")
    return "\n".join(lines)


TOOLS = [get_today, find_orders, get_order_by_id, search_desserts]
