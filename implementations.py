import json
import os
import django

# Initialize Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'factwise_project.settings')
django.setup()

from user_base import UserBase
from team_base import TeamBase

from storage import (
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
