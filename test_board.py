import json
import os
from pathlib import Path
from implementations import User, Team, ProjectBoard
import storage

def clean_db():
    for entity in ["users", "teams", "boards", "tasks"]:
        f = storage.get_file_path(entity)
        if f.exists():
            f.unlink()

def test_create_board():
    print("Testing ProjectBoard.create_board()...")
    clean_db()

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Create user and team
    admin_id = json.loads(user_api.create_user(json.dumps({"name": "admin_b", "display_name": "Admin B"})))["id"]
    t1 = json.loads(team_api.create_team(json.dumps({"name": "Core Dev", "description": "Core team", "admin": admin_id})))["id"]
    t2 = json.loads(team_api.create_team(json.dumps({"name": "Web Dev", "description": "Web team", "admin": admin_id})))["id"]

    # 1. Valid board creation
    b1_req = json.dumps({
        "name": "Sprint 1",
        "description": "First sprint board",
        "team_id": t1
    })
    b1_res = json.loads(board_api.create_board(b1_req))
    assert "id" in b1_res
    b1_id = b1_res["id"]
    assert b1_id == "1"

    # Verify board state in db
    boards = storage.load_entity_store("boards")
    assert boards[b1_id]["name"] == "Sprint 1"
    assert boards[b1_id]["status"] == "OPEN"
    assert boards[b1_id]["team_id"] == t1
    assert boards[b1_id]["tasks"] == []

    # 2. Duplicate board name in SAME team -> DuplicateEntityError
    try:
        board_api.create_board(b1_req)
        assert False, "Should have raised DuplicateEntityError for duplicate board in same team"
    except storage.DuplicateEntityError:
        pass

    # 3. Same board name in DIFFERENT team -> Allowed!
    b2_res = json.loads(board_api.create_board(json.dumps({
        "name": "Sprint 1",
        "description": "Sprint for Web Dev",
        "team_id": t2
    })))
    assert b2_res["id"] == "2"

    # 4. Nonexistent team ID -> EntityNotFoundError
    try:
        board_api.create_board(json.dumps({
            "name": "Sprint X",
            "description": "desc",
            "team_id": "9999"
        }))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    # 5. Name > 64 chars -> ValidationError
    try:
        board_api.create_board(json.dumps({
            "name": "B" * 65,
            "description": "desc",
            "team_id": t1
        }))
        assert False, "Should have raised ValidationError for board name > 64 chars"
    except storage.ValidationError:
        pass

    # 6. Description > 128 chars -> ValidationError
    try:
        board_api.create_board(json.dumps({
            "name": "ValidName",
            "description": "D" * 129,
            "team_id": t1
        }))
        assert False, "Should have raised ValidationError for description > 128 chars"
    except storage.ValidationError:
        pass

    print("ProjectBoard.create_board() tests passed successfully!")
    clean_db()

def test_add_task():
    print("Testing ProjectBoard.add_task()...")
    clean_db()

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Setup user, team, board
    user_id = json.loads(user_api.create_user(json.dumps({"name": "dev_user", "display_name": "Developer"})))["id"]
    team_id = json.loads(team_api.create_team(json.dumps({"name": "App Team", "description": "Mobile App", "admin": user_id})))["id"]
    b1_id = json.loads(board_api.create_board(json.dumps({"name": "Sprint 1", "description": "Sprint 1", "team_id": team_id})))["id"]
    b2_id = json.loads(board_api.create_board(json.dumps({"name": "Sprint 2", "description": "Sprint 2", "team_id": team_id})))["id"]

    # 1. Valid task creation with explicit board_id
    task_req = json.dumps({
        "title": "Setup CI/CD",
        "description": "Configure GitHub Actions",
        "user_id": user_id,
        "board_id": b1_id
    })
    res_task = json.loads(board_api.add_task(task_req))
    assert "id" in res_task
    t1_id = res_task["id"]
    assert t1_id == "1"

    # Verify task state in db
    tasks = storage.load_entity_store("tasks")
    assert tasks[t1_id]["title"] == "Setup CI/CD"
    assert tasks[t1_id]["status"] == "OPEN"
    assert tasks[t1_id]["board_id"] == b1_id
    assert tasks[t1_id]["user_id"] == user_id

    # Verify board has task
    boards = storage.load_entity_store("boards")
    assert t1_id in boards[b1_id]["tasks"]

    # 2. Duplicate task title on SAME board -> DuplicateEntityError
    try:
        board_api.add_task(task_req)
        assert False, "Should have raised DuplicateEntityError for duplicate title on same board"
    except storage.DuplicateEntityError:
        pass

    # 3. Same task title on DIFFERENT board -> Allowed
    res_diff = json.loads(board_api.add_task(json.dumps({
        "title": "Setup CI/CD",
        "description": "Configure for Sprint 2",
        "user_id": user_id,
        "board_id": b2_id
    })))
    assert res_diff["id"] == "2"

    # 4. Adding task to a CLOSED board -> InvalidStateError
    boards = storage.load_entity_store("boards")
    boards[b1_id]["status"] = "CLOSED"
    storage.save_entity_store("boards", boards)

    try:
        board_api.add_task(json.dumps({
            "title": "New Task on Closed Board",
            "description": "Desc",
            "user_id": user_id,
            "board_id": b1_id
        }))
        assert False, "Should have raised InvalidStateError when adding to closed board"
    except storage.InvalidStateError:
        pass

    # Restore board status
    boards[b1_id]["status"] = "OPEN"
    storage.save_entity_store("boards", boards)

    # 5. Nonexistent user ID -> EntityNotFoundError
    try:
        board_api.add_task(json.dumps({
            "title": "Task with bad user",
            "description": "Desc",
            "user_id": "9999",
            "board_id": b1_id
        }))
        assert False, "Should have raised EntityNotFoundError for nonexistent user"
    except storage.EntityNotFoundError:
        pass

    # 6. Title > 64 chars -> ValidationError
    try:
        board_api.add_task(json.dumps({
            "title": "T" * 65,
            "description": "Desc",
            "user_id": user_id,
            "board_id": b1_id
        }))
        assert False, "Should have raised ValidationError for title > 64 chars"
    except storage.ValidationError:
        pass

    # 7. Fallback: task added without board_id should find user's team's open board
    res_fallback = json.loads(board_api.add_task(json.dumps({
        "title": "Auto resolved task",
        "description": "Auto board resolution",
        "user_id": user_id
    })))
    assert "id" in res_fallback

    print("ProjectBoard.add_task() tests passed successfully!")
    clean_db()

