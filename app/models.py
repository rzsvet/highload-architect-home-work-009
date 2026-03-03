from sqlalchemy import Column, Integer, String, DateTime, func
# Импортируем Base без точки, так как запускаем как скрипт
from database import Base 

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_uuid = Column(String, unique=True, index=True)
    status = Column(String, default="pending")
    created_at = Column(DateTime, server_default=func.now())