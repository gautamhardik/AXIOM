from backend.dashboard.diff_engine import DiffEngine

def test_epsilon_zero_handling():
    old_data = [{"entity": "A", "val": 0.00001}]
    new_data = [{"entity": "A", "val": 10.0}]
    res = DiffEngine.compare(old_data, new_data, "entity", "val")
    # relative diff should be 1.0 (100%) because old value is below epsilon 0.001
    assert res["changes"][0]["relative_diff"] == 1.0

def test_added_removed_entities():
    old_data = [{"entity": "SP", "val": 100.0}]
    new_data = [{"entity": "RJ", "val": 150.0}]
    res = DiffEngine.compare(old_data, new_data, "entity", "val")
    assert "SP" in res["removed_entities"]
    assert "RJ" in res["added_entities"]
    change_map = {c["entity"]: c["change_type"] for c in res["changes"]}
    assert change_map["SP"] == "REMOVED"
    assert change_map["RJ"] == "ADDED"

