"""
Isaac Sim Replicator Synthetic Data Generation Script
Generates crane inspection synthetic data with domain randomization.
Outputs YOLO format labels and metadata.

Usage:
    # Run headless with Isaac Sim
    python scripts/generate_synthetic_replicator.py

    # Or with Isaac Sim Python:
    ${ISAAC_SIM_PYTHON} scripts/generate_synthetic_replicator.py --headless
"""

import argparse
import json
import math
import os
import random
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
DATASET_DIR = PROJECT_DIR / "dataset" / "synthetic"
IMAGES_DIR = DATASET_DIR / "images"
LABELS_DIR = DATASET_DIR / "labels_yolo"
MASKS_DIR = DATASET_DIR / "masks"
METADATA_PATH = DATASET_DIR / "metadata.json"

NUM_IMAGES = 5000  # total images to generate

# YOLO classes
CLASS_NAMES = ["crack", "corrosion", "paint_damage"]
CLASS_ID_MAP = {name: idx for idx, name in enumerate(CLASS_NAMES)}

# Domain randomization ranges
CAMERA_POSITIONS = [
    (8.0, 6.0, 4.0),
    (6.0, 8.0, 3.0),
    (10.0, 4.0, 5.0),
    (5.0, 10.0, 4.5),
    (7.0, 7.0, 6.0),
    (4.0, 5.0, 3.0),
    (12.0, 3.0, 4.0),
    (3.0, 12.0, 3.5),
]

LIGHTING_RANGES = {
    "intensity": (300.0, 1500.0),
    "temperature": (3000.0, 6500.0),
    "direction_x": (-1.0, 1.0),
    "direction_y": (-1.0, 1.0),
    "direction_z": (0.5, 2.0),
}

CAMERA_LOOK_AT = (0.0, 0.0, 1.5)  # center of crane base

# ---------------------------------------------------------------------------
# Domain randomization helpers (works without Isaac Sim)
# ---------------------------------------------------------------------------

def random_lighting_params() -> Dict[str, float]:
    """Generate random lighting parameters."""
    return {
        "intensity": random.uniform(*LIGHTING_RANGES["intensity"]),
        "temperature": random.uniform(*LIGHTING_RANGES["temperature"]),
        "direction_x": random.uniform(*LIGHTING_RANGES["direction_x"]),
        "direction_y": random.uniform(*LIGHTING_RANGES["direction_y"]),
        "direction_z": random.uniform(*LIGHTING_RANGES["direction_z"]),
    }


def random_camera_position() -> Tuple[float, float, float]:
    """Pick a random camera position near one of the base positions."""
    base = random.choice(CAMERA_POSITIONS)
    jitter = (
        random.uniform(-1.5, 1.5),
        random.uniform(-1.5, 1.5),
        random.uniform(-0.5, 0.5),
    )
    return (base[0] + jitter[0], base[1] + jitter[1], base[2] + jitter[2])


def random_defect_params() -> Dict[str, Any]:
    """Generate random defect parameters for the current frame."""
    return {
        "num_cracks": random.randint(1, 5),
        "crack_width": random.uniform(0.002, 0.015),
        "crack_length": random.uniform(0.05, 0.5),
        "crack_curvature": random.uniform(0.0, 0.3),
        "num_corrosion_spots": random.randint(2, 8),
        "corrosion_radius": random.uniform(0.01, 0.08),
        "corrosion_density": random.uniform(0.3, 1.0),
        "paint_damage_areas": random.randint(1, 4),
        "paint_damage_size": random.uniform(0.02, 0.12),
        "material_roughness": random.uniform(0.2, 0.9),
        "material_metallic": random.uniform(0.0, 0.6),
    }


