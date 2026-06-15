"""Cosmos Transfer 2.5 augmentation pipeline stub for crane defect data.

The script is intentionally conservative: by default it inventories the current
Replicator-style dataset, creates Cosmos staging directories, and writes an
example Transfer spec. Use --run-cosmos only after the Cosmos environment and
video inputs are ready.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = PROJECT_DIR / "dataset" / "synthetic_v2"
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "dataset" / "augmented"
DEFAULT_COSMOS_REPO = Path("/tmp/cosmos-transfer2.5")
DEFAULT_PROMPT = (
    "Photorealistic close-range drone inspection footage of an industrial crane, "
    "preserving visible crack, corrosion, and paint damage defects."
)


@dataclass(frozen=True)
class ReplicatorSample:
    """One synthetic source frame and its optional YOLO label file."""

    image_path: Path
    label_path: Path | None
    metadata: dict[str, Any]


@dataclass(frozen=True)
class CosmosPreparedInput:
    """Paths created for a Cosmos Transfer inference run."""

    input_video: Path
    prompt_path: Path
    spec_path: Path
    output_dir: Path


def load_replicator_data(input_dir: Path) -> list[ReplicatorSample]:
    """Load synthetic frame paths, labels, and metadata from dataset/synthetic_v2."""
    images_dir = input_dir / "images"
    labels_dir = input_dir / "labels_yolo"
    metadata_path = input_dir / "metadata.json"

    if not images_dir.exists():
        raise FileNotFoundError(f"Missing image directory: {images_dir}")

    dataset_metadata: dict[str, Any] = {}
    if metadata_path.exists():
        dataset_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    samples_by_name = {
        sample.get("image_filename"): sample
        for sample in dataset_metadata.get("samples", [])
        if isinstance(sample, dict)
    }

    samples: list[ReplicatorSample] = []
    for image_path in sorted(images_dir.glob("*.png")):
        label_path = labels_dir / f"{image_path.stem}.txt"
        samples.append(
            ReplicatorSample(
                image_path=image_path,
                label_path=label_path if label_path.exists() else None,
                metadata=samples_by_name.get(image_path.name, {}),
            )
        )

    if not samples:
        raise ValueError(f"No PNG images found in {images_dir}")

    return samples


def prepare_cosmos_inputs(
    samples: list[ReplicatorSample],
    output_dir: Path,
    prompt: str,
    fps: int,
) -> CosmosPreparedInput:
    """Create Cosmos-format staging files.

    Placeholder behavior:
    - Writes a prompt file.
    - Writes a Transfer JSON spec.
    - Records the expected MP4 path.

    Production behavior should pack `samples` into `input_video` with ffmpeg or
    OpenCV before running Cosmos Transfer.
    """
    cosmos_input_dir = output_dir / "cosmos_inputs"
    cosmos_output_dir = output_dir / "cosmos_outputs"
    cosmos_input_dir.mkdir(parents=True, exist_ok=True)
    cosmos_output_dir.mkdir(parents=True, exist_ok=True)

    input_video = cosmos_input_dir / "crane_synthetic_rgb.mp4"
    prompt_path = cosmos_input_dir / "crane_prompt.txt"
    spec_path = cosmos_input_dir / "crane_transfer_spec.json"
    manifest_path = cosmos_input_dir / "source_manifest.json"

    prompt_path.write_text(prompt + "\n", encoding="utf-8")
    manifest = {
        "source_frame_count": len(samples),
        "fps": fps,
        "expected_input_video": str(input_video),
        "samples": [
            {
                "image_path": str(sample.image_path),
                "label_path": str(sample.label_path) if sample.label_path else None,
                "metadata": sample.metadata,
            }
            for sample in samples
        ],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    spec = {
        "name": "pegasus_crane_defect_transfer",
        "prompt_path": str(prompt_path),
        "video_path": str(input_video),
        "guidance": 3,
        "vis": {
            "control_weight": 0.5,
        },
    }
    spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")

    return CosmosPreparedInput(
        input_video=input_video,
        prompt_path=prompt_path,
        spec_path=spec_path,
        output_dir=cosmos_output_dir,
    )


def build_ffmpeg_command(
    samples: list[ReplicatorSample], prepared: CosmosPreparedInput, fps: int
) -> list[str]:
    """Return the ffmpeg command expected to pack sequential PNG frames into MP4."""
    first_image = samples[0].image_path
    frame_pattern = first_image.parent / "frame_%06d.png"
    return [
        "ffmpeg",
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(frame_pattern),
        "-pix_fmt",
        "yuv420p",
        str(prepared.input_video),
    ]


def call_cosmos_transfer(
    cosmos_repo: Path,
    prepared: CosmosPreparedInput,
    *,
    run: bool,
    nproc_per_node: int,
) -> list[str]:
    """Build or run the Cosmos Transfer inference command."""
    inference_script = cosmos_repo / "examples" / "inference.py"
    if nproc_per_node > 1:
        command = [
            "torchrun",
            "--nproc_per_node",
            str(nproc_per_node),
            "--master_port",
            "12341",
            str(inference_script),
            "-i",
            str(prepared.spec_path),
            "-o",
            str(prepared.output_dir),
        ]
    else:
        command = [
            "python",
            str(inference_script),
            "-i",
            str(prepared.spec_path),
            "-o",
            str(prepared.output_dir),
        ]

    if run:
        if not inference_script.exists():
            raise FileNotFoundError(f"Missing Cosmos inference script: {inference_script}")
        if not prepared.input_video.exists():
            raise FileNotFoundError(
                f"Missing Cosmos input video: {prepared.input_video}. "
                "Create it from the synthetic PNG frames before running inference."
            )
        subprocess.run(command, cwd=cosmos_repo, check=True)

    return command


def save_augmented_results(output_dir: Path, prepared: CosmosPreparedInput) -> Path:
    """Write a placeholder manifest for downstream dataset integration."""
    output_dir.mkdir(parents=True, exist_ok=True)
    result_manifest = output_dir / "cosmos_augmentation_manifest.json"
    payload = {
        "status": "prepared",
        "cosmos_outputs": str(prepared.output_dir),
        "next_steps": [
            "Pack dataset/synthetic_v2/images/*.png into the expected MP4 input.",
            "Run Cosmos Transfer inference.",
            "Extract generated frames and copy original YOLO labels for training.",
        ],
    }
    result_manifest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return result_manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--cosmos-repo", type=Path, default=DEFAULT_COSMOS_REPO)
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--nproc-per-node", type=int, default=1)
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Prepare manifests/specs and print commands without running Cosmos.",
    )
    parser.add_argument(
        "--run-cosmos",
        action="store_true",
        help="Run Cosmos Transfer inference after inputs and environment are ready.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.prepare_only and args.run_cosmos:
        raise ValueError("--prepare-only and --run-cosmos are mutually exclusive")

    samples = load_replicator_data(args.input_dir)
    prepared = prepare_cosmos_inputs(samples, args.output_dir, args.prompt, args.fps)
    ffmpeg_command = build_ffmpeg_command(samples, prepared, args.fps)
    cosmos_command = call_cosmos_transfer(
        args.cosmos_repo,
        prepared,
        run=args.run_cosmos,
        nproc_per_node=args.nproc_per_node,
    )
    result_manifest = save_augmented_results(args.output_dir, prepared)

    summary = {
        "samples": len(samples),
        "prepared": asdict(prepared),
        "result_manifest": result_manifest,
        "ffmpeg_command": ffmpeg_command,
        "cosmos_command": cosmos_command,
    }
    print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
