#!/usr/bin/env python3
"""
YOLOv8 training script for crane defect detection.

Trains a YOLOv8 model to detect:
  - 0: crack
  - 1: corrosion
  - 2: paint_damage

Usage:
    python scripts/train_yolo.py --data data.yaml --epochs 100 --imgsz 640 --batch 16
"""

import argparse
import logging
import sys
from pathlib import Path

import yaml
from ultralytics import YOLO

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse and return command-line arguments."""
    parser = argparse.ArgumentParser(
        description="YOLOv8 training for crane defect detection",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--data",
        required=True,
        help="Path to data.yaml describing dataset (classes: crack, corrosion, paint_damage)",
    )
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs")
    parser.add_argument("--imgsz", type=int, default=640, help="Input image size")
    parser.add_argument("--batch", type=int, default=16, help="Batch size per GPU")
    parser.add_argument(
        "--model", default="yolov8m.pt", help="YOLO model variant or pretrained weights path"
    )
    parser.add_argument(
        "--device", default=None, help="Device(s) to use (e.g. '0', 'cpu', '0,1')"
    )
    parser.add_argument(
        "--project", default=None, help="Project name for YOLO runs directory"
    )
    parser.add_argument(
        "--name", default=None, help="Experiment name (subdirectory under project)"
    )
    parser.add_argument(
        "--exist-ok", action="store_true", help="Overwrite existing experiment directory"
    )
    parser.add_argument(
        "--val-images",
        type=str,
        nargs="*",
        default=None,
        help="Paths to sample validation images for post-training predictions",
    )
    return parser.parse_args(argv)


def validate_data_yaml(data_path: str) -> dict:
    """Load and validate the data.yaml file."""
    path = Path(data_path)
    if not path.exists():
        raise FileNotFoundError(f"data.yaml not found at: {path.resolve()}")
    with open(path, "r") as f:
        cfg = yaml.safe_load(f)
    required_keys = ["train", "val", "nc", "names"]
    missing = [k for k in required_keys if k not in cfg]
    if missing:
        raise ValueError(f"data.yaml missing required keys: {missing}")
    if cfg["nc"] != 3:
        log.warning(
            "Expected 3 classes (crack, corrosion, paint_damage) but data.yaml declares nc=%s",
            cfg["nc"],
        )
    expected_names = ["crack", "corrosion", "paint_damage"]
    if cfg.get("names") != expected_names:
        log.warning(
            "Expected names %s but data.yaml has %s. Continuing anyway.",
            expected_names,
            cfg.get("names"),
        )
    return cfg


def run_predictions(
    model: YOLO, val_images: list[str], project_dir: str, experiment_name: str
) -> None:
    """Run predictions on sample validation images and save results."""
    if not val_images:
        log.info("No validation images specified, skipping sample predictions.")
        return

    results_dir = Path(project_dir) / experiment_name / "sample_predictions"
    results_dir.mkdir(parents=True, exist_ok=True)

    valid_paths = []
    for img_path in val_images:
        p = Path(img_path)
        if p.exists():
            valid_paths.append(str(p.resolve()))
        else:
            log.warning("Validation image not found, skipping: %s", img_path)

    if not valid_paths:
        log.warning("No valid validation images found, skipping sample predictions.")
        return

    log.info("Running predictions on %d validation images...", len(valid_paths))
    results = model(valid_paths)

    for i, (img_path, result) in enumerate(zip(valid_paths, results)):
        stem = Path(img_path).stem
        if result.boxes is not None:
            boxes = result.boxes.xyxy.cpu().numpy()
            confs = result.boxes.conf.cpu().numpy()
            cls_ids = result.boxes.cls.cpu().numpy().astype(int)
            names = [model.names[c] for c in cls_ids]

            # Save results as a text file
            txt_path = results_dir / f"{stem}_pred.txt"
            with open(txt_path, "w") as f:
                for box, conf, cls_name in zip(boxes, confs, names):
                    f.write(
                        f"{cls_name} {conf:.4f} "
                        f"{box[0]:.1f} {box[1]:.1f} {box[2]:.1f} {box[3]:.1f}\n"
                    )
            log.info("  Saved predictions: %s (%d detections)", txt_path.name, len(boxes))

        # Save annotated image
        result.save(filename=str(results_dir / f"{stem}_annotated.jpg"))
        log.info("  Saved annotated image: %s_annotated.jpg", stem)

    log.info("Sample predictions saved to: %s", results_dir)


def main() -> None:
    """Main training routine."""
    args = parse_args()

    # Validate data config early
    log.info("Validating data configuration from: %s", args.data)
    validate_data_yaml(args.data)

    # Initialize model
    log.info("Loading model: %s", args.model)
    model = YOLO(args.model)

    # Build kwargs for model.train()
    train_kwargs = {
        "data": args.data,
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
    }
    if args.device is not None:
        train_kwargs["device"] = args.device
    if args.project is not None:
        train_kwargs["project"] = args.project
    if args.name is not None:
        train_kwargs["name"] = args.name
    if args.exist_ok:
        train_kwargs["exist_ok"] = True

    # Train
    log.info(
        "Starting training (epochs=%d, imgsz=%d, batch=%d)...",
        args.epochs,
        args.imgsz,
        args.batch,
    )
    try:
        results = model.train(**train_kwargs)
    except Exception as exc:
        log.error("Training failed: %s", exc)
        sys.exit(1)

    # Determine save directory
    project_root = args.project or "runs"
    exp_name = args.name or "train"
    save_dir = Path(project_root) / "detect" / exp_name

    log.info("Training complete. Results saved to: %s", save_dir.resolve())

    # Export to ONNX
    log.info("Exporting model to ONNX...")
    try:
        export_path = model.export(format="onnx", imgsz=args.imgsz)
        log.info("ONNX export successful: %s", export_path)
    except Exception as exc:
        log.warning("ONNX export failed: %s", exc)

    # Sample predictions
    if args.val_images:
        run_predictions(model, args.val_images, project_root, exp_name)

    log.info("All done.")


if __name__ == "__main__":
    main()