def test_update_task_status():
    print("Testing ProjectBoard.update_task_status()...")
    clean_db()

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Setup user, team, board, task
    u_id = json.loads(user_api.create_user(json.dumps({"name": "user_ts", "display_name": "Task User"})))["id"]
    t_id = json.loads(team_api.create_team(json.dumps({"name": "Status Team", "description": "desc", "admin": u_id})))["id"]
    b_id = json.loads(board_api.create_board(json.dumps({"name": "Sprint Status", "description": "desc", "team_id": t_id})))["id"]
    task_id = json.loads(board_api.add_task(json.dumps({
        "title": "Status Task",
        "description": "desc",
        "user_id": u_id,
        "board_id": b_id
    })))["id"]

    # 1. Update to IN_PROGRESS
    board_api.update_task_status(json.dumps({"id": task_id, "status": "IN_PROGRESS"}))
    tasks = storage.load_entity_store("tasks")
    assert tasks[task_id]["status"] == "IN_PROGRESS"

    # 2. Update to COMPLETE
    board_api.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))
    tasks = storage.load_entity_store("tasks")
    assert tasks[task_id]["status"] == "COMPLETE"

    # 3. Invalid status -> ValidationError
    try:
        board_api.update_task_status(json.dumps({"id": task_id, "status": "INVALID_STATUS"}))
        assert False, "Should have raised ValidationError for invalid status"
    except storage.ValidationError:
        pass

    # 4. Nonexistent task ID -> EntityNotFoundError
    try:
        board_api.update_task_status(json.dumps({"id": "9999", "status": "OPEN"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent task"
    except storage.EntityNotFoundError:
        pass

    print("ProjectBoard.update_task_status() tests passed successfully!")
    clean_db()

def test_close_board():
    print("Testing ProjectBoard.close_board()...")
    clean_db()

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Setup
    u_id = json.loads(user_api.create_user(json.dumps({"name": "cb_user", "display_name": "Close User"})))["id"]
    t_id = json.loads(team_api.create_team(json.dumps({"name": "CB Team", "description": "desc", "admin": u_id})))["id"]
    b_empty_id = json.loads(board_api.create_board(json.dumps({"name": "Empty Board", "description": "desc", "team_id": t_id})))["id"]
    b_task_id = json.loads(board_api.create_board(json.dumps({"name": "Task Board", "description": "desc", "team_id": t_id})))["id"]

    task_id = json.loads(board_api.add_task(json.dumps({
        "title": "Task To Complete",
        "description": "desc",
        "user_id": u_id,
        "board_id": b_task_id
    })))["id"]

    # 1. Close empty board -> Allowed
    board_api.close_board(json.dumps({"id": b_empty_id}))
    boards = storage.load_entity_store("boards")
    assert boards[b_empty_id]["status"] == "CLOSED"
    assert boards[b_empty_id]["end_time"] is not None

    # 2. Try closing board with OPEN task -> InvalidStateError
    try:
        board_api.close_board(json.dumps({"id": b_task_id}))
        assert False, "Should have raised InvalidStateError for board with OPEN task"
    except storage.InvalidStateError:
        pass

    # 3. Try closing board with IN_PROGRESS task -> InvalidStateError
    board_api.update_task_status(json.dumps({"id": task_id, "status": "IN_PROGRESS"}))
    try:
        board_api.close_board(json.dumps({"id": b_task_id}))
        assert False, "Should have raised InvalidStateError for board with IN_PROGRESS task"
    except storage.InvalidStateError:
        pass

    # 4. Mark task COMPLETE and close board -> Success!
    board_api.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))
    res_close = json.loads(board_api.close_board(json.dumps({"id": b_task_id})))
    assert res_close["id"] == b_task_id

    boards = storage.load_entity_store("boards")
    assert boards[b_task_id]["status"] == "CLOSED"
    assert boards[b_task_id]["end_time"] is not None

    # 5. Nonexistent board ID -> EntityNotFoundError
    try:
        board_api.close_board(json.dumps({"id": "9999"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent board"
    except storage.EntityNotFoundError:
        pass

    print("ProjectBoard.close_board() tests passed successfully!")
    clean_db()

def test_list_boards():
    print("Testing ProjectBoard.list_boards()...")
    clean_db()

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Setup
    u_id = json.loads(user_api.create_user(json.dumps({"name": "lb_user", "display_name": "LB User"})))["id"]
    t_id = json.loads(team_api.create_team(json.dumps({"name": "LB Team", "description": "desc", "admin": u_id})))["id"]

    # 1. Team with no boards
    empty_boards = json.loads(board_api.list_boards(json.dumps({"id": t_id})))
    assert empty_boards == []

    # 2. Create 2 boards
    b1_id = json.loads(board_api.create_board(json.dumps({"name": "Sprint Alpha", "description": "desc", "team_id": t_id})))["id"]
    b2_id = json.loads(board_api.create_board(json.dumps({"name": "Sprint Beta", "description": "desc", "team_id": t_id})))["id"]

    boards_res = json.loads(board_api.list_boards(json.dumps({"id": t_id})))
    assert len(boards_res) == 2
    b_names = [b["name"] for b in boards_res]
    assert "Sprint Alpha" in b_names and "Sprint Beta" in b_names

    # 3. Close Sprint Alpha -> only Sprint Beta should be listed
    board_api.close_board(json.dumps({"id": b1_id}))
    open_boards = json.loads(board_api.list_boards(json.dumps({"id": t_id})))
    assert len(open_boards) == 1
    assert open_boards[0]["id"] == b2_id
    assert open_boards[0]["name"] == "Sprint Beta"

    # 4. Nonexistent team ID -> EntityNotFoundError
    try:
        board_api.list_boards(json.dumps({"id": "9999"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    print("ProjectBoard.list_boards() tests passed successfully!")
    clean_db()

def test_export_board():
    print("Testing ProjectBoard.export_board()...")
    clean_db()

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Setup
    u1_id = json.loads(user_api.create_user(json.dumps({"name": "lead_dev", "display_name": "Lead Developer"})))["id"]
    u2_id = json.loads(user_api.create_user(json.dumps({"name": "qa_eng", "display_name": "QA Engineer"})))["id"]

    t_id = json.loads(team_api.create_team(json.dumps({"name": "FullStack Team", "description": "FullStack Dev", "admin": u1_id})))["id"]
    team_api.add_users_to_team(json.dumps({"id": t_id, "users": [u2_id]}))

    b_id = json.loads(board_api.create_board(json.dumps({"name": "Release 1.0", "description": "MVP Release", "team_id": t_id})))["id"]

    # 1. Export empty board
    res_empty = json.loads(board_api.export_board(json.dumps({"id": b_id})))
    assert "out_file" in res_empty
    out_filename = res_empty["out_file"]
    out_path = storage.OUT_DIR / out_filename
    assert out_path.exists()
    content_empty = out_path.read_text(encoding="utf-8")
    assert "Release 1.0" in content_empty
    assert "MVP Release" in content_empty
    assert "Total Tasks : 0" in content_empty

    # 2. Add tasks with different statuses
    t1_id = json.loads(board_api.add_task(json.dumps({
        "title": "Build Frontend",
        "description": "React components",
        "user_id": u1_id,
        "board_id": b_id
    })))["id"]

    t2_id = json.loads(board_api.add_task(json.dumps({
        "title": "Write Unit Tests",
        "description": "Pytest suite",
        "user_id": u2_id,
        "board_id": b_id
    })))["id"]

    board_api.update_task_status(json.dumps({"id": t1_id, "status": "IN_PROGRESS"}))
    board_api.update_task_status(json.dumps({"id": t2_id, "status": "COMPLETE"}))

    # Export populated board
    res_pop = json.loads(board_api.export_board(json.dumps({"id": b_id})))
    assert res_pop["out_file"] == out_filename
    content_pop = out_path.read_text(encoding="utf-8")
    assert "Build Frontend" in content_pop
    assert "Write Unit Tests" in content_pop
    assert "Lead Developer" in content_pop
    assert "QA Engineer" in content_pop
    assert "Total Tasks : 2" in content_pop
    assert "IN_PROGRESS : 1" in content_pop
    assert "COMPLETE    : 1" in content_pop

    # 3. Nonexistent board ID -> EntityNotFoundError
    try:
        board_api.export_board(json.dumps({"id": "9999"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent board"
    except storage.EntityNotFoundError:
        pass

    # Clean exported file
    if out_path.exists():
        out_path.unlink()

    print("ProjectBoard.export_board() tests passed successfully!")
    clean_db()

if __name__ == "__main__":
    test_create_board()
    test_add_task()
    test_update_task_status()
    test_close_board()
    test_list_boards()
    test_export_board()
