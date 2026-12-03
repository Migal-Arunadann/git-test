from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import crud
from app.database import Base, engine, get_db
from app.models import Task, TaskPriority, TaskStatus
from app.schemas import SortOption, TaskCreate, TaskResponse, TaskUpdate


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables on application startup."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Task Management API",
    description="REST API to create, read, update, and delete tasks with filtering, sorting, and status workflow.",
    version="1.0.0",
    lifespan=lifespan,
)


def _get_task_or_404(db: Session, task_id: int) -> Task:
    task = crud.get_task(db, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id {task_id} not found",
        )
    return task


@app.post(
    "/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task",
)
def create_task(task_in: TaskCreate, db: Session = Depends(get_db)) -> Task:
    """Create a new task starting with 'pending' status."""
    return crud.create_task(db, task_in)


@app.get(
    "/tasks",
    response_model=list[TaskResponse],
    summary="List tasks",
)
def list_tasks(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = Query(default=None),
    sort: SortOption | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[Task]:
    """List tasks with optional status/priority filtering and sorting."""
    return crud.get_tasks(db, status=status_filter, priority=priority, sort=sort)


@app.get(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="Get a task",
)
def get_task(task_id: int, db: Session = Depends(get_db)) -> Task:
    """Retrieve a single task by ID."""
    return _get_task_or_404(db, task_id)


@app.put(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="Update a task",
)
def update_task(
    task_id: int, task_in: TaskUpdate, db: Session = Depends(get_db)
) -> Task:
    """Update a task's fields and/or advance its status."""
    db_task = _get_task_or_404(db, task_id)
    try:
        return crud.update_task(db, db_task, task_in)
    except crud.InvalidStatusTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@app.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task",
)
def delete_task(task_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete a task by ID."""
    db_task = _get_task_or_404(db, task_id)
    crud.delete_task(db, db_task)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
