import json
import os
from pathlib import Path
from implementations import User, Team
import storage

def clean_db():
    for entity in ["users", "teams"]:
        f = storage.get_file_path(entity)
        if f.exists():
            f.unlink()

def test_create_team():
    print("Testing Team.create_team()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # Create admin user
    user_res = json.loads(user_api.create_user(json.dumps({"name": "admin_user", "display_name": "Admin User"})))
    admin_id = user_res["id"]

    # 1. Valid team creation
    team_req = json.dumps({
        "name": "Engineering",
        "description": "Core engineering team",
        "admin": admin_id
    })
    res_raw = team_api.create_team(team_req)
    res = json.loads(res_raw)
    assert "id" in res
    team_id = res["id"]
    assert team_id == "1"

    # 2. Duplicate team name -> DuplicateEntityError
    try:
        team_api.create_team(team_req)
        assert False, "Should have raised DuplicateEntityError for duplicate team name"
    except storage.DuplicateEntityError:
        pass

    # 3. Nonexistent admin ID -> EntityNotFoundError
    try:
        team_api.create_team(json.dumps({
            "name": "Marketing",
            "description": "Marketing team",
            "admin": "9999"
        }))
        assert False, "Should have raised EntityNotFoundError for nonexistent admin"
    except storage.EntityNotFoundError:
        pass

    # 4. Name length > 64 chars -> ValidationError
    try:
        team_api.create_team(json.dumps({
            "name": "T" * 65,
            "description": "Desc",
            "admin": admin_id
        }))
        assert False, "Should have raised ValidationError for name > 64 chars"
    except storage.ValidationError:
        pass

    # 5. Description length > 128 chars -> ValidationError
    try:
        team_api.create_team(json.dumps({
            "name": "ValidName",
            "description": "D" * 129,
            "admin": admin_id
        }))
        assert False, "Should have raised ValidationError for description > 128 chars"
    except storage.ValidationError:
        pass

    # 6. Missing fields -> ValidationError
    try:
        team_api.create_team(json.dumps({"name": "NoAdmin"}))
        assert False, "Should have raised ValidationError for missing fields"
    except storage.ValidationError:
        pass

    # 7. Verify persistence
    teams = storage.load_entity_store("teams")
    assert team_id in teams
    assert teams[team_id]["name"] == "Engineering"
    assert teams[team_id]["admin"] == admin_id
    assert admin_id in teams[team_id]["members"]

    print("Team.create_team() tests passed successfully!")
    clean_db()

def test_list_teams():
    print("Testing Team.list_teams()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # 1. Empty list when no teams exist
    assert json.loads(team_api.list_teams()) == []

    # Create admin
    user_res = json.loads(user_api.create_user(json.dumps({"name": "admin1", "display_name": "Admin One"})))
    admin_id = user_res["id"]

    # Create 2 teams
    team_api.create_team(json.dumps({"name": "Team A", "description": "Desc A", "admin": admin_id}))
    team_api.create_team(json.dumps({"name": "Team B", "description": "Desc B", "admin": admin_id}))

    teams_list = json.loads(team_api.list_teams())
    assert len(teams_list) == 2
    names = [t["name"] for t in teams_list]
    assert "Team A" in names and "Team B" in names
    for t in teams_list:
        assert "description" in t
        assert "creation_time" in t
        assert t["admin"] == admin_id

    print("Team.list_teams() tests passed successfully!")
    clean_db()

def test_describe_team():
    print("Testing Team.describe_team()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # Create admin and team
    user_res = json.loads(user_api.create_user(json.dumps({"name": "admin_desc", "display_name": "Admin Desc"})))
    admin_id = user_res["id"]

    team_res = json.loads(team_api.create_team(json.dumps({
        "name": "DevOps",
        "description": "Infrastructure and CI/CD",
        "admin": admin_id
    })))
    team_id = team_res["id"]

    # 1. Describe valid team
    desc = json.loads(team_api.describe_team(json.dumps({"id": team_id})))
    assert desc["name"] == "DevOps"
    assert desc["description"] == "Infrastructure and CI/CD"
    assert desc["admin"] == admin_id
    assert "creation_time" in desc

    # 2. Nonexistent team ID -> EntityNotFoundError
    try:
        team_api.describe_team(json.dumps({"id": "8888"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    # 3. Missing 'id' field -> ValidationError
    try:
        team_api.describe_team(json.dumps({}))
        assert False, "Should have raised ValidationError for missing id"
    except storage.ValidationError:
        pass

    # 4. Empty 'id' -> ValidationError
    try:
        team_api.describe_team(json.dumps({"id": ""}))
        assert False, "Should have raised ValidationError for empty id"
    except storage.ValidationError:
        pass

    print("Team.describe_team() tests passed successfully!")
    clean_db()

def test_update_team():
    print("Testing Team.update_team()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # Create 2 users
    u1 = json.loads(user_api.create_user(json.dumps({"name": "admin_one", "display_name": "Admin One"})))["id"]
    u2 = json.loads(user_api.create_user(json.dumps({"name": "admin_two", "display_name": "Admin Two"})))["id"]

    # Create 2 teams
    t1 = json.loads(team_api.create_team(json.dumps({"name": "Alpha", "description": "Team Alpha", "admin": u1})))["id"]
    t2 = json.loads(team_api.create_team(json.dumps({"name": "Beta", "description": "Team Beta", "admin": u2})))["id"]

    # 1. Valid update of Alpha
    upd_res = json.loads(team_api.update_team(json.dumps({
        "id": t1,
        "team": {
            "name": "Alpha Prime",
            "description": "Updated Alpha Description",
            "admin": u2
        }
    })))
    assert upd_res["id"] == t1

    desc = json.loads(team_api.describe_team(json.dumps({"id": t1})))
    assert desc["name"] == "Alpha Prime"
    assert desc["description"] == "Updated Alpha Description"
    assert desc["admin"] == u2

    # 2. Duplicate team name (changing t2 name to Alpha Prime) -> DuplicateEntityError
    try:
        team_api.update_team(json.dumps({
            "id": t2,
            "team": {"name": "Alpha Prime", "description": "desc", "admin": u2}
        }))
        assert False, "Should have raised DuplicateEntityError for duplicate team name"
    except storage.DuplicateEntityError:
        pass

    # 3. Nonexistent admin ID -> EntityNotFoundError
    try:
        team_api.update_team(json.dumps({
            "id": t1,
            "team": {"name": "Alpha New", "description": "desc", "admin": "9999"}
        }))
        assert False, "Should have raised EntityNotFoundError for nonexistent admin"
    except storage.EntityNotFoundError:
        pass

    # 4. Description > 128 chars -> ValidationError
    try:
        team_api.update_team(json.dumps({
            "id": t1,
            "team": {"name": "Alpha New", "description": "x" * 129, "admin": u1}
        }))
        assert False, "Should have raised ValidationError for long description"
    except storage.ValidationError:
        pass

    # 5. Nonexistent team ID -> EntityNotFoundError
    try:
        team_api.update_team(json.dumps({
            "id": "9999",
            "team": {"name": "Nonexistent", "description": "desc", "admin": u1}
        }))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    print("Team.update_team() tests passed successfully!")
    clean_db()

def test_add_users_to_team():
    print("Testing Team.add_users_to_team()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # Create admin and 3 other users
    admin_id = json.loads(user_api.create_user(json.dumps({"name": "admin_u", "display_name": "Admin"})))["id"]
    u1 = json.loads(user_api.create_user(json.dumps({"name": "u1", "display_name": "User 1"})))["id"]
    u2 = json.loads(user_api.create_user(json.dumps({"name": "u2", "display_name": "User 2"})))["id"]
    u3 = json.loads(user_api.create_user(json.dumps({"name": "u3", "display_name": "User 3"})))["id"]

    team_id = json.loads(team_api.create_team(json.dumps({"name": "Dev", "description": "Dev team", "admin": admin_id})))["id"]

    # 1. Valid addition of users [u1, u2]
    add_req = json.dumps({"id": team_id, "users": [u1, u2]})
    team_api.add_users_to_team(add_req)

    # Verify team members
    teams = storage.load_entity_store("teams")
    members = teams[team_id]["members"]
    assert u1 in members and u2 in members and admin_id in members

    # Adding again should not duplicate
    team_api.add_users_to_team(json.dumps({"id": team_id, "users": [u2, u3]}))
    teams = storage.load_entity_store("teams")
    assert teams[team_id]["members"].count(u2) == 1
    assert u3 in teams[team_id]["members"]

    # 2. More than 50 users -> ValidationError
    too_many_users = [f"user_{i}" for i in range(51)]
    try:
        team_api.add_users_to_team(json.dumps({"id": team_id, "users": too_many_users}))
        assert False, "Should have raised ValidationError for > 50 users"
    except storage.ValidationError:
        pass

    # 3. Nonexistent user ID -> EntityNotFoundError
    try:
        team_api.add_users_to_team(json.dumps({"id": team_id, "users": ["9999"]}))
        assert False, "Should have raised EntityNotFoundError for nonexistent user"
    except storage.EntityNotFoundError:
        pass

    # 4. Nonexistent team ID -> EntityNotFoundError
    try:
        team_api.add_users_to_team(json.dumps({"id": "8888", "users": [u1]}))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    print("Team.add_users_to_team() tests passed successfully!")
    clean_db()

def test_remove_users_from_team():
    print("Testing Team.remove_users_from_team()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # Create admin and 3 users
    admin_id = json.loads(user_api.create_user(json.dumps({"name": "admin_rem", "display_name": "Admin"})))["id"]
    u1 = json.loads(user_api.create_user(json.dumps({"name": "rem1", "display_name": "User 1"})))["id"]
    u2 = json.loads(user_api.create_user(json.dumps({"name": "rem2", "display_name": "User 2"})))["id"]
    u3 = json.loads(user_api.create_user(json.dumps({"name": "rem3", "display_name": "User 3"})))["id"]

    team_id = json.loads(team_api.create_team(json.dumps({"name": "Platform", "description": "Platform team", "admin": admin_id})))["id"]
    team_api.add_users_to_team(json.dumps({"id": team_id, "users": [u1, u2, u3]}))

    # 1. Valid removal of u1 and u2
    team_api.remove_users_from_team(json.dumps({"id": team_id, "users": [u1, u2]}))
    teams = storage.load_entity_store("teams")
    members = teams[team_id]["members"]
    assert u1 not in members
    assert u2 not in members
    assert u3 in members

    # 2. More than 50 users -> ValidationError
    too_many = [f"u_{i}" for i in range(51)]
    try:
        team_api.remove_users_from_team(json.dumps({"id": team_id, "users": too_many}))
        assert False, "Should have raised ValidationError for > 50 users"
    except storage.ValidationError:
        pass

    # 3. Nonexistent team ID -> EntityNotFoundError
    try:
        team_api.remove_users_from_team(json.dumps({"id": "9999", "users": [u3]}))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    print("Team.remove_users_from_team() tests passed successfully!")
    clean_db()

def test_list_team_users():
    print("Testing Team.list_team_users()...")
    clean_db()

    user_api = User()
    team_api = Team()

    # Create admin and 2 users
    admin_id = json.loads(user_api.create_user(json.dumps({"name": "admin_ltu", "display_name": "Admin LTU"})))["id"]
    u1 = json.loads(user_api.create_user(json.dumps({"name": "ltu1", "display_name": "User One"})))["id"]
    u2 = json.loads(user_api.create_user(json.dumps({"name": "ltu2", "display_name": "User Two"})))["id"]

    team_id = json.loads(team_api.create_team(json.dumps({"name": "QA", "description": "QA team", "admin": admin_id})))["id"]
    team_api.add_users_to_team(json.dumps({"id": team_id, "users": [u1, u2]}))

    # 1. List users of QA team
    users_raw = team_api.list_team_users(json.dumps({"id": team_id}))
    team_users = json.loads(users_raw)
    assert len(team_users) == 3 # admin + u1 + u2
    user_ids = [u["id"] for u in team_users]
    assert admin_id in user_ids and u1 in user_ids and u2 in user_ids
    for u in team_users:
        assert "name" in u
        assert "display_name" in u

    # 2. Nonexistent team ID -> EntityNotFoundError
    try:
        team_api.list_team_users(json.dumps({"id": "9999"}))
        assert False, "Should have raised EntityNotFoundError for nonexistent team"
    except storage.EntityNotFoundError:
        pass

    # 3. Missing 'id' field -> ValidationError
    try:
        team_api.list_team_users(json.dumps({}))
        assert False, "Should have raised ValidationError for missing id"
    except storage.ValidationError:
        pass

    print("Team.list_team_users() tests passed successfully!")
    clean_db()

if __name__ == "__main__":
    test_create_team()
    test_list_teams()
    test_describe_team()
    test_update_team()
    test_add_users_to_team()
    test_remove_users_from_team()
    test_list_team_users()
