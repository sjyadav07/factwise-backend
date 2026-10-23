import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

# Base directories
BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "db"
OUT_DIR = BASE_DIR / "out"

# Ensure directories exist
DB_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)


# Custom exceptions (inheriting from ValueError for compatibility with standard checks)
class FactwiseException(ValueError):
    """Base exception for FactWise application errors."""
    pass


class ValidationError(FactwiseException):
    """Raised when input validation fails (e.g., length limits, missing fields)."""
    pass


class DuplicateEntityError(FactwiseException):
    """Raised when an entity with a unique constraint already exists."""
    pass


class EntityNotFoundError(FactwiseException):
    """Raised when a requested entity ID does not exist."""
    pass


class InvalidStateError(FactwiseException):
    """Raised when an operation is invalid for current state (e.g., board closed)."""
    pass


def get_current_timestamp() -> str:
    """Return formatted UTC timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def parse_json_request(request_str: str) -> Dict[str, Any]:
    """Parse a JSON string request, raising ValidationError if invalid."""
    if not isinstance(request_str, str) or not request_str.strip():
        raise ValidationError("Request must be a non-empty JSON string.")
    try:
        data = json.loads(request_str)
        if not isinstance(data, dict):
            raise ValidationError("Request JSON must be an object (dictionary).")
        return data
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid JSON format: {exc.msg}") from exc


def get_file_path(entity_name: str) -> Path:
    """Get the JSON file path for a given entity type in the db folder."""
    return DB_DIR / f"{entity_name}.json"


def load_entity_store(entity_name: str) -> Dict[str, Any]:
    """
    Load entity data from JSON file in the db folder.
    Returns an empty dict if the file does not exist or is empty.
    """
    file_path = get_file_path(entity_name)
    if not file_path.exists():
        return {}
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                return {}
            return json.loads(content)
    except Exception as exc:
        raise FactwiseException(f"Failed to read from storage for '{entity_name}': {exc}") from exc


def save_entity_store(entity_name: str, data: Dict[str, Any]) -> None:
    """
    Atomically save entity data to a JSON file in the db folder.
    Writes to a temporary file first, then atomically replaces the destination.
    """
    file_path = get_file_path(entity_name)
    temp_file_path = DB_DIR / f"temp_{entity_name}.json"
    try:
        with open(temp_file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        # Atomic replace
        os.replace(temp_file_path, file_path)
    except Exception as exc:
        if temp_file_path.exists():
            try:
                temp_file_path.unlink()
            except OSError:
                pass
        raise FactwiseException(f"Failed to persist data for '{entity_name}': {exc}") from exc


def generate_next_id(current_store: Dict[str, Any]) -> str:
    """
    Generate next incremental string ID (e.g. '1', '2', '3'...).
    Finds maximum existing integer ID and increments by 1.
    """
    existing_ids = []
    for k in current_store.keys():
        try:
            existing_ids.append(int(k))
        except ValueError:
            pass
    next_num = max(existing_ids, default=0) + 1
    return str(next_num)
