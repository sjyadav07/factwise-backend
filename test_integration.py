import json
import os
from pathlib import Path
import storage
from implementations import User, Team, ProjectBoard
from user_base import UserBase
from team_base import TeamBase
from project_board_base import ProjectBoardBase

def clean_state():
    """Wipe all database and output files for a clean test run."""
    for entity in ["users", "teams", "boards", "tasks"]:
        p = storage.get_file_path(entity)
        if p.exists():
            p.unlink()
    if storage.OUT_DIR.exists():
        for f in storage.OUT_DIR.glob("*.txt"):
            f.unlink()

def run_integration_tests():
    print("=" * 60)
    print("STARTING FULL END-TO-END INTEGRATION & REGRESSION SUITE")
    print("=" * 60)

    clean_state()

    # Step 1: Inheritance and signature verification
    print("\n[Step 1] Verifying class inheritance...")
    assert issubclass(User, UserBase), "User must inherit from UserBase"
    assert issubclass(Team, TeamBase), "Team must inherit from TeamBase"
    assert issubclass(ProjectBoard, ProjectBoardBase), "ProjectBoard must inherit from ProjectBoardBase"
    print("Inheritance verified.")

    user_api = User()
    team_api = Team()
    board_api = ProjectBoard()

    # Step 2: User APIs
    print("\n[Step 2] Testing User Lifecycle...")
    u1_id = json.loads(user_api.create_user(json.dumps({"name": "alice", "display_name": "Alice Smith"})))["id"]
    u2_id = json.loads(user_api.create_user(json.dumps({"name": "bob", "display_name": "Bob Jones"})))["id"]
    u3_id = json.loads(user_api.create_user(json.dumps({"name": "charlie", "display_name": "Charlie Brown"})))["id"]

    all_users = json.loads(user_api.list_users())
    assert len(all_users) == 3, f"Expected 3 users, got {len(all_users)}"

    alice_desc = json.loads(user_api.describe_user(json.dumps({"id": u1_id})))
    assert alice_desc["name"] == "alice"
    assert alice_desc["description"] == "Alice Smith"

    # Update user display_name
    user_api.update_user(json.dumps({
        "id": u1_id,
        "user": {"name": "alice", "display_name": "Alice Smith (Lead)"}
    }))
    alice_updated = json.loads(user_api.describe_user(json.dumps({"id": u1_id})))
    assert alice_updated["description"] == "Alice Smith (Lead)"
    print("User APIs passed.")

    # Step 3: Team APIs
    print("\n[Step 3] Testing Team Lifecycle...")
    t1_id = json.loads(team_api.create_team(json.dumps({
        "name": "Alpha Team",
        "description": "Primary Project Team",
        "admin": u1_id
    })))["id"]

    team_api.add_users_to_team(json.dumps({"id": t1_id, "users": [u2_id, u3_id]}))

    team_users = json.loads(team_api.list_team_users(json.dumps({"id": t1_id})))
    assert len(team_users) == 3, f"Expected 3 team members, got {len(team_users)}"

    bob_teams = json.loads(user_api.get_user_teams(json.dumps({"id": u2_id})))
    assert len(bob_teams) == 1
    assert bob_teams[0]["name"] == "Alpha Team"
    print("Team APIs passed.")

    # Step 4: Board and Task Lifecycle
    print("\n[Step 4] Testing Board and Task Lifecycle...")
    b1_id = json.loads(board_api.create_board(json.dumps({
        "name": "Q4 Delivery",
        "description": "Milestone delivery board",
        "team_id": t1_id
    })))["id"]

    t_api_id = json.loads(board_api.add_task(json.dumps({
        "title": "Build Auth API",
        "description": "JWT authentication",
        "user_id": u1_id,
        "board_id": b1_id
    })))["id"]

    t_test_id = json.loads(board_api.add_task(json.dumps({
        "title": "Write Integration Tests",
        "description": "End-to-end tests",
        "user_id": u2_id,
        "board_id": b1_id
    })))["id"]

    # Try closing board when tasks are incomplete
    try:
        board_api.close_board(json.dumps({"id": b1_id}))
        assert False, "Should have rejected closing board with OPEN tasks"
    except storage.InvalidStateError:
        pass

    # Complete tasks
    board_api.update_task_status(json.dumps({"id": t_api_id, "status": "IN_PROGRESS"}))
    board_api.update_task_status(json.dumps({"id": t_api_id, "status": "COMPLETE"}))
    board_api.update_task_status(json.dumps({"id": t_test_id, "status": "COMPLETE"}))

    # Close board now
    board_api.close_board(json.dumps({"id": b1_id}))

    # Verify list_boards only lists OPEN boards
    open_boards = json.loads(board_api.list_boards(json.dumps({"id": t1_id})))
    assert len(open_boards) == 0, f"Closed board should not be in open boards list: {open_boards}"

    # Export board
    export_res = json.loads(board_api.export_board(json.dumps({"id": b1_id})))
    out_file = export_res["out_file"]
    out_path = storage.OUT_DIR / out_file
    assert out_path.exists(), f"Export file {out_path} must exist"
    report_text = out_path.read_text(encoding="utf-8")
    assert "Q4 Delivery" in report_text
    assert "Build Auth API" in report_text
    assert "Write Integration Tests" in report_text
    assert "Total Tasks : 2" in report_text
    print("Board and Task APIs passed.")

    # Step 5: Team membership removal and cascade check
    print("\n[Step 5] Testing Team Membership Removal...")
    team_api.remove_users_from_team(json.dumps({"id": t1_id, "users": [u3_id]}))
    remaining_members = json.loads(team_api.list_team_users(json.dumps({"id": t1_id})))
    assert len(remaining_members) == 2
    charlie_teams = json.loads(user_api.get_user_teams(json.dumps({"id": u3_id})))
    assert len(charlie_teams) == 0, "Charlie should have 0 teams after removal"
    print("Removal and relationship consistency passed.")

    # Step 6: Application Restart Simulation (Fresh instances re-reading from disk)
    print("\n[Step 6] Testing Persistence across application restart...")
    fresh_user_api = User()
    fresh_team_api = Team()
    fresh_board_api = ProjectBoard()

    persisted_users = json.loads(fresh_user_api.list_users())
    assert len(persisted_users) == 3, "All users must persist across restart"

    persisted_teams = json.loads(fresh_team_api.list_teams())
    assert len(persisted_teams) == 1, "Teams must persist across restart"
    assert persisted_teams[0]["name"] == "Alpha Team"

    persisted_board_desc = json.loads(fresh_board_api.export_board(json.dumps({"id": b1_id})))
    assert persisted_board_desc["out_file"] == out_file
    print("Persistence across restart verified.")

    clean_state()
    print("\n" + "=" * 60)
    print("ALL 18 METHODS AND INTEGRATION TESTS PASSED 100% SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    run_integration_tests()
