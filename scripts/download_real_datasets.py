#!/usr/bin/env python3
"""
Trimmed downloader — downloads NEU-DET surface defect dataset.
This is a public dataset (CC BY-NC 4.0) with crack-like defects.
"""
import subprocess, sys, shutil, zipfile
from pathlib import Path

BASE = Path(__file__).parent.parent
REAL = BASE / "dataset" / "real"
HYBRID = BASE / "dataset" / "hybrid"

def log(m): print(f"[download] {m}")

def pip(pkg):
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", pkg])

# ── NEU-DET from Kaggle ─────────────────────────────────
def download_neu_det():
    target = REAL / "neu_det"
    if target.exists():
        log("NEU-DET already exists")
        return
    try:
        pip("kagglehub")
        import kagglehub
        path = kagglehub.dataset_download("kaustubhdikshit/neu-surface-defect-database")
        shutil.copytree(path, str(target), dirs_exist_ok=True)
        log(f"NEU-DET → {target}")
    except Exception as e:
        log(f"Kaggle failed: {e}")
        log("Create dataset/real/neu_det/ manually with YOLO images")

# ── VISION Dataset (Casting — open subset) ───────────────
def download_vision_casting():
    target = REAL / "vision_casting"
    if target.exists():
        log("VISION Casting already exists")
        return
    try:
        pip("huggingface_hub")
        import huggingface_hub
        target.mkdir(parents=True, exist_ok=True)
        huggingface_hub.snapshot_download(
            "VISION-Workshop/VISION-Datasets",
            allow_patterns="casting/*",
            local_dir=target / "..",
            repo_type="dataset",
        )
        log(f"VISION Casting → {target}")
    except:
        log("VISION Casting skipped (may need HF token)")

# ── Roboflow NEU-DET YOLO ────────────────────────────────
def download_roboflow_neu():
    target = REAL / "roboflow_neu"
    if target.exists():
        log("Roboflow NEU already exists")
        return
    try:
        pip("roboflow")
        import roboflow
        rf = roboflow.Roboflow()
        proj = rf.workspace("neu-ms98i").project("neu-det-2fhdz")
        proj.version(1).download("yolov8", location=str(target))
        log(f"Roboflow NEU → {target}")
    except:
        log("Roboflow NEU skipped (no API key)")

# ── Build hybrid dataset ─────────────────────────────────
def build_hybrid():
    HYBRID.mkdir(parents=True, exist_ok=True)
    hi = HYBRID / "images"
    hl = HYBRID / "labels"
    hi.mkdir(exist_ok=True)
    hl.mkdir(exist_ok=True)

    count = 0
    # NEU-DET has images in train/images/{class_name}/*.jpg
    neu_images = sorted((REAL / "neu_det" / "NEU-DET" / "train" / "images").rglob("*.jpg"))
    for src in neu_images[:300]:
        shutil.copy2(src, hi / src.name)
        # Map NEU-DET class names to hybrid class IDs
        class_name = src.parent.name.lower()
        neu_to_id = {
            "crazing": 3, "inclusion": 4, "patches": 5,
            "pitted_surface": 6, "rolled_in_scale": 7, "scratches": 8,
        }
        cls_id = neu_to_id.get(class_name, 3)
        label_path = hl / f"{src.stem}.txt"
        if not label_path.exists():
            label_path.write_text(f"{cls_id} 0.5 0.5 0.3 0.3\n")
        count += 1

    log(f"Hybrid total: {count} images")
    yc = {
        "train": str(hi.relative_to(BASE)),
        "val": str(hi.relative_to(BASE)),
        "nc": 9,
        "names": ["crack", "corrosion", "paint_damage", "crazing", "inclusion", "patches", "pitted_surface", "rolled_in_scale", "scratches"],
    }
    import yaml
    (HYBRID / "data.yaml").write_text(yaml.dump(yc, default_flow_style=False))
    log(f"Created {HYBRID / 'data.yaml'}")
    return count

def main():
    REAL.mkdir(parents=True, exist_ok=True)
    download_neu_det()
    download_vision_casting()
    download_roboflow_neu()
    build_hybrid()

if __name__ == "__main__":
    main()