def generate_synthetic_bbox(
    defect_type: str, defect_params: Dict[str, Any], image_size: Tuple[int, int] = (1920, 1080)
) -> List[Dict[str, Any]]:
    """
    Generate synthetic bounding boxes for defects.
    This is a procedural placeholder that places defects on a crane arm.
    In production, these come from the Replicator annotation output.

    Returns a list of dicts with keys: class_id, x_center, y_center, width, height (normalized 0-1).
    """
    w, h = image_size
    boxes = []

    if defect_type == "crack":
        num = defect_params.get("num_cracks", 3)
        for _ in range(num):
            # Place cracks along a horizontal beam region
            cx = random.uniform(0.05, 0.95)
            cy = random.uniform(0.2, 0.8)
            bw = defect_params.get("crack_length", 0.2)
            bh = defect_params.get("crack_width", 0.005) * 10
            boxes.append({
                "class_id": CLASS_ID_MAP["crack"],
                "x_center": cx,
                "y_center": cy,
                "width": bw,
                "height": bh,
            })

    elif defect_type == "corrosion":
        num = defect_params.get("num_corrosion_spots", 5)
        for _ in range(num):
            cx = random.uniform(0.05, 0.95)
            cy = random.uniform(0.15, 0.85)
            r = defect_params.get("corrosion_radius", 0.04)
            boxes.append({
                "class_id": CLASS_ID_MAP["corrosion"],
                "x_center": cx,
                "y_center": cy,
                "width": r * 2,
                "height": r * 2,
            })

    elif defect_type == "paint_damage":
        num = defect_params.get("paint_damage_areas", 2)
        for _ in range(num):
            cx = random.uniform(0.05, 0.95)
            cy = random.uniform(0.15, 0.85)
            s = defect_params.get("paint_damage_size", 0.06)
            boxes.append({
                "class_id": CLASS_ID_MAP["paint_damage"],
                "x_center": cx,
                "y_center": cy,
                "width": s,
                "height": s * random.uniform(0.5, 1.5),
            })

    return boxes


# ---------------------------------------------------------------------------
# Isaac Sim Replicator scene setup
# ---------------------------------------------------------------------------

def build_crane_inspection_scene(stage):
    """Build the crane inspection environment in the USD stage."""
    from pxr import Gf, Sdf, UsdGeom, UsdPhysics, UsdShade

    root_path = "/World/crane"

    # --- Crane base ---
    base_path = f"{root_path}/base"
    base = UsdGeom.Cylinder.Define(stage, base_path)
    base.CreateHeightAttr(0.5)
    base.CreateRadiusAttr(2.0)
    base.AddTranslateOp().Set(Gf.Vec3d(0, 0, 0.25))
    base_vis = UsdGeom.Mesh(base)

    # --- Crane vertical pillar ---
    pillar_path = f"{root_path}/pillar"
    pillar = UsdGeom.Cylinder.Define(stage, pillar_path)
    pillar.CreateHeightAttr(5.0)
    pillar.CreateRadiusAttr(0.3)
    pillar.AddTranslateOp().Set(Gf.Vec3d(0, 0, 2.75))

    # --- Crane horizontal arm ---
    arm_path = f"{root_path}/arm"
    arm = UsdGeom.Cube.Define(stage, arm_path)
    arm.CreateSizeAttr(6.0)
    arm.AddTranslateOp().Set(Gf.Vec3d(3.0, 0, 4.5))
    arm.AddRotateZOp(rotateZ=0)
    # Scale to make rectangular
    arm_xform = UsdGeom.Xformable(arm)
    arm_xform.AddScaleOp().Set(Gf.Vec3d(6.0, 0.3, 0.3))

    # --- Crane hook ---
    hook_path = f"{root_path}/hook"
    hook = UsdGeom.Cylinder.Define(stage, hook_path)
    hook.CreateHeightAttr(0.6)
    hook.CreateRadiusAttr(0.15)
    hook.AddTranslateOp().Set(Gf.Vec3d(6.0, 0, 4.2))
    hook.AddRotateZOp(rotateZ=90)

    # --- Ground plane ---
    ground_path = "/World/ground"
    ground = UsdGeom.Cube.Define(stage, ground_path)
    ground.CreateSizeAttr(40.0)
    ground.AddTranslateOp().Set(Gf.Vec3d(0, 0, -0.5))
    ground_xform = UsdGeom.Xformable(ground)
    ground_xform.AddScaleOp().Set(Gf.Vec3d(40.0, 40.0, 0.1))

    # --- Additional crane beams (cross-supports) ---
    for i, (dx, dy, dz, rx, ry, rz, sx, sy, sz) in enumerate([
        (1.5, 0.0, 1.5, 0, 0, 45, 0.8, 0.1, 0.1),
        (1.5, 0.0, 4.0, 0, 0, -45, 0.8, 0.1, 0.1),
        (-1.5, 0.0, 1.5, 0, 0, -45, 0.8, 0.1, 0.1),
        (-1.5, 0.0, 4.0, 0, 0, 45, 0.8, 0.1, 0.1),
    ]):
        beam_path = f"{root_path}/beam_{i}"
        beam = UsdGeom.Cube.Define(stage, beam_path)
        beam.CreateSizeAttr(1.0)
        beam_xform = UsdGeom.Xformable(beam)
        beam_xform.AddTranslateOp().Set(Gf.Vec3d(dx, dy, dz))
        beam_xform.AddRotateXYZOp().Set(Gf.Vec3d(rx, ry, rz))
        beam_xform.AddScaleOp().Set(Gf.Vec3d(sx, sy, sz))

    # --- Additional vertical beams on the arm ---
    for i, (dx, dz) in enumerate([(2.0, 4.0), (4.0, 4.0), (5.0, 4.0)]):
        cable_path = f"{root_path}/cable_{i}"
        cable = UsdGeom.Cylinder.Define(stage, cable_path)
        cable.CreateHeightAttr(0.5)
        cable.CreateRadiusAttr(0.03)
        cable.AddTranslateOp().Set(Gf.Vec3d(dx, 0, dz))

    return {
        "base": base_path,
        "pillar": pillar_path,
        "arm": arm_path,
        "hook": hook_path,
        "ground": ground_path,
    }


