"""
Tests for generate_synthetic_replicator.py
Validates syntax, expected classes/functions, and standalone data generation.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure the scripts directory is on the path
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

# Import the module to test
import generate_synthetic_replicator as gen


class TestSyntheticReplicatorImports(unittest.TestCase):
    """Verify the module can be imported and has expected attributes."""

    def test_module_importable(self):
        """Module should import without errors."""
        self.assertTrue(hasattr(gen, "main"))
        self.assertTrue(hasattr(gen, "generate_dataset"))

    def test_constants_exist(self):
        """Expected constants should exist."""
        self.assertEqual(gen.NUM_IMAGES, 5000)
        self.assertIsInstance(gen.CLASS_NAMES, list)
        self.assertEqual(len(gen.CLASS_NAMES), 3)
        self.assertIn("crack", gen.CLASS_NAMES)
        self.assertIn("corrosion", gen.CLASS_NAMES)
        self.assertIn("paint_damage", gen.CLASS_NAMES)

    def test_class_id_map(self):
        """CLASS_ID_MAP should map class names to 0-based IDs."""
        self.assertEqual(gen.CLASS_ID_MAP, {"crack": 0, "corrosion": 1, "paint_damage": 2})

    def test_camera_positions(self):
        """CAMERA_POSITIONS should be a list of 3-tuples."""
        self.assertIsInstance(gen.CAMERA_POSITIONS, list)
        self.assertTrue(len(gen.CAMERA_POSITIONS) >= 4)
        for pos in gen.CAMERA_POSITIONS:
            self.assertEqual(len(pos), 3)
            self.assertTrue(all(isinstance(v, (int, float)) for v in pos))

    def test_lighting_ranges(self):
        """LIGHTING_RANGES should have expected keys."""
        for key in ["intensity", "temperature", "direction_x", "direction_y", "direction_z"]:
            self.assertIn(key, gen.LIGHTING_RANGES)
            self.assertEqual(len(gen.LIGHTING_RANGES[key]), 2)


class TestSyntheticReplicatorFunctions(unittest.TestCase):
    """Test the domain randomization and data generation functions."""

    def test_random_lighting_params(self):
        """random_lighting_params should return valid lighting dict."""
        params = gen.random_lighting_params()
        for key in ["intensity", "temperature", "direction_x", "direction_y", "direction_z"]:
            self.assertIn(key, params)
            self.assertIsInstance(params[key], float)

    def test_random_camera_position(self):
        """random_camera_position should return a 3-tuple of floats."""
        pos = gen.random_camera_position()
        self.assertEqual(len(pos), 3)
        for v in pos:
            self.assertIsInstance(v, float)

    def test_random_defect_params(self):
        """random_defect_params should return expected keys."""
        params = gen.random_defect_params()
        expected_keys = [
            "num_cracks", "crack_width", "crack_length", "crack_curvature",
            "num_corrosion_spots", "corrosion_radius", "corrosion_density",
            "paint_damage_areas", "paint_damage_size",
            "material_roughness", "material_metallic",
        ]
        for key in expected_keys:
            self.assertIn(key, params)

    def test_generate_synthetic_bbox_crack(self):
        """generate_synthetic_bbox should produce crack boxes."""
        params = gen.random_defect_params()
        boxes = gen.generate_synthetic_bbox("crack", params)
        self.assertIsInstance(boxes, list)
        if boxes:
            for box in boxes:
                self.assertEqual(box["class_id"], 0)
                self.assertGreaterEqual(box["x_center"], 0.0)
                self.assertLessEqual(box["x_center"], 1.0)
                self.assertGreaterEqual(box["y_center"], 0.0)
                self.assertLessEqual(box["y_center"], 1.0)

    def test_generate_synthetic_bbox_corrosion(self):
        """generate_synthetic_bbox should produce corrosion boxes."""
        params = gen.random_defect_params()
        boxes = gen.generate_synthetic_bbox("corrosion", params)
        self.assertIsInstance(boxes, list)
        if boxes:
            for box in boxes:
                self.assertEqual(box["class_id"], 1)

    def test_generate_synthetic_bbox_paint_damage(self):
        """generate_synthetic_bbox should produce paint_damage boxes."""
        params = gen.random_defect_params()
        boxes = gen.generate_synthetic_bbox("paint_damage", params)
        self.assertIsInstance(boxes, list)
        if boxes:
            for box in boxes:
                self.assertEqual(box["class_id"], 2)


class TestSyntheticReplicatorDataset(unittest.TestCase):
    """Test the dataset generation pipeline."""

    def setUp(self):
        # Save original paths and restore after test
        self.orig_images_dir = gen.IMAGES_DIR
        self.orig_labels_dir = gen.LABELS_DIR
        self.orig_masks_dir = gen.MASKS_DIR
        self.orig_metadata_path = gen.METADATA_PATH

        # Use temporary directories
        self.temp_dir = tempfile.mkdtemp()
        gen.IMAGES_DIR = Path(self.temp_dir) / "images"
        gen.LABELS_DIR = Path(self.temp_dir) / "labels_yolo"
        gen.MASKS_DIR = Path(self.temp_dir) / "masks"
        gen.METADATA_PATH = Path(self.temp_dir) / "metadata.json"
        # Create directories
        gen.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        gen.LABELS_DIR.mkdir(parents=True, exist_ok=True)
        gen.MASKS_DIR.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        # Restore original paths
        gen.IMAGES_DIR = self.orig_images_dir
        gen.LABELS_DIR = self.orig_labels_dir
        gen.MASKS_DIR = self.orig_masks_dir
        gen.METADATA_PATH = self.orig_metadata_path

        # Cleanup temp directory
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_generate_synthetic_image(self):
        """generate_synthetic_image should create a label file and return metadata."""
        entry = gen.generate_synthetic_image(image_id=1)
        self.assertEqual(entry["image_id"], 1)
        self.assertEqual(entry["image_filename"], "frame_000001.png")
        self.assertEqual(entry["label_filename"], "frame_000001.txt")

        # Check label file was created
        label_path = gen.LABELS_DIR / entry["label_filename"]
        self.assertTrue(label_path.exists())

        # Check label file has valid YOLO format
        with open(label_path) as f:
            lines = f.readlines()
        for line in lines:
            parts = line.strip().split()
            self.assertEqual(len(parts), 5)
            class_id = int(parts[0])
            self.assertIn(class_id, [0, 1, 2])
            x, y, w, h = map(float, parts[1:])
            self.assertGreaterEqual(x, 0.0)
            self.assertLessEqual(x, 1.0)
            self.assertGreaterEqual(y, 0.0)
            self.assertLessEqual(y, 1.0)
            self.assertGreater(w, 0.0)
            self.assertGreater(h, 0.0)

    def test_generate_dataset_small(self):
        """generate_dataset should produce correct output structure with small count."""
        metadata = gen.generate_dataset(num_images=10)

        self.assertEqual(metadata["num_images"], 10)
        self.assertEqual(metadata["dataset"], "crane_inspection_synthetic")
        self.assertEqual(len(metadata["samples"]), 10)
        self.assertEqual(metadata["classes"], ["crack", "corrosion", "paint_damage"])

        # Check metadata JSON exists
        self.assertTrue(gen.METADATA_PATH.exists())
        with open(gen.METADATA_PATH) as f:
            loaded = json.load(f)
        self.assertEqual(loaded["num_images"], 10)

        # Check labels directory has files
        label_files = list(gen.LABELS_DIR.glob("*.txt"))
        self.assertEqual(len(label_files), 10)

        # Check images directory exists (images are placeholders in standalone)
        self.assertTrue(gen.IMAGES_DIR.exists())

        # Verify data samples structure
        for sample in metadata["samples"]:
            self.assertIn("image_id", sample)
            self.assertIn("image_filename", sample)
            self.assertIn("label_filename", sample)
            self.assertIn("camera_position", sample)
            self.assertIn("lighting", sample)
            self.assertIn("defect_params", sample)
            self.assertIn("num_annotations", sample)
            self.assertIn("classes_present", sample)

    def test_yolo_label_format(self):
        """YOLO labels should have correct format: class_id x_center y_center width height."""
        params = gen.random_defect_params()
        boxes = gen.generate_synthetic_bbox("crack", params)

        for box in boxes:
            # YOLO format expects normalized values (0-1)
            self.assertGreaterEqual(box["x_center"], 0.0)
            self.assertLessEqual(box["x_center"], 1.0)
            self.assertGreaterEqual(box["y_center"], 0.0)
            self.assertLessEqual(box["y_center"], 1.0)
            self.assertGreater(box["width"], 0.0)
            self.assertLessEqual(box["width"], 1.0)
            self.assertGreater(box["height"], 0.0)
            self.assertLessEqual(box["height"], 1.0)

    def test_dataset_directory_structure(self):
        """Dataset directory should have images/, labels_yolo/, masks/, metadata.json."""
        gen.generate_dataset(num_images=5)
        self.assertTrue(gen.IMAGES_DIR.exists())
        self.assertTrue(gen.LABELS_DIR.exists())
        self.assertTrue(gen.MASKS_DIR.exists())
        self.assertTrue(gen.METADATA_PATH.exists())


class TestSyntheticReplicatorIsaacSimFunctions(unittest.TestCase):
    """Test Isaac Sim-related function signatures can be imported."""

    def test_build_crane_inspection_scene_exists(self):
        """build_crane_inspection_scene should be a callable function."""
        self.assertTrue(callable(getattr(gen, "build_crane_inspection_scene", None)))

    def test_setup_materials_exists(self):
        """setup_materials should be a callable function."""
        self.assertTrue(callable(getattr(gen, "setup_materials", None)))

    def test_setup_lights_exists(self):
        """setup_lights should be a callable function."""
        self.assertTrue(callable(getattr(gen, "setup_lights", None)))

    def test_setup_camera_exists(self):
        """setup_camera should be a callable function."""
        self.assertTrue(callable(getattr(gen, "setup_camera", None)))

    def test_setup_replicator_writers_exists(self):
        """setup_replicator_writers should be a callable function."""
        self.assertTrue(callable(getattr(gen, "setup_replicator_writers", None)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
