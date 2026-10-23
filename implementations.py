import json
import os
import django

# Initialize Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'factwise_project.settings')
django.setup()

from user_base import UserBase
from team_base import TeamBase
from project_board_base import ProjectBoardBase

from storage import (
    OUT_DIR,
    load_entity_store,
    save_entity_store,
    parse_json_request,
    generate_next_id,
    get_current_timestamp,
    ValidationError,
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidStateError,
)

ENTITY_USERS = "users"
ENTITY_TEAMS = "teams"
ENTITY_BOARDS = "boards"
ENTITY_TASKS = "tasks"


class User(UserBase):
    """
    Concrete implementation of UserBase interface.
    Persists user data as JSON in db/users.json.
    """

    def create_user(self, request: str) -> str:
        """
        Create a new user.
        :param request: JSON string with 'name' and 'display_name'
        :return: JSON string {"id": "<user_id>"}
        """
        data = parse_json_request(request)

        # Validate required fields
        if "name" not in data or "display_name" not in data:
            raise ValidationError("Fields 'name' and 'display_name' are required.")

        name = data["name"]
        display_name = data["display_name"]

        if not isinstance(name, str) or not isinstance(display_name, str):
            raise ValidationError("'name' and 'display_name' must be strings.")

        name = name.strip()
        display_name = display_name.strip()

        if not name:
            raise ValidationError("'name' cannot be empty.")
        if len(name) > 64:
            raise ValidationError("User name cannot exceed 64 characters.")

        if not display_name:
            raise ValidationError("'display_name' cannot be empty.")
        if len(display_name) > 64:
            raise ValidationError("Display name cannot exceed 64 characters.")

        users = load_entity_store(ENTITY_USERS)

        # Check unique constraint on username
        for user in users.values():
            if user["name"].lower() == name.lower():
                raise DuplicateEntityError(f"User with name '{name}' already exists.")

        user_id = generate_next_id(users)
        creation_time = get_current_timestamp()

        users[user_id] = {
            "id": user_id,
            "name": name,
            "display_name": display_name,
            "creation_time": creation_time,
        }

        save_entity_store(ENTITY_USERS, users)
        return json.dumps({"id": user_id})

    def list_users(self) -> str:
        """
        List all registered users.
        :return: JSON list with user details [ { "name", "display_name", "creation_time" } ]
        """
        users = load_entity_store(ENTITY_USERS)
        result = []
        for user in users.values():
            result.append({
                "name": user["name"],
                "display_name": user["display_name"],
                "creation_time": user["creation_time"]
            })
        return json.dumps(result)

    def describe_user(self, request: str) -> str:
        """
        Describe a user by ID.
        :param request: JSON string {"id": "<user_id>"}
        :return: JSON string {"name": "...", "description": "...", "creation_time": "..."}
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        user_id = str(data["id"]).strip()
        if not user_id:
            raise ValidationError("'id' cannot be empty.")

        users = load_entity_store(ENTITY_USERS)
        if user_id not in users:
            raise EntityNotFoundError(f"User with ID '{user_id}' not found.")

        user = users[user_id]
        response_data = {
            "name": user["name"],
            "description": user.get("display_name", ""),
            "creation_time": user["creation_time"]
        }
        return json.dumps(response_data)

    def update_user(self, request: str) -> str:
        """
        Update an existing user.
        :param request: JSON string with 'id' and 'user' object
        :return: JSON string {"id": "<user_id>"}
        """
        data = parse_json_request(request)
        if "id" not in data or "user" not in data:
            raise ValidationError("Fields 'id' and 'user' are required.")

        user_id = str(data["id"]).strip()
        if not user_id:
            raise ValidationError("'id' cannot be empty.")

        user_payload = data["user"]
        if not isinstance(user_payload, dict):
            raise ValidationError("'user' must be a dictionary.")

        users = load_entity_store(ENTITY_USERS)
        if user_id not in users:
            raise EntityNotFoundError(f"User with ID '{user_id}' not found.")

        current_user = users[user_id]

        # Check name immutability
        if "name" in user_payload:
            new_name = str(user_payload["name"]).strip()
            if len(new_name) > 64:
                raise ValidationError("User name cannot exceed 64 characters.")
            if new_name.lower() != current_user["name"].lower():
                raise ValidationError("User name cannot be updated.")

        # Update display_name
        if "display_name" in user_payload:
            new_display = str(user_payload["display_name"]).strip()
            if not new_display:
                raise ValidationError("'display_name' cannot be empty.")
            if len(new_display) > 128:
                raise ValidationError("Display name cannot exceed 128 characters.")
            current_user["display_name"] = new_display

        save_entity_store(ENTITY_USERS, users)
        return json.dumps({"id": user_id})

    def get_user_teams(self, request: str) -> str:
        """
        Get all teams a user belongs to.
        :param request: JSON string {"id": "<user_id>"}
        :return: JSON list with team details [ { "name", "description", "creation_time" } ]
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        user_id = str(data["id"]).strip()
        if not user_id:
            raise ValidationError("'id' cannot be empty.")

        users = load_entity_store(ENTITY_USERS)
        if user_id not in users:
            raise EntityNotFoundError(f"User with ID '{user_id}' not found.")

        teams = load_entity_store(ENTITY_TEAMS)
        user_teams = []
        for team in teams.values():
            members = team.get("members", [])
            admin_id = team.get("admin")
            if user_id in members or user_id == admin_id:
                user_teams.append({
                    "name": team["name"],
                    "description": team.get("description", ""),
                    "creation_time": team.get("creation_time", "")
                })

        return json.dumps(user_teams)


