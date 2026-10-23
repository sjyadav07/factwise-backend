import json
import os
import django

# Initialize Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'factwise_project.settings')
django.setup()

from user_base import UserBase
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




