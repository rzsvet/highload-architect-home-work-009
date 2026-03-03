import os
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
import asyncio
import random
import datetime

# Убираем точки перед именами модулей
from database import get_db, engine, Base, async_session
from models import Task
from pydantic import BaseModel

# Получаем имя инстанса из переменных окружения
INSTANCE_NAME = os.getenv("INSTANCE_NAME", "Unknown_Instance")

# ... (далее код остается без изменений) ...

# Схемы Pydantic
class TaskCreate(BaseModel):
    task_uuid: str

class TaskResponse(BaseModel):
    id: int
    task_uuid: str
    status: str
    created_at: datetime.datetime

    class Config:
        from_attributes = True

app = FastAPI(title="Clustered Task Processing Service")

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    asyncio.create_task(task_worker())

async def task_worker():
    while True:
        async with async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(Task)
                    .where(Task.status == "pending")
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                task = result.scalar_one_or_none()
                
                if task:
                    task.status = "processing"
                    print(f"SERVER [{INSTANCE_NAME}]: Started processing UUID {task.task_uuid}")
                    
            if task:
                delay = random.uniform(1, 3)
                await asyncio.sleep(delay)
                
                async with async_session() as final_session:
                    await final_session.execute(
                        update(Task).where(Task.id == task.id).values(status="completed")
                    )
                    await final_session.commit()
                    print(f"SERVER [{INSTANCE_NAME}]: Completed UUID {task.task_uuid}")
            else:
                await asyncio.sleep(0.5)

@app.post("/tasks/", response_model=TaskResponse)
async def create_task(task_data: TaskCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Task).where(Task.task_uuid == task_data.task_uuid))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="UUID already exists")
    
    new_task = Task(task_uuid=task_data.task_uuid)
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    return new_task

@app.get("/tasks/{task_uuid}", response_model=TaskResponse)
async def get_task_status(task_uuid: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.task_uuid == task_uuid))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task