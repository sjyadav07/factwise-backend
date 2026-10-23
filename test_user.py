import json
import os
from pathlib import Path
from implementations import User
import storage

def clean_db():
    user_file = storage.get_file_path("users")
    if user_file.exists():
        user_file.unlink()

def test_create_user():
    print("Testing User.create_user()...")
    clean_db()

    user_api = User()

    # 1. Valid user creation
    req1 = json.dumps({"name": "aditya", "display_name": "Aditya Sharma"})
    res1_raw = user_api.create_user(req1)
    res1 = json.loads(res1_raw)
    assert "id" in res1
    user1_id = res1["id"]
    assert user1_id == "1"

    # 2. Second user creation
    req2 = json.dumps({"name": "priya", "display_name": "Priya Singh"})
    res2 = json.loads(user_api.create_user(req2))
    assert res2["id"] == "2"

    # 3. Duplicate user name -> DuplicateEntityError
    try:
        user_api.create_user(req1)
        assert False, "Should have raised DuplicateEntityError for duplicate name"
    except storage.DuplicateEntityError:
        pass

    # 4. Name length > 64 chars -> ValidationError
    long_name = "a" * 65
    try:
        user_api.create_user(json.dumps({"name": long_name, "display_name": "Test"}))
        assert False, "Should have raised ValidationError for long name"
    except storage.ValidationError:
        pass

    # 5. Display name length > 64 chars -> ValidationError
    long_display = "b" * 65
    try:
        user_api.create_user(json.dumps({"name": "valid_name", "display_name": long_display}))
        assert False, "Should have raised ValidationError for long display_name"
    except storage.ValidationError:
        pass

    # 6. Missing required field -> ValidationError
    try:
        user_api.create_user(json.dumps({"name": "only_name"}))
        assert False, "Should have raised ValidationError for missing display_name"
    except storage.ValidationError:
        pass

    # 7. Invalid JSON string -> ValidationError
    try:
        user_api.create_user("not a json string")
        assert False, "Should have raised ValidationError for invalid JSON"
    except storage.ValidationError:
        pass

    # 8. Check persistence
    users = storage.load_entity_store("users")
    assert user1_id in users
    assert users[user1_id]["name"] == "aditya"
    assert users[user1_id]["display_name"] == "Aditya Sharma"
    assert "creation_time" in users[user1_id]

    print("User.create_user() tests passed successfully!")
    clean_db()

def test_list_users():
    print("Testing User.list_users()...")
    clean_db()

    user_api = User()

    # 1. When no users exist, should return empty list
    res_empty = json.loads(user_api.list_users())
    assert res_empty == [], f"Expected empty list, got {res_empty}"

    # 2. Create users
    user_api.create_user(json.dumps({"name": "user1", "display_name": "User One"}))
    user_api.create_user(json.dumps({"name": "user2", "display_name": "User Two"}))

    # 3. List users
    users_list = json.loads(user_api.list_users())
    assert len(users_list) == 2
    names = [u["name"] for u in users_list]
    assert "user1" in names and "user2" in names
    for u in users_list:
        assert "display_name" in u
        assert "creation_time" in u

    print("User.list_users() tests passed successfully!")
    clean_db()