def setup_materials(stage, scene_prims):
    """Apply materials to crane components with domain randomization ready parameters."""
    from pxr import Gf, UsdShade

    # Steel material for crane
    steel_mat_path = "/World/materials/steel"
    steel_mat = UsdShade.Material.Define(stage, steel_mat_path)
    steel_shader = UsdShade.Shader.Define(stage, f"{steel_mat_path}/principled")
    steel_shader.CreateIdAttr("UsdPreviewSurface")
    steel_shader.CreateInput("diffuseColor", "color3f").Set(Gf.Vec3f(0.3, 0.3, 0.35))
    steel_shader.CreateInput("roughness", "float").Set(0.4)
    steel_shader.CreateInput("metallic", "float").Set(0.8)
    steel_mat.CreateSurfaceOutput().ConnectToSource(steel_shader, "surface")

    # Bind steel to crane parts
    for key in ["base", "pillar", "arm", "hook"]:
        prim = stage.GetPrimAtPath(scene_prims[key])
        if prim:
            UsdShade.MaterialBindingAPI(prim).Bind(steel_mat)

    # Ground material
    ground_mat_path = "/World/materials/ground"
    ground_mat = UsdShade.Material.Define(stage, ground_mat_path)
    ground_shader = UsdShade.Shader.Define(stage, f"{ground_mat_path}/principled")
    ground_shader.CreateIdAttr("UsdPreviewSurface")
    ground_shader.CreateInput("diffuseColor", "color3f").Set(Gf.Vec3f(0.18, 0.18, 0.2))
    ground_shader.CreateInput("roughness", "float").Set(0.9)
    ground_mat.CreateSurfaceOutput().ConnectToSource(ground_shader, "surface")

    ground_prim = stage.GetPrimAtPath(scene_prims["ground"])
    if ground_prim:
        UsdShade.MaterialBindingAPI(ground_prim).Bind(ground_mat)

    return {"steel": steel_mat_path, "ground": ground_mat_path}


def setup_lights(stage, lighting_params: Optional[Dict[str, float]] = None):
    """Add lights to the scene with optional domain randomization."""
    from pxr import Gf, UsdLux

    if lighting_params is None:
        lighting_params = random_lighting_params()

    # Dome light for ambient
    dome_path = "/World/lights/dome"
    dome = UsdLux.DistantLight.Define(stage, dome_path)
    dome.CreateIntensityAttr(lighting_params["intensity"])
    dome.CreateColorTemperatureAttr(lighting_params["temperature"])

    # Directional light
    dir_path = "/World/lights/directional"
    dir_light = UsdLux.DistantLight.Define(stage, dir_path)
    dir_light.CreateIntensityAttr(lighting_params["intensity"] * 0.6)
    dir_light.CreateColorTemperatureAttr(lighting_params["temperature"])
    dir_light.AddRotateXYZOp().Set(Gf.Vec3d(
        lighting_params["direction_x"] * 45,
        lighting_params["direction_y"] * 45,
        0,
    ))

    # Fill light from opposite side (cooler)
    fill_path = "/World/lights/fill"
    fill_light = UsdLux.DistantLight.Define(stage, fill_path)
    fill_light.CreateIntensityAttr(lighting_params["intensity"] * 0.3)
    fill_light.CreateColorTemperatureAttr(lighting_params["temperature"] + 1000)
    fill_light.AddRotateXYZOp().Set(Gf.Vec3d(
        -lighting_params["direction_x"] * 30,
        -lighting_params["direction_y"] * 30,
        0,
    ))

    return dome_path, dir_path, fill_path


