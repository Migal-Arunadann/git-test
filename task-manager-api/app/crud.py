from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models import Task, TaskPriority, TaskStatus
from app.schemas import SortOption, TaskCreate, TaskUpdate

ALLOWED_STATUS_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.PENDING: {TaskStatus.PENDING, TaskStatus.IN_PROGRESS},
    TaskStatus.IN_PROGRESS: {TaskStatus.IN_PROGRESS, TaskStatus.DONE},
    TaskStatus.DONE: {TaskStatus.DONE},
}


class InvalidStatusTransitionError(ValueError):
    """Raised when a task status update violates the allowed workflow."""

    def __init__(self, current_status: TaskStatus, target_status: TaskStatus) -> None:
        self.current_status = current_status
        self.target_status = target_status
        super().__init__(
            f"Invalid status transition from '{current_status.value}' to '{target_status.value}'. "
            "Allowed workflow: pending -> in_progress -> done."
        )


def create_task(db: Session, task_in: TaskCreate) -> Task:
    """Create and persist a new task starting in 'pending' status."""
    db_task = Task(
        title=task_in.title,
        description=task_in.description,
        status=TaskStatus.PENDING,
        priority=task_in.priority,
        due_date=task_in.due_date,
    )
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task


def get_task(db: Session, task_id: int) -> Task | None:
    """Fetch a single task by ID."""
    return db.get(Task, task_id)


def _build_order_by(sort: SortOption | None) -> list:
    """Map an API sort option to SQLAlchemy ORDER BY expressions."""
    if sort is None:
        return [Task.id.asc()]

    priority_rank = case(
        (Task.priority == TaskPriority.LOW, 1),
        (Task.priority == TaskPriority.MEDIUM, 2),
        (Task.priority == TaskPriority.HIGH, 3),
        else_=0,
    )
    due_date_nulls_last = case((Task.due_date.is_(None), 1), else_=0)

    order_map = {
        SortOption.DUE_DATE_ASC: [due_date_nulls_last, Task.due_date.asc(), Task.id.asc()],
        SortOption.DUE_DATE_DESC: [due_date_nulls_last, Task.due_date.desc(), Task.id.asc()],
        SortOption.PRIORITY_ASC: [priority_rank.asc(), Task.id.asc()],
        SortOption.PRIORITY_DESC: [priority_rank.desc(), Task.id.asc()],
        SortOption.CREATED_AT_ASC: [Task.created_at.asc(), Task.id.asc()],
        SortOption.CREATED_AT_DESC: [Task.created_at.desc(), Task.id.asc()],
    }
    return order_map[sort]


def get_tasks(
    db: Session,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    sort: SortOption | None = None,
) -> list[Task]:
    """List tasks with optional status/priority filtering and sorting."""
    stmt = select(Task)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority)
    stmt = stmt.order_by(*_build_order_by(sort))
    return list(db.scalars(stmt).all())


def update_task(db: Session, db_task: Task, task_in: TaskUpdate) -> Task:
    """Update task fields while enforcing the status workflow."""
    updates = task_in.model_dump(exclude_unset=True)

    if "status" in updates:
        target_status = updates["status"]
        if target_status not in ALLOWED_STATUS_TRANSITIONS[db_task.status]:
            raise InvalidStatusTransitionError(db_task.status, target_status)

    for field, value in updates.items():
        setattr(db_task, field, value)

    db.commit()
    db.refresh(db_task)
    return db_task


def delete_task(db: Session, db_task: Task) -> None:
    """Delete a task from the database."""
    db.delete(db_task)
    db.commit()