def test_describe_user():
    print("Testing User.describe_user()...")
    clean_db()

    user_api = User()

    # Create a user
    res = json.loads(user_api.create_user(json.dumps({"name": "kavita", "display_name": "Kavita Rao"})))
    user_id = res["id"]

    # 1. Describe valid user
    desc_raw = user_api.describe_user(json.dumps({"id": user_id}))
    desc = json.loads(desc_raw)
    assert desc["name"] == "kavita"
    assert desc["description"] == "Kavita Rao"
    assert "creation_time" in desc

    # 2. Nonexistent user ID -> EntityNotFoundError
    try:
        user_api.describe_user(json.dumps({"id": "9999"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent user"
    except storage.EntityNotFoundError:
        pass

    # 3. Missing 'id' field -> ValidationError
    try:
        user_api.describe_user(json.dumps({}))
        assert False, "Should have raised ValidationError for missing id"
    except storage.ValidationError:
        pass

    # 4. Empty 'id' -> ValidationError
    try:
        user_api.describe_user(json.dumps({"id": ""}))
        assert False, "Should have raised ValidationError for empty id"
    except storage.ValidationError:
        pass

    print("User.describe_user() tests passed successfully!")
    clean_db()

def test_update_user():
    print("Testing User.update_user()...")
    clean_db()

    user_api = User()

    # Create user
    res = json.loads(user_api.create_user(json.dumps({"name": "rohit", "display_name": "Rohit V"})))
    user_id = res["id"]

    # 1. Valid update of display_name
    upd_req = json.dumps({
        "id": user_id,
        "user": {
            "name": "rohit",
            "display_name": "Rohit Verma (Senior Dev)"
        }
    })
    res_upd = json.loads(user_api.update_user(upd_req))
    assert res_upd["id"] == user_id

    # Verify update persisted
    desc = json.loads(user_api.describe_user(json.dumps({"id": user_id})))
    assert desc["description"] == "Rohit Verma (Senior Dev)"

    # 2. Attempt to change username -> ValidationError
    try:
        user_api.update_user(json.dumps({
            "id": user_id,
            "user": {
                "name": "new_rohit",
                "display_name": "Rohit"
            }
        }))
        assert False, "Should have raised ValidationError when trying to change username"
    except storage.ValidationError:
        pass

    # 3. Display name > 128 characters -> ValidationError
    try:
        user_api.update_user(json.dumps({
            "id": user_id,
            "user": {
                "name": "rohit",
                "display_name": "x" * 129
            }
        }))
        assert False, "Should have raised ValidationError for display_name > 128 chars"
    except storage.ValidationError:
        pass

    # 4. Nonexistent user -> EntityNotFoundError
    try:
        user_api.update_user(json.dumps({
            "id": "999",
            "user": {
                "name": "rohit",
                "display_name": "Rohit"
            }
        }))
        assert False, "Should have raised EntityNotFoundError for nonexistent user"
    except storage.EntityNotFoundError:
        pass

    print("User.update_user() tests passed successfully!")
    clean_db()

def test_get_user_teams():
    print("Testing User.get_user_teams()...")
    clean_db()
    team_file = storage.get_file_path("teams")
    if team_file.exists():
        team_file.unlink()

    user_api = User()

    # Create user
    res = json.loads(user_api.create_user(json.dumps({"name": "sneha", "display_name": "Sneha Patel"})))
    user_id = res["id"]

    # 1. User with no teams
    teams_empty = json.loads(user_api.get_user_teams(json.dumps({"id": user_id})))
    assert teams_empty == [], f"Expected empty list, got {teams_empty}"

    # 2. Add user to mock team data
    mock_teams = {
        "1": {
            "id": "1",
            "name": "Frontend Team",
            "description": "UI development",
            "admin": user_id,
            "creation_time": "2026-10-23 10:00:00",
            "members": [user_id]
        },
        "2": {
            "id": "2",
            "name": "Backend Team",
            "description": "API development",
            "admin": "99",
            "creation_time": "2026-10-23 10:30:00",
            "members": ["99"]
        }
    }
    storage.save_entity_store("teams", mock_teams)

    # User should only belong to team 1
    user_teams = json.loads(user_api.get_user_teams(json.dumps({"id": user_id})))
    assert len(user_teams) == 1
    assert user_teams[0]["name"] == "Frontend Team"
    assert user_teams[0]["description"] == "UI development"
    assert user_teams[0]["creation_time"] == "2026-10-23 10:00:00"

    # 3. Nonexistent user -> EntityNotFoundError
    try:
        user_api.get_user_teams(json.dumps({"id": "999"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent user"
    except storage.EntityNotFoundError:
        pass

    print("User.get_user_teams() tests passed successfully!")
    clean_db()
    if team_file.exists():
        team_file.unlink()

if __name__ == "__main__":
    test_create_user()
    test_list_users()
    test_describe_user()
    test_update_user()
    test_get_user_teams()