def setup_camera(stage, position: Optional[Tuple[float, float, float]] = None):
    """Add a camera to the stage."""
    from pxr import Gf, UsdGeom

    if position is None:
        position = random_camera_position()

    cam_path = "/World/camera/replicator_cam"
    cam = UsdGeom.Camera.Define(stage, cam_path)
    cam.AddTranslateOp().Set(Gf.Vec3d(*position))
    cam.AddRotateXYZOp()

    # Point camera at the crane
    look_at = Gf.Vec3d(*CAMERA_LOOK_AT)
    eye = Gf.Vec3d(*position)
    fwd = (look_at - eye).GetNormalized()
    # Simple look-at rotation
    rot_y = math.degrees(math.atan2(fwd[0], fwd[2]))
    rot_x = math.degrees(math.atan2(-fwd[1], math.sqrt(fwd[0]**2 + fwd[2]**2)))
    cam.GetRotateXYZOp().Set(Gf.Vec3d(rot_x, rot_y, 0))

    # Camera parameters
    cam.CreateFocalLengthAttr(35.0)
    cam.CreateHorizontalApertureAttr(36.0)
    cam.CreateVerticalApertureAttr(24.0)
    cam.CreateFocusDistanceAttr(10.0)

    return cam_path


# ---------------------------------------------------------------------------
# Replicator writer setup
# ---------------------------------------------------------------------------

def setup_replicator_writers(
    output_dir: str = str(DATASET_DIR),
    num_frames: int = NUM_IMAGES,
):
    """
    Configure Omniverse Replicator writers for YOLO and image output.
    Falls back to synthetic data generation if Isaac Sim is not available.
    """
    try:
        import omni.replicator.core as rep

        # Create YOLO writer
        yolo_writer = rep.WriterRegistry.get("YoloWriter")
        yolo_writer.initialize(
            output_dir=output_dir,
            semantic_types=["class"],
            image_output_format="png",
            yolo_output_format="txt",
        )

        # Create basic image writer
        basic_writer = rep.WriterRegistry.get("BasicWriter")
        basic_writer.initialize(
            output_dir=output_dir,
            rgb=True,
            bounding_box_2d_tight=True,
            semantic_segmentation=True,
            instance_segmentation=True,
        )

        return yolo_writer, basic_writer

    except (ImportError, RuntimeError) as e:
        print(f"[WARN] Could not load Replicator writers ({e}).")
        print("[INFO] Will generate synthetic data programmatically.")
        return None, None


# ---------------------------------------------------------------------------
# Synthetic data generation (standalone, no Isaac Sim required)
# ---------------------------------------------------------------------------

def generate_synthetic_image(
    image_id: int,
    defect_params: Optional[Dict[str, Any]] = None,
    lighting_params: Optional[Dict[str, float]] = None,
    camera_pos: Optional[Tuple[float, float, float]] = None,
) -> Dict[str, Any]:
    """
    Generate a synthetic data sample with metadata.

    In production, this function would render the scene using Isaac Sim.
    For standalone testing, it generates metadata and placeholder annotations.
    """
    if defect_params is None:
        defect_params = random_defect_params()
    if lighting_params is None:
        lighting_params = random_lighting_params()
    if camera_pos is None:
        camera_pos = random_camera_position()

    # Generate synthetic bounding boxes for each defect type
    all_boxes = []
    for defect_type in CLASS_NAMES:
        boxes = generate_synthetic_bbox(defect_type, defect_params)
        all_boxes.extend(boxes)

    # Write YOLO label file
    image_filename = f"frame_{image_id:06d}.png"
    label_filename = f"frame_{image_id:06d}.txt"
    label_path = LABELS_DIR / label_filename

    with open(label_path, "w") as f:
        for box in all_boxes:
            f.write(
                f"{box['class_id']} {box['x_center']:.6f} {box['y_center']:.6f} "
                f"{box['width']:.6f} {box['height']:.6f}\n"
            )

    # Create metadata entry
    metadata_entry = {
        "image_id": image_id,
        "image_filename": image_filename,
        "label_filename": label_filename,
        "camera_position": list(camera_pos),
        "lighting": lighting_params,
        "defect_params": {
            k: v for k, v in defect_params.items()
            if isinstance(v, (int, float))
        },
        "num_annotations": len(all_boxes),
        "classes_present": list(set(b["class_id"] for b in all_boxes)),
    }

    return metadata_entry