class Team(TeamBase):
    """
    Concrete implementation of TeamBase interface.
    Persists team data as JSON in db/teams.json.
    """

    def create_team(self, request: str) -> str:
        """
        Create a new team.
        :param request: JSON string with 'name', 'description', 'admin'
        :return: JSON string {"id": "<team_id>"}
        """
        data = parse_json_request(request)

        # Validate required fields
        if "name" not in data or "description" not in data or "admin" not in data:
            raise ValidationError("Fields 'name', 'description', and 'admin' are required.")

        name = data["name"]
        description = data["description"]
        admin_id = str(data["admin"]).strip()

        if not isinstance(name, str) or not isinstance(description, str):
            raise ValidationError("'name' and 'description' must be strings.")

        name = name.strip()
        description = description.strip()

        if not name:
            raise ValidationError("'name' cannot be empty.")
        if len(name) > 64:
            raise ValidationError("Team name cannot exceed 64 characters.")

        if len(description) > 128:
            raise ValidationError("Team description cannot exceed 128 characters.")

        if not admin_id:
            raise ValidationError("'admin' cannot be empty.")

        # Check admin user exists
        users = load_entity_store(ENTITY_USERS)
        if admin_id not in users:
            raise EntityNotFoundError(f"Admin user with ID '{admin_id}' not found.")

        teams = load_entity_store(ENTITY_TEAMS)

        # Check unique team name constraint
        for team in teams.values():
            if team["name"].lower() == name.lower():
                raise DuplicateEntityError(f"Team with name '{name}' already exists.")

        team_id = generate_next_id(teams)
        creation_time = get_current_timestamp()

        teams[team_id] = {
            "id": team_id,
            "name": name,
            "description": description,
            "admin": admin_id,
            "creation_time": creation_time,
            "members": [admin_id],
        }

        save_entity_store(ENTITY_TEAMS, teams)
        return json.dumps({"id": team_id})

    def list_teams(self) -> str:
        """
        List all teams.
        :return: JSON list with team details [ { "name", "description", "creation_time", "admin" } ]
        """
        teams = load_entity_store(ENTITY_TEAMS)
        result = []
        for team in teams.values():
            result.append({
                "name": team["name"],
                "description": team.get("description", ""),
                "creation_time": team.get("creation_time", ""),
                "admin": team["admin"]
            })
        return json.dumps(result)

    def describe_team(self, request: str) -> str:
        """
        Describe a team by ID.
        :param request: JSON string {"id": "<team_id>"}
        :return: JSON string {"name", "description", "creation_time", "admin"}
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        team_id = str(data["id"]).strip()
        if not team_id:
            raise ValidationError("'id' cannot be empty.")

        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        team = teams[team_id]
        response_data = {
            "name": team["name"],
            "description": team.get("description", ""),
            "creation_time": team.get("creation_time", ""),
            "admin": team["admin"]
        }
        return json.dumps(response_data)

    def update_team(self, request: str) -> str:
        """
        Update an existing team.
        :param request: JSON string with 'id' and 'team' object
        :return: JSON string {"id": "<team_id>"}
        """
        data = parse_json_request(request)
        if "id" not in data or "team" not in data:
            raise ValidationError("Fields 'id' and 'team' are required.")

        team_id = str(data["id"]).strip()
        if not team_id:
            raise ValidationError("'id' cannot be empty.")

        team_payload = data["team"]
        if not isinstance(team_payload, dict):
            raise ValidationError("'team' must be a dictionary.")

        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        current_team = teams[team_id]

        # Update name if provided
        if "name" in team_payload:
            new_name = str(team_payload["name"]).strip()
            if not new_name:
                raise ValidationError("Team 'name' cannot be empty.")
            if len(new_name) > 64:
                raise ValidationError("Team name cannot exceed 64 characters.")

            # Check uniqueness against other teams
            for other_id, other_team in teams.items():
                if other_id != team_id and other_team["name"].lower() == new_name.lower():
                    raise DuplicateEntityError(f"Team with name '{new_name}' already exists.")
            current_team["name"] = new_name

        # Update description if provided
        if "description" in team_payload:
            new_desc = str(team_payload["description"]).strip()
            if len(new_desc) > 128:
                raise ValidationError("Team description cannot exceed 128 characters.")
            current_team["description"] = new_desc

        # Update admin if provided
        if "admin" in team_payload:
            new_admin = str(team_payload["admin"]).strip()
            if not new_admin:
                raise ValidationError("Team 'admin' cannot be empty.")

            users = load_entity_store(ENTITY_USERS)
            if new_admin not in users:
                raise EntityNotFoundError(f"Admin user with ID '{new_admin}' not found.")

            current_team["admin"] = new_admin
            members = current_team.setdefault("members", [])
            if new_admin not in members:
                members.append(new_admin)

        save_entity_store(ENTITY_TEAMS, teams)
        return json.dumps({"id": team_id})

    def add_users_to_team(self, request: str):
        """
        Add users to a team.
        :param request: JSON string with 'id' and 'users' list
        :return: JSON string {"id": "<team_id>"}
        """
        data = parse_json_request(request)
        if "id" not in data or "users" not in data:
            raise ValidationError("Fields 'id' and 'users' are required.")

        team_id = str(data["id"]).strip()
        if not team_id:
            raise ValidationError("'id' cannot be empty.")

        users_to_add = data["users"]
        if not isinstance(users_to_add, list):
            raise ValidationError("'users' must be a list of user IDs.")

        if len(users_to_add) > 50:
            raise ValidationError("Cannot add more than 50 users at a time.")

        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        current_team = teams[team_id]
        all_users = load_entity_store(ENTITY_USERS)

        # Validate that all requested users exist
        for uid in users_to_add:
            uid_str = str(uid).strip()
            if not uid_str or uid_str not in all_users:
                raise EntityNotFoundError(f"User with ID '{uid}' not found.")

        # Add unique members
        members = current_team.setdefault("members", [])
        for uid in users_to_add:
            uid_str = str(uid).strip()
            if uid_str not in members:
                members.append(uid_str)

        save_entity_store(ENTITY_TEAMS, teams)
        return json.dumps({"id": team_id})

    def remove_users_from_team(self, request: str):
        """
        Remove users from a team.
        :param request: JSON string with 'id' and 'users' list
        :return: JSON string {"id": "<team_id>"}
        """
        data = parse_json_request(request)
        if "id" not in data or "users" not in data:
            raise ValidationError("Fields 'id' and 'users' are required.")

        team_id = str(data["id"]).strip()
        if not team_id:
            raise ValidationError("'id' cannot be empty.")

        users_to_remove = data["users"]
        if not isinstance(users_to_remove, list):
            raise ValidationError("'users' must be a list of user IDs.")

        if len(users_to_remove) > 50:
            raise ValidationError("Cannot remove more than 50 users at a time.")

        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        current_team = teams[team_id]
        members = current_team.get("members", [])

        # Remove matching user IDs
        to_remove_set = {str(uid).strip() for uid in users_to_remove}
        current_team["members"] = [m for m in members if m not in to_remove_set]

        save_entity_store(ENTITY_TEAMS, teams)
        return json.dumps({"id": team_id})

    def list_team_users(self, request: str) -> str:
        """
        List all users of a team.
        :param request: JSON string {"id": "<team_id>"}
        :return: JSON list with user objects [ { "id", "name", "display_name" } ]
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        team_id = str(data["id"]).strip()
        if not team_id:
            raise ValidationError("'id' cannot be empty.")

        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        current_team = teams[team_id]
        members = list(current_team.get("members", []))
        admin_id = current_team.get("admin")
        if admin_id and admin_id not in members:
            members.append(admin_id)

        all_users = load_entity_store(ENTITY_USERS)
        result = []
        for uid in members:
            if uid in all_users:
                user = all_users[uid]
                result.append({
                    "id": uid,
                    "name": user["name"],
                    "display_name": user["display_name"]
                })

        return json.dumps(result)


