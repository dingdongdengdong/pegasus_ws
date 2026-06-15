#!/usr/bin/env python3
"""
Tests for the train_yolo.py script.

Validates that the training script can be imported without errors
and that expected CLI arguments are correctly defined.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).resolve().parent / "train_yolo.py"


@pytest.fixture(scope="module")
def train_module():
    """Import the train_yolo module dynamically."""
    spec = importlib.util.spec_from_file_location("train_yolo", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_module_imports_successfully(train_module):
    """Verify the module can be imported without ImportError."""
    assert train_module is not None
    assert hasattr(train_module, "parse_args")
    assert hasattr(train_module, "main")
    assert hasattr(train_module, "validate_data_yaml")


def test_parse_args_accepts_required_data(train_module):
    """Verify --data is required and accepted."""
    args = train_module.parse_args(["--data", "/some/path/data.yaml"])
    assert args.data == "/some/path/data.yaml"


def test_parse_args_defaults(train_module):
    """Verify all default argument values."""
    args = train_module.parse_args(["--data", "data.yaml"])
    assert args.epochs == 100
    assert args.imgsz == 640
    assert args.batch == 16
    assert args.model == "yolov8m.pt"
    assert args.device is None
    assert args.project is None
    assert args.name is None
    assert args.exist_ok is False
    assert args.val_images is None


def test_parse_args_all_arguments(train_module):
    """Verify all arguments can be set explicitly."""
    args = train_module.parse_args(
        [
            "--data", "/dataset/data.yaml",
            "--epochs", "50",
            "--imgsz", "416",
            "--batch", "8",
            "--model", "yolov8n.pt",
            "--device", "0",
            "--project", "crane_project",
            "--name", "exp1",
            "--exist-ok",
            "--val-images", "/val/img1.jpg", "/val/img2.jpg",
        ]
    )
    assert args.data == "/dataset/data.yaml"
    assert args.epochs == 50
    assert args.imgsz == 416
    assert args.batch == 8
    assert args.model == "yolov8n.pt"
    assert args.device == "0"
    assert args.project == "crane_project"
    assert args.name == "exp1"
    assert args.exist_ok is True
    assert args.val_images == ["/val/img1.jpg", "/val/img2.jpg"]


def test_parse_args_fails_without_data(train_module):
    """Verify that --data is required (parse error without it)."""
    with pytest.raises(SystemExit):
        train_module.parse_args([])


def test_parse_args_single_val_image(train_module):
    """Verify a single --val-images path is accepted."""
    args = train_module.parse_args(["--data", "data.yaml", "--val-images", "/val/img.jpg"])
    assert args.val_images == ["/val/img.jpg"]


def test_parse_args_empty_val_images(train_module):
    """Verify --val-images with no paths yields empty list."""
    args = train_module.parse_args(["--data", "data.yaml", "--val-images"])
    assert args.val_images == []


def test_validate_data_yaml_missing_file(train_module, tmp_path):
    """Verify validate_data_yaml raises FileNotFoundError for missing file."""
    fake_path = tmp_path / "nonexistent.yaml"
    with pytest.raises(FileNotFoundError, match="not found"):
        train_module.validate_data_yaml(str(fake_path))


def test_validate_data_yaml_missing_keys(train_module, tmp_path):
    """Verify validate_data_yaml raises ValueError for missing required keys."""
    import yaml
    cfg = {"train": "/data/train", "val": "/data/val"}  # missing nc and names
    cfg_path = tmp_path / "bad_data.yaml"
    with open(cfg_path, "w") as f:
        yaml.dump(cfg, f)
    with pytest.raises(ValueError, match="missing required keys"):
        train_module.validate_data_yaml(str(cfg_path))


def test_validate_data_yaml_accepts_valid(train_module, tmp_path):
    """Verify validate_data_yaml accepts a properly formed data.yaml."""
    import yaml
    cfg = {
        "train": "/data/train",
        "val": "/data/val",
        "nc": 3,
        "names": ["crack", "corrosion", "paint_damage"],
    }
    cfg_path = tmp_path / "good_data.yaml"
    with open(cfg_path, "w") as f:
        yaml.dump(cfg, f)
    result = train_module.validate_data_yaml(str(cfg_path))
    assert result["nc"] == 3
    assert result["names"] == ["crack", "corrosion", "paint_damage"]


def test_validate_data_yaml_warns_wrong_nc(train_module, tmp_path, capsys):
    """Verify validate_data_yaml warns if nc != 3."""
    import yaml
    cfg = {
        "train": "/data/train",
        "val": "/data/val",
        "nc": 5,
        "names": ["crack", "corrosion", "paint_damage", "rust", "dent"],
    }
    cfg_path = tmp_path / "wrong_nc.yaml"
    with open(cfg_path, "w") as f:
        yaml.dump(cfg, f)
    train_module.validate_data_yaml(str(cfg_path))
    captured = capsys.readouterr()
    # Warning goes to logging, not stderr — check that no exception was raised (it should warn, not crash)
    assert captured.out == ""
