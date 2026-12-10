import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "user_data/strategies/candidates/candidate_registry.json"
STRATEGY_DIR = ROOT / "user_data/strategies/candidates"


def test_candidate_registry_is_valid_json():
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert isinstance(data.get("candidates"), list)


def test_priorities_are_contiguous():
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    priorities = [item["priority"] for item in data["candidates"]]
    assert priorities == list(range(1, len(priorities) + 1))


def test_every_registered_strategy_file_exists():
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for item in data["candidates"]:
        assert (STRATEGY_DIR / f'{item["strategy"]}.py').is_file()


def test_any_published_tuned_stoploss_is_within_m4_bounds():
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for item in data["candidates"]:
        if "tuned_stoploss" in item:
            stoploss = float(item["tuned_stoploss"])
            assert -0.08 <= stoploss <= -0.02
    if data.get("m4_status") == "complete":
        assert all("tuned_stoploss" in item for item in data["candidates"])
