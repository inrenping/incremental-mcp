"""HRV（心率变异性）数据相关的 MCP 工具：查询每日 HRV 汇总与单日读数详情。"""

from datetime import date as date_type
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from fastmcp.server.dependencies import get_http_headers

from app.auth import decode_token, get_user_id_from_payload
from app.db import SessionLocal
from app.models.hrv_daily import HrvDaily
from app.models.hrv_reading import HrvReading
from app.models.user import User

DEFAULT_TIMEZONE = "Asia/Shanghai"
# 与 get_heart_rate_history / get_sleep_history 一致：单次最多 31 天
MAX_HISTORY_DAYS = 31


def _current_user_id() -> str | None:
    """从当前请求的 Authorization header 中解析用户 ID（JWT sub 字段）。"""
    headers = get_http_headers(include_all=True)
    auth = headers.get("Authorization") or headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:]
    payload = decode_token(token)
    return get_user_id_from_payload(payload)


def _user_timezone(session, user_id: int) -> str:
    """获取用户的 IANA 时区，缺省用 Asia/Shanghai。"""
    user = session.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    return user.timezone if user and user.timezone else DEFAULT_TIMEZONE


def _iso(value):
    return value.isoformat() if value else None


def _daily_summary(r: HrvDaily) -> dict:
    """每日 HRV 汇总序列化（不含 readings）。"""
    return {
        "date": r.calendar_date.isoformat(),  # 佳明口径：起床那天
        "hrv_value": r.hrv_value,  # 当夜 HRV 均值(ms)
        "weekly_avg": r.weekly_avg,  # 7 天滚动均值(ms)
        "last_night_5min_high": r.last_night_5min_high,  # 当夜 5 分钟峰值(ms)
        "baseline_low": r.baseline_low,  # 个人基线区间下界(ms)，onboarding 期为 null
        "balanced_low": r.balanced_low,
        "balanced_upper": r.balanced_upper,
        "baseline_marker_value": r.baseline_marker_value,
        "status": r.status,  # 佳明状态枚举
        "feedback_phrase": r.feedback_phrase,  # 佳明反馈短语
        "sleep_start_at": _iso(r.sleep_start_at),  # UTC
        "sleep_end_at": _iso(r.sleep_end_at),  # UTC
    }


def get_hrv_history(
    days: int = 7,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """获取当前用户最近 N 天或指定日期范围的每日 HRV 汇总（按日期倒序）。

    注意日期口径：date = 佳明口径的「起床那天」。
    例如想查「12/11 晚上入睡、12/12 早上起床」这一夜的 HRV，传 2026-12-12。

    Args:
        days: 仅当未指定 start_date/end_date 时生效，返回最近多少天的记录，
            默认 7，范围 1-31。
        start_date: 起始日期（含），格式 YYYY-MM-DD，与 end_date 配合使用。
        end_date: 结束日期（含），格式 YYYY-MM-DD，缺省为当前用户时区的今天。

    指定日期范围时最多返回一个月（31 天），超出会截断到最近的 31 天。
    只返回汇总字段，不含夜间逐条读数；需要单日读数请调用 get_daily_hrv。
    缺失的日期不会补数据。需要通过 Authorization: Bearer <JWT> 进行身份验证。
    """
    user_id = _current_user_id()
    if not user_id:
        return {"error": "无法识别当前用户，请检查 JWT"}

    with SessionLocal() as session:
        query = select(HrvDaily).where(HrvDaily.user_id == int(user_id))

        if start_date is not None or end_date is not None:
            tz = ZoneInfo(_user_timezone(session, int(user_id)))
            try:
                start = date_type.fromisoformat(start_date) if start_date else None
                end = date_type.fromisoformat(end_date) if end_date else None
            except ValueError:
                return {"error": "日期格式错误，请使用 YYYY-MM-DD 格式"}

            if end is None:
                end = datetime.now(tz).date()
            if start is None:
                start = end - timedelta(days=MAX_HISTORY_DAYS - 1)
            if start > end:
                return {
                    "error": f"start_date 不能晚于 end_date: {start_date} > {end_date}"
                }
            if (end - start).days >= MAX_HISTORY_DAYS:
                start = end - timedelta(days=MAX_HISTORY_DAYS - 1)

            query = query.where(
                HrvDaily.calendar_date >= start,
                HrvDaily.calendar_date <= end,
            )
            limit = None
        else:
            days = max(1, min(days, MAX_HISTORY_DAYS))
            limit = days

        records = session.execute(
            query.order_by(HrvDaily.calendar_date.desc()).limit(limit)
        ).scalars().all()

    return {"status": "success", "data": [_daily_summary(r) for r in records]}


def get_daily_hrv(date: str | None = None) -> dict:
    """获取当前用户指定日期的 HRV 数据（汇总 + 夜间逐条读数）。

    注意日期口径：date = 佳明口径的「起床那天」。
    例如想查「12/11 晚上入睡、12/12 早上起床」这一夜的 HRV，传 2026-12-12。

    Args:
        date: 日期，格式 YYYY-MM-DD，缺省为当前用户时区的今天。

    readings 为夜间逐条读数（约 5 分钟一条），reading_time_gmt 为 UTC ISO 格式，
    reading_time_local 为设备本地时间。所有时间字段均为 ISO 格式。
    需要通过 Authorization: Bearer <JWT> 进行身份验证。
    """
    user_id = _current_user_id()
    if not user_id:
        return {"error": "无法识别当前用户，请检查 JWT"}

    with SessionLocal() as session:
        tz = ZoneInfo(_user_timezone(session, int(user_id)))

        if date is None:
            query_date = datetime.now(tz).date()
        else:
            try:
                query_date = date_type.fromisoformat(date)
            except ValueError:
                return {"error": f"日期格式错误，请使用 YYYY-MM-DD 格式: {date}"}

        daily = session.execute(
            select(HrvDaily).where(
                HrvDaily.user_id == int(user_id),
                HrvDaily.calendar_date == query_date,
            )
        ).scalar_one_or_none()

        if daily is None:
            return {"status": "success", "data": None, "message": "该日期无 HRV 记录"}

        # 子表无 user_id，必须经 daily_id 关联主表来保证用户隔离
        readings = session.execute(
            select(HrvReading)
            .where(HrvReading.daily_id == daily.id)
            .order_by(HrvReading.reading_time_gmt)
        ).scalars().all()

    return {
        "status": "success",
        "data": {
            "daily": _daily_summary(daily),
            "readings": [
                {
                    "reading_time_gmt": _iso(x.reading_time_gmt),
                    "reading_time_local": _iso(x.reading_time_local),
                    "hrv_value": x.hrv_value,
                }
                for x in readings
            ],
        },
    }
