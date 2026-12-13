"""t_hrv_daily 表 ORM 模型（与 blunt-serv 的 HrvDaily 对齐，只读查询用）。

口径：calendar_date 采用佳明口径 = 起床那天（12/11 00:25 睡到 12/12 07:44
记为 12/12），与佳明 App 及 t_sleep_daily 保持一致。
"""

from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class HrvDaily(Base):
    """用户每日 HRV 汇总，对应表 `t_hrv_daily`。"""

    __tablename__ = "t_hrv_daily"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    connect_id: Mapped[int | None] = mapped_column(BigInteger)
    calendar_date: Mapped[date] = mapped_column(Date, index=True)
    hrv_value: Mapped[int | None] = mapped_column(Integer)
    weekly_avg: Mapped[int | None] = mapped_column(Integer)
    last_night_5min_high: Mapped[int | None] = mapped_column(Integer)
    baseline_low: Mapped[int | None] = mapped_column(Integer)
    balanced_low: Mapped[int | None] = mapped_column(Integer)
    balanced_upper: Mapped[int | None] = mapped_column(Integer)
    baseline_marker_value: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str | None] = mapped_column(String(64))
    feedback_phrase: Mapped[str | None] = mapped_column(String(128))
    sleep_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sleep_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