class ProjectBoard(ProjectBoardBase):
    """
    Concrete implementation of ProjectBoardBase interface.
    Persists boards in db/boards.json and tasks in db/tasks.json.
    """

    def create_board(self, request: str) -> str:
        """
        Create a new board for a team.
        :param request: JSON string with 'name', 'description', 'team_id', optional 'creation_time'
        :return: JSON string {"id": "<board_id>"}
        """
        data = parse_json_request(request)

        if "name" not in data or "description" not in data or "team_id" not in data:
            raise ValidationError("Fields 'name', 'description', and 'team_id' are required.")

        name = data["name"]
        description = data["description"]
        team_id = str(data["team_id"]).strip()

        if not isinstance(name, str) or not isinstance(description, str):
            raise ValidationError("'name' and 'description' must be strings.")

        name = name.strip()
        description = description.strip()

        if not name:
            raise ValidationError("Board 'name' cannot be empty.")
        if len(name) > 64:
            raise ValidationError("Board name cannot exceed 64 characters.")

        if len(description) > 128:
            raise ValidationError("Board description cannot exceed 128 characters.")

        if not team_id:
            raise ValidationError("'team_id' cannot be empty.")

        # Check team exists
        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        boards = load_entity_store(ENTITY_BOARDS)

        # Check unique board name within the team
        for board in boards.values():
            if str(board.get("team_id")) == team_id and board["name"].lower() == name.lower():
                raise DuplicateEntityError(f"Board with name '{name}' already exists for team '{team_id}'.")

        board_id = generate_next_id(boards)
        creation_time = data.get("creation_time") or get_current_timestamp()

        boards[board_id] = {
            "id": board_id,
            "name": name,
            "description": description,
            "team_id": team_id,
            "creation_time": str(creation_time),
            "status": "OPEN",
            "end_time": None,
            "tasks": []
        }

        save_entity_store(ENTITY_BOARDS, boards)
        return json.dumps({"id": board_id})

    def add_task(self, request: str) -> str:
        """
        Add a task to an OPEN project board.
        :param request: JSON string with 'title', 'description', 'user_id', optional 'board_id'
        :return: JSON string {"id": "<task_id>"}
        """
        data = parse_json_request(request)

        if "title" not in data or "description" not in data or "user_id" not in data:
            raise ValidationError("Fields 'title', 'description', and 'user_id' are required.")

        title = data["title"]
        description = data["description"]
        user_id = str(data["user_id"]).strip()

        if not isinstance(title, str) or not isinstance(description, str):
            raise ValidationError("'title' and 'description' must be strings.")

        title = title.strip()
        description = description.strip()

        if not title:
            raise ValidationError("Task 'title' cannot be empty.")
        if len(title) > 64:
            raise ValidationError("Task title cannot exceed 64 characters.")

        if len(description) > 128:
            raise ValidationError("Task description cannot exceed 128 characters.")

        if not user_id:
            raise ValidationError("'user_id' cannot be empty.")

        # Check assigned user exists
        users = load_entity_store(ENTITY_USERS)
        if user_id not in users:
            raise EntityNotFoundError(f"User with ID '{user_id}' not found.")

        boards = load_entity_store(ENTITY_BOARDS)

        # Resolve board_id
        board_id = None
        if "board_id" in data:
            board_id = str(data["board_id"]).strip()
        elif "board" in data:
            board_id = str(data["board"]).strip()
        elif "team_id" in data:
            team_id = str(data["team_id"]).strip()
            for b in boards.values():
                if str(b.get("team_id")) == team_id and b.get("status") == "OPEN":
                    board_id = b["id"]
                    break
        else:
            # Look up teams of the user
            teams = load_entity_store(ENTITY_TEAMS)
            for t_id, t in teams.items():
                if user_id in t.get("members", []) or user_id == t.get("admin"):
                    for b in boards.values():
                        if str(b.get("team_id")) == str(t_id) and b.get("status") == "OPEN":
                            board_id = b["id"]
                            break
                if board_id:
                    break

        if not board_id or board_id not in boards:
            raise EntityNotFoundError(f"Open board for task not found or board ID '{board_id}' does not exist.")

        target_board = boards[board_id]

        # Constraint: Can only add task to an OPEN board
        if target_board.get("status") != "OPEN":
            raise InvalidStateError(f"Cannot add task to board '{board_id}' with status '{target_board.get('status')}'. Can only add task to an OPEN board.")

        tasks = load_entity_store(ENTITY_TASKS)

        # Constraint: task title must be unique for a board
        for task in tasks.values():
            if str(task.get("board_id")) == board_id and task["title"].lower() == title.lower():
                raise DuplicateEntityError(f"Task with title '{title}' already exists on board '{board_id}'.")

        task_id = generate_next_id(tasks)
        creation_time = data.get("creation_time") or get_current_timestamp()

        tasks[task_id] = {
            "id": task_id,
            "title": title,
            "description": description,
            "user_id": user_id,
            "board_id": board_id,
            "creation_time": str(creation_time),
            "status": "OPEN"
        }

        # Associate task with the board
        board_tasks = target_board.setdefault("tasks", [])
        if task_id not in board_tasks:
            board_tasks.append(task_id)

        save_entity_store(ENTITY_TASKS, tasks)
        save_entity_store(ENTITY_BOARDS, boards)
        return json.dumps({"id": task_id})

    def update_task_status(self, request: str):
        """
        Update the status of a task.
        :param request: JSON string with 'id' and 'status' ('OPEN' | 'IN_PROGRESS' | 'COMPLETE')
        :return: JSON string {"id": "<task_id>"}
        """
        data = parse_json_request(request)
        if "id" not in data or "status" not in data:
            raise ValidationError("Fields 'id' and 'status' are required.")

        task_id = str(data["id"]).strip()
        if not task_id:
            raise ValidationError("'id' cannot be empty.")

        status = str(data["status"]).strip().upper()
        allowed_statuses = {"OPEN", "IN_PROGRESS", "COMPLETE"}
        if status not in allowed_statuses:
            raise ValidationError(f"Invalid status '{data['status']}'. Must be OPEN, IN_PROGRESS, or COMPLETE.")

        tasks = load_entity_store(ENTITY_TASKS)
        if task_id not in tasks:
            raise EntityNotFoundError(f"Task with ID '{task_id}' not found.")

        tasks[task_id]["status"] = status
        save_entity_store(ENTITY_TASKS, tasks)
        return json.dumps({"id": task_id})

    def close_board(self, request: str) -> str:
        """
        Close a project board.
        All tasks on the board must be COMPLETE to close it.
        :param request: JSON string {"id": "<board_id>"}
        :return: JSON string {"id": "<board_id>"}
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        board_id = str(data["id"]).strip()
        if not board_id:
            raise ValidationError("'id' cannot be empty.")

        boards = load_entity_store(ENTITY_BOARDS)
        if board_id not in boards:
            raise EntityNotFoundError(f"Board with ID '{board_id}' not found.")

        current_board = boards[board_id]

        # Check all tasks on this board are COMPLETE
        tasks = load_entity_store(ENTITY_TASKS)
        for task in tasks.values():
            if str(task.get("board_id")) == board_id:
                if task.get("status") != "COMPLETE":
                    raise InvalidStateError(
                        f"Cannot close board '{board_id}': Task '{task['id']}' ({task['title']}) is not COMPLETE."
                    )

        current_board["status"] = "CLOSED"
        current_board["end_time"] = get_current_timestamp()

        save_entity_store(ENTITY_BOARDS, boards)
        return json.dumps({"id": board_id})

    def list_boards(self, request: str) -> str:
        """
        List all open boards for a team.
        :param request: JSON string {"id": "<team_id>"}
        :return: JSON list with board objects [ { "id", "name" } ]
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        team_id = str(data["id"]).strip()
        if not team_id:
            raise ValidationError("'id' cannot be empty.")

        teams = load_entity_store(ENTITY_TEAMS)
        if team_id not in teams:
            raise EntityNotFoundError(f"Team with ID '{team_id}' not found.")

        boards = load_entity_store(ENTITY_BOARDS)
        result = []
        for board in boards.values():
            if str(board.get("team_id")) == team_id and board.get("status") == "OPEN":
                result.append({
                    "id": board["id"],
                    "name": board["name"]
                })

        return json.dumps(result)

    def export_board(self, request: str) -> str:
        """
        Export a board and its tasks to a readable .txt file in the out/ directory.
        :param request: JSON string {"id": "<board_id>"}
        :return: JSON string {"out_file": "<filename>"}
        """
        data = parse_json_request(request)
        if "id" not in data:
            raise ValidationError("Field 'id' is required.")

        board_id = str(data["id"]).strip()
        if not board_id:
            raise ValidationError("'id' cannot be empty.")

        boards = load_entity_store(ENTITY_BOARDS)
        if board_id not in boards:
            raise EntityNotFoundError(f"Board with ID '{board_id}' not found.")

        board = boards[board_id]
        team_id = str(board.get("team_id"))

        teams = load_entity_store(ENTITY_TEAMS)
        team_name = teams.get(team_id, {}).get("name", "Unknown Team")

        users = load_entity_store(ENTITY_USERS)
        tasks = load_entity_store(ENTITY_TASKS)

        # Collect tasks belonging to this board
        board_tasks = []
        for task in tasks.values():
            if str(task.get("board_id")) == board_id:
                board_tasks.append(task)

        # Metrics
        open_count = sum(1 for t in board_tasks if t.get("status") == "OPEN")
        in_prog_count = sum(1 for t in board_tasks if t.get("status") == "IN_PROGRESS")
        complete_count = sum(1 for t in board_tasks if t.get("status") == "COMPLETE")

        # Format presentable text report
        separator = "=" * 80
        sub_sep = "-" * 80
        lines = [
            separator,
            f"{'PROJECT BOARD EXPORT REPORT':^80}",
            separator,
            f"Board ID      : {board['id']}",
            f"Board Name    : {board['name']}",
            f"Description   : {board.get('description', '')}",
            f"Team          : {team_name} (ID: {team_id})",
            f"Status        : {board.get('status', 'OPEN')}",
            f"Created At    : {board.get('creation_time', 'N/A')}",
            f"Closed At     : {board.get('end_time') or 'N/A (Active)'}",
            sub_sep,
            "TASK SUMMARY METRICS:",
            f"  * Total Tasks : {len(board_tasks)}",
            f"  * OPEN        : {open_count}",
            f"  * IN_PROGRESS : {in_prog_count}",
            f"  * COMPLETE    : {complete_count}",
            sub_sep,
            "TASK BREAKDOWN:",
        ]

        if not board_tasks:
            lines.append("  (No tasks currently assigned to this board)")
        else:
            for idx, task in enumerate(board_tasks, start=1):
                u_id = str(task.get("user_id", ""))
                assigned_user = users.get(u_id, {})
                user_label = f"{assigned_user.get('name', 'Unknown')} ({assigned_user.get('display_name', 'N/A')})"
                lines.extend([
                    f"  [{idx}] Task ID     : {task['id']}",
                    f"      Title       : {task['title']}",
                    f"      Status      : {task.get('status', 'OPEN')}",
                    f"      Assigned To : {user_label} [User ID: {u_id}]",
                    f"      Created At  : {task.get('creation_time', 'N/A')}",
                    f"      Description : {task.get('description', '')}",
                    "",
                ])

        lines.extend([
            separator,
            f"Export Generated At (UTC): {get_current_timestamp()}",
            separator,
        ])

        filename = f"board_{board_id}_export.txt"
        out_file_path = OUT_DIR / filename
        OUT_DIR.mkdir(parents=True, exist_ok=True)

        with open(out_file_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        return json.dumps({"out_file": filename})





