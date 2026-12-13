"""t_hrv_reading 表 ORM 模型（与 blunt-serv 的 HrvReading 对齐，只读查询用）。

夜间逐条 HRV 读数（约 5 分钟一条，一夜 70~90 条），通过 daily_id
关联 t_hrv_daily，自身不带 user_id。
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class HrvReading(Base):
    """HRV 夜间逐条读数，对应表 `t_hrv_reading`。"""

    __tablename__ = "t_hrv_reading"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    daily_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("t_hrv_daily.id", ondelete="CASCADE"), index=True
    )
    hrv_value: Mapped[int] = mapped_column(Integer)
    reading_time_gmt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True
    )
    reading_time_local: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    daily: Mapped["HrvDaily"] = relationship("HrvDaily")