def generate_dataset(num_images: int = NUM_IMAGES):
    """
    Main function to generate the full synthetic dataset with metadata.
    """
    os.makedirs(IMAGES_DIR, exist_ok=True)
    os.makedirs(LABELS_DIR, exist_ok=True)
    os.makedirs(MASKS_DIR, exist_ok=True)

    metadata = {
        "dataset": "crane_inspection_synthetic",
        "num_images": num_images,
        "classes": CLASS_NAMES,
        "class_id_map": CLASS_ID_MAP,
        "image_size": [1920, 1080],
        "generation_params": {
            "camera_positions": CAMERA_POSITIONS,
            "lighting_ranges": LIGHTING_RANGES,
            "camera_look_at": list(CAMERA_LOOK_AT),
        },
        "samples": [],
    }

    print(f"Generating {num_images} synthetic samples...")

    for img_id in range(1, num_images + 1):
        defect_params = random_defect_params()
        lighting_params = random_lighting_params()
        camera_pos = random_camera_position()

        entry = generate_synthetic_image(
            image_id=img_id,
            defect_params=defect_params,
            lighting_params=lighting_params,
            camera_pos=camera_pos,
        )
        metadata["samples"].append(entry)

        if img_id % 500 == 0:
            print(f"  Generated {img_id}/{num_images} samples...")

    # Write metadata
    with open(METADATA_PATH, "w") as f:
        json.dump(metadata, f, indent=2)

    # Compute stats
    total_annotations = sum(s["num_annotations"] for s in metadata["samples"])
    print(f"\nDone! Generated {num_images} samples.")
    print(f"Total annotations: {total_annotations}")
    print(f"Average annotations per image: {total_annotations / num_images:.1f}")
    print(f"Labels: {LABELS_DIR}")
    print(f"Metadata: {METADATA_PATH}")

    return metadata


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Generate crane inspection synthetic data with Isaac Sim Replicator"
    )
    parser.add_argument(
        "--num-images", type=int, default=NUM_IMAGES,
        help=f"Number of images to generate (default: {NUM_IMAGES})"
    )
    parser.add_argument(
        "--headless", action="store_true",
        help="Run Isaac Sim in headless mode"
    )
    parser.add_argument(
        "--output-dir", type=str, default=str(DATASET_DIR),
        help="Output directory for dataset"
    )
    parser.add_argument(
        "--standalone", action="store_true", default=True,
        help="Generate data without Isaac Sim (standalone mode)"
    )
    args = parser.parse_args()

    if not args.standalone:
        # Isaac Sim Replicator mode
        try:
            import omni.replicator.core as rep
            import omni.usd

            # Setup stage
            stage = omni.usd.get_context().get_stage()
            scene_prims = build_crane_inspection_scene(stage)
            setup_materials(stage, scene_prims)

            # Setup writers
            writers = setup_replicator_writers(args.output_dir, args.num_images)

            if writers and writers[0]:
                yolo_writer, basic_writer = writers

                with rep.trigger.on_frame(num_frames=args.num_images):
                    # Randomize each frame
                    lighting_params = random_lighting_params()
                    setup_lights(stage, lighting_params)

                    cam_pos = random_camera_position()
                    setup_camera(stage, cam_pos)

                    # Trigger rendering and annotations
                    rep.randomizer.randomize()
                    yolo_writer.attach([rep.orchestrator.get_prims()])
                    basic_writer.attach([rep.orchestrator.get_prims()])

                rep.orchestrator.run()
                print(f"[DONE] Generated {args.num_images} images with Isaac Sim Replicator")

        except ImportError as e:
            print(f"[ERROR] Isaac Sim not available: {e}")
            print("[INFO] Falling back to standalone mode.")
            generate_dataset(args.num_images)
    else:
        # Standalone mode (no Isaac Sim required)
        generate_dataset(args.num_images)


if __name__ == "__main__":
    main()
