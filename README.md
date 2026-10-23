# FactWise Team Project Planner

A robust, lightweight Team Project Planner API implemented in Python and Django, adhering strictly to the abstract base interfaces (`UserBase`, `TeamBase`, `ProjectBoardBase`).

---

## 1. Project Overview

The application provides a structured API for managing:
1. **Users** (registration, updates, descriptions, listing, and team discovery).
2. **Teams** (creation, updates, admin designation, membership management up to 50 users per request, and member listing).
3. **Project Boards & Tasks** (board creation, task assignment, status updates across `OPEN` / `IN_PROGRESS` / `COMPLETE`, board closure with completion enforcement, open board listing, and formatted board export).

All methods accept and return standard JSON strings, adhering strictly to documented constraints and error handling specifications.

---

## 2. Architecture & Design Decisions

- **Interface Implementation**: Concrete classes `User`, `Team`, and `ProjectBoard` extend their respective base classes in `implementations.py` without modifying base signatures or return contracts.
- **Django Integration**: Configured with a minimal Django project structure (`manage.py` and `factwise_project/settings.py`) passing Django system checks (`python manage.py check`), while allowing standalone module imports (`from implementations import User, Team, ProjectBoard`) by auto-initializing Django settings.
- **Persistence Layer (`storage.py`)**:
  - All data is stored in the `db/` folder using local JSON files (`users.json`, `teams.json`, `boards.json`, `tasks.json`).
  - **Atomic Safe Writes**: Uses temporary file creation + flush/fsync + atomic `os.replace` to prevent race conditions and data corruption.
  - Data fully survives process and application restarts.
- **Predictable Exception Policy**:
  - Defined explicit exception classes (`ValidationError`, `DuplicateEntityError`, `EntityNotFoundError`, `InvalidStateError`) that all inherit from Python's standard `ValueError`.
  - Ensures clean error handling and compatibility with callers expecting standard exceptions.

---

## 3. Assumptions & Documented Decisions

1. **`User.describe_user()` Description Field**:
   The docstring specifies returning `"description"`. Since users are created with `name` and `display_name`, `display_name` is mapped to the `"description"` key in the response.
2. **`ProjectBoard.add_task()` Board Association**:
   The API supports an explicit `"board_id"` key in the request JSON. If omitted, it automatically resolves to the `OPEN` board belonging to the assigned user's team.
3. **Closing Empty Boards**:
   A board with no tasks can be closed immediately. If tasks exist, all of them must have status `COMPLETE` to close the board.
4. **Team Admin Membership**:
   When a team is created or the admin is updated, the admin user ID is automatically included in the team's membership list.

---

## 4. Setup & Installation

### Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Windows PowerShell / Linux Bash

### Installation Steps
```powershell
# 1. Navigate to the project directory
cd D:\factwise\factwise-python\factwise-python

# 2. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install required dependencies
pip install -r requirements.txt
```

---

## 5. Running Verification & Tests

### Django System Check
```powershell
python manage.py check
```
*Expected: `System check identified no issues (0 silenced).`*

### Running Test Suites
```powershell
# Unit tests
python test_storage.py
python test_user.py
python test_team.py
python test_board.py

# End-to-end integration and regression test
python test_integration.py
```
*Expected: All 18 API methods and edge cases pass with 0 errors.*

---

## 6. API Usage Examples

```python
import json
from implementations import User, Team, ProjectBoard

# 1. User Management
user_api = User()
u1_res = json.loads(user_api.create_user(json.dumps({
    "name": "aditya",
    "display_name": "Aditya Sharma"
})))
user_id = u1_res["id"]

# 2. Team Management
team_api = Team()
t1_res = json.loads(team_api.create_team(json.dumps({
    "name": "Core Platform",
    "description": "Backend infrastructure team",
    "admin": user_id
})))
team_id = t1_res["id"]

# 3. Project Board & Tasks
board_api = ProjectBoard()
b1_res = json.loads(board_api.create_board(json.dumps({
    "name": "Sprint 1",
    "description": "Initial sprint deliverables",
    "team_id": team_id
})))
board_id = b1_res["id"]

task_res = json.loads(board_api.add_task(json.dumps({
    "title": "Database Schema Design",
    "description": "Define persistent entities",
    "user_id": user_id,
    "board_id": board_id
})))
task_id = task_res["id"]

# Update task status and close board
board_api.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))
board_api.close_board(json.dumps({"id": board_id}))

# Export board report to out/ directory
export_res = json.loads(board_api.export_board(json.dumps({"id": board_id})))
print("Exported report:", export_res["out_file"])
```

---

## 7. Submission Checklist

- [x] All 18 required API methods implemented and tested.
- [x] Constraints enforced (uniqueness, boundaries, status validation, max 50 users).
- [x] Django integrated and passing system checks.
- [x] Persistence files stored inside `db/` (excluded from git via `.gitignore`).
- [x] Export files saved in `out/` (readable `.txt` format).
- [x] `requirements.txt` minimal and clean.
- [x] Clean commit history documenting each milestone.
