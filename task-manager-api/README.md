# Task Management API

A single-user REST API built with **FastAPI**, **SQLAlchemy**, **Pydantic**, and **SQLite** to create, read, update, and delete tasks with filtering, sorting, and an enforced status workflow.

## Features

- **Task CRUD** with `title`, `description`, `status`, `priority` (`low`, `medium`, `high`), `due_date`, `created_at`, and `updated_at`
- **Filtering & Sorting** via query parameters (`status`, `priority`, and `sort`)
- **Enforced Status Workflow**: `pending -> in_progress -> done`
- **Interactive API Docs** served automatically at `/docs`

## Project Structure

```text
task-manager-api/
|-- app/
|   |-- __init__.py
|   |-- main.py        # FastAPI app and routes
|   |-- models.py      # SQLAlchemy models and enums
|   |-- schemas.py     # Pydantic request/response schemas
|   |-- database.py    # SQLite engine and session dependency
|   `-- crud.py        # Database operations and workflow rules
|-- tests/
|   `-- test_tasks.py  # Automated API tests
|-- pyproject.toml     # Pytest configuration
|-- requirements.txt
|-- .gitignore
`-- README.md
```

## Setup & Run Locally

```powershell
# 1. Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the API server
uvicorn app.main:app --reload
```

Open interactive Swagger docs at: `http://127.0.0.1:8000/docs`

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/tasks` | Create a new task (starts as `pending`) |
| `GET` | `/tasks` | List tasks (`?status=`, `?priority=`, `?sort=`) |
| `GET` | `/tasks/{id}` | Retrieve a single task by ID |
| `PUT` | `/tasks/{id}` | Update task fields or advance status |
| `DELETE` | `/tasks/{id}` | Delete a task |

### Query Parameters for `GET /tasks`

- `status`: `pending`, `in_progress`, `done`
- `priority`: `low`, `medium`, `high`
- `sort`: `due_date`, `-due_date`, `priority`, `-priority`, `created_at`, `-created_at`

## Running Tests

```powershell
.\venv\Scripts\pytest.exe -v
```
