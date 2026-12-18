import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "script.py"
SPEC = importlib.util.spec_from_file_location("rebootapp_script_under_test", SCRIPT_PATH)
rebootapp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rebootapp)


def write_config(tmp_path, data):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("00:00", (0, 0, "00:00")),
        ("3:30", (3, 30, "03:30")),
        (" 23:59 ", (23, 59, "23:59")),
    ],
)
def test_parse_target_time_accepts_valid_values(value, expected):
    assert rebootapp.parse_target_time(value) == expected


@pytest.mark.parametrize("value", ["24:00", "12:60", "12", "abc", "-1:00", "12:5:0"])
def test_parse_target_time_rejects_invalid_values(value):
    with pytest.raises(rebootapp.ConfigError):
        rebootapp.parse_target_time(value)


def test_load_config_normalizes_values(tmp_path):
    path = write_config(
        tmp_path,
        {
            "target_time": "7:05",
            "process_name": "assistant",
            "file_to_run": "assistant.exe",
            "app_args": "--silent",
            "timeout": "15",
            "start_if_not_running": "да",
            "window_position": "PRIMARY",
            "log_level": "debug",
        },
    )

    cfg = rebootapp.load_config(path)

    assert cfg["target_time"] == "07:05"
    assert cfg["_hour"] == 7
    assert cfg["_minute"] == 5
    assert cfg["process_name"] == "assistant.exe"
    assert cfg["app_args"] == ["--silent"]
    assert cfg["timeout"] == 15
    assert cfg["start_if_not_running"] is True
    assert cfg["window_position"] == "primary"
    assert cfg["log_level"] == "DEBUG"


def test_load_config_uses_defaults_for_missing_keys(tmp_path):
    path = write_config(tmp_path, {"target_time": "01:00"})
    cfg = rebootapp.load_config(path)
    assert cfg["timeout"] == rebootapp.DEFAULTS["timeout"]
    assert cfg["kill_timeout"] == rebootapp.DEFAULTS["kill_timeout"]
    assert cfg["launch_retries"] == rebootapp.DEFAULTS["launch_retries"]


def test_load_config_rejects_missing_or_invalid_json(tmp_path):
    with pytest.raises(rebootapp.ConfigError, match="не найден"):
        rebootapp.load_config(tmp_path / "missing.json")

    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(rebootapp.ConfigError, match="Некорректный JSON"):
        rebootapp.load_config(path)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"timeout": 3601}, "timeout"),
        ({"kill_timeout": 0}, "kill_timeout"),
        ({"start_if_not_running": "maybe"}, "start_if_not_running"),
        ({"log_level": "TRACE"}, "log_level"),
        ({"window_position": "second"}, "window_position"),
        ({"process_name": "C:/Windows/notepad.exe"}, "process_name"),
    ],
)
def test_load_config_rejects_invalid_values(tmp_path, data, message):
    path = write_config(tmp_path, data)
    with pytest.raises(rebootapp.ConfigError, match=message):
        rebootapp.load_config(path)


def test_next_occurrence_returns_today_or_tomorrow():
    now = dt.datetime(2026, 1, 1, 10, 0, 0)

    assert rebootapp.next_occurrence(11, 30, now) == dt.datetime(2026, 1, 1, 11, 30)
    assert rebootapp.next_occurrence(9, 0, now) == dt.datetime(2026, 1, 2, 9, 0)
    assert rebootapp.next_occurrence(10, 0, now) == dt.datetime(2026, 1, 2, 10, 0)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "0 мин"),
        (90, "1 мин"),
        (3600, "1 ч"),
        (90000, "1 дн. 1 ч"),
        (90061, "1 дн. 1 ч 1 мин"),
        (-10, "0 мин"),
    ],
)
def test_human_delta(seconds, expected):
    assert rebootapp.human_delta(seconds) == expected


def test_format_datetime():
    assert rebootapp.format_datetime(None) == "-"
    assert rebootapp.format_datetime("2026-12-18T10:28:00") == "18.12.2026 10:28:00"
    assert rebootapp.format_datetime("not-a-date") == "not-a-date"
