import os
from pathlib import Path
import storage

def test_storage():
    print("Testing parse_json_request...")
    # Valid JSON
    parsed = storage.parse_json_request('{"name": "test", "num": 123}')
    assert parsed == {"name": "test", "num": 123}

    # Invalid JSON string
    try:
        storage.parse_json_request("invalid json")
        assert False, "Should have raised ValidationError"
    except storage.ValidationError:
        pass

    # Empty string
    try:
        storage.parse_json_request("")
        assert False, "Should have raised ValidationError"
    except storage.ValidationError:
        pass

    print("Testing generate_next_id...")
    assert storage.generate_next_id({}) == "1"
    assert storage.generate_next_id({"1": {}, "2": {}}) == "3"

    print("Testing save and load entity store (atomic persistence)...")
    test_entity = "test_persistence"
    test_data = {"1": {"name": "Alice"}, "2": {"name": "Bob"}}
    storage.save_entity_store(test_entity, test_data)

    loaded_data = storage.load_entity_store(test_entity)
    assert loaded_data == test_data, f"Expected {test_data}, got {loaded_data}"

    # Verify physical file existence in db folder
    file_path = storage.get_file_path(test_entity)
    assert file_path.exists(), f"File {file_path} should exist"

    # Cleanup test file
    if file_path.exists():
        file_path.unlink()

    print("All storage tests passed successfully!")

if __name__ == "__main__":
    test_storage()
