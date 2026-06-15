# Pegasus AI — Crane Inspection Drone

> **Sim-to-Real AI Pipeline for Defect Detection**
> Isaac Sim → ROS2 Humble → Jetson Orin Nano Super

## Overview

This project implements a complete sim-to-real pipeline for autonomous crane inspection using drones:

1. **Isaac Sim + Replicator** → Generate domain-randomized synthetic dataset (cracks, corrosion, paint damage)
2. **YOLOv8/11 Training** → Train on synthetic → hybrid (synthetic + real) data
3. **TensorRT Optimization** → Deploy on Jetson Orin Nano Super (FP16/INT8, ≥30 FPS)
4. **ROS2 Humble Integration** → Camera → AI Inference → Defect JSON → Dashboard
5. **Real Drone Deployment** → PX4/MAVROS + AI-assisted inspection (AI reports only, no motor control)

## Architecture

```
Isaac Sim (Synthetic Data)          Real Drone (Deployment)
├── Crane Environment               ├── Jetson Orin Nano Super
├── Domain Randomization            ├── TensorRT FP16 Engine
├── Replicator Writers (YOLO)       ├── ROS2 Inference Node
└── Dataset: 10k+ images            └── MAVROS + PX4 Offboard

                    ↓ Training (PC/GPU)

              YOLOv8/11 → ONNX → TensorRT
                    ↓ Hybrid Training
              Synthetic (70%) + Real (30%)
                    ↓ Deployment
              ROS2 Node: /camera/image_raw → /ai/defect_json
```

## Quick Start

### Prerequisites
- Ubuntu 22.04 (ROS2 Humble)
- Python 3.10+
- NVIDIA GPU (for training) or Jetson Orin Nano Super (for deployment)
- Isaac Sim 4.x (for synthetic data generation)

### 1. Setup ROS2 Workspace
```bash
cd /workspaces/pegasus_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

### 2. Run Contract Tests (TDD)
```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run foundation tests (Milestone 0)
pytest tests/contracts/ -v -k "milestone0"

# Run all contract tests
pytest tests/contracts/ -v
```

### 3. Generate Synthetic Data (Isaac Sim)
```bash
# In Isaac Sim Script Editor, run:
# scripts/isaac_sim_ros2_bridge_test.py

# Or headless generation:
./isaac-sim-headless.sh -p scripts/generate_synthetic_replicator.py
```

### 4. Train Baseline Model
```bash
python scripts/train_yolo.py --data dataset/synthetic/data.yaml --epochs 100
```

### 5. Deploy to Jetson
```bash
# On Jetson Orin Nano Super
trtexec --onnx=models/hybrid.onnx --saveEngine=models/hybrid_fp16.trt --fp16
ros2 launch pegasus_ai inference.launch.py model_path:=/opt/models/hybrid_fp16.trt
```

### 6. Integration Test
```bash
# Terminal 1: Mock camera (simulates Isaac Sim)
ros2 run pegasus_ai mock_camera_node --ros-args -p test_mode:=synthetic_defects

# Terminal 2: AI inference
ros2 run pegasus_ai inference_node

# Terminal 3: Test publisher (validates pipeline)
ros2 run pegasus_ai test_publisher
```

## Project Structure

```
pegasus_ws/
├── docs/
│   ├── TDD_MILESTONE_AI_ISAAC_SIM.md    # 8-milestone TDD plan
│   ├── NVIDIA_TOOLS_INTEGRATION.md      # Cosmos, Replicator, TAO, Jetson
│   └── SAFETY_INJECTION_ORDER.md        # 7-step safety procedure
├── ros2_ws/
│   └── src/
│       ├── pegasus_msgs/                # Custom ROS2 messages
│       │   └── msg/                     # DefectDetection, DefectArray, etc.
│       ├── pegasus_ai/                  # AI inference node
│       │   ├── pegasus_ai/
│       │   │   ├── inference_node.py    # TensorRT YOLO inference
│       │   │   ├── mock_camera_node.py  # Test camera publisher
│       │   │   └── test_publisher.py    # Integration test
│       │   ├── config/inference.yaml    # Node configuration
│       │   └── launch/inference.launch.py
│       └── pegasus_bringup/             # System launch files
├── scripts/
│   ├── isaac_sim_ros2_bridge_test.py    # Isaac Sim ROS2 bridge
│   └── generate_synthetic_replicator.py # Replicator dataset gen
├── tests/
│   ├── contracts/                       # Immutable contract tests
│   └── milestone1-8/                    # Per-milestone tests
├── dataset/
│   ├── synthetic/                       # Isaac Sim generated
│   ├── real/                            # Collected real images
│   └── mixed_train/                     # Hybrid training set
├── models/
│   ├── best.pt                          # PyTorch weights
│   ├── best.onnx                        # ONNX export
│   └── hybrid_fp16.trt                  # TensorRT engine (Jetson)
├── pyproject.toml
└── README.md
```

## TDD Milestones

| # | Milestone | Focus | Key Contract |
|---|-----------|-------|--------------|
| 0 | Foundation | CI, ROS2 ws, imports | `TestEnvironmentContracts` |
| 1 | Synthetic Data | Replicator, 5k+ images, YOLO labels | `TestMilestone1DataGeneration` |
| 2 | Baseline Training | YOLO on synthetic, mAP@0.5 ≥ 0.70 | `TestMilestone2Training` |
| 3 | ROS2 Integration | Inference node, topics, latency <200ms | `TestMilestone3ROS2Integration` |
| 4 | Domain Hardening | Weather, noise, materials, FID | `TestMilestone4Hardening` |
| 5 | Hybrid Training | 500+ real images, 70/30 split | `TestMilestone5HybridTraining` |
| 6 | Jetson Deploy | TensorRT FP16, ≥30 FPS, thermal | `TestMilestone6JetsonDeploy` |
| 7 | Drone Integration | MAVROS, camera, safety steps | `TestMilestone7DroneIntegration` |
| 8 | Final Demo | Sim autonomous + real flight | `TestMilestone8FinalDemo` |

## Safety

**CRITICAL**: Follow `docs/SAFETY_INJECTION_ORDER.md` exactly:

1. Jetson desk inference (no drone)
2. Drone powered, **PROPELLERS REMOVED**
3. Manual flight + camera recording only
4. Manual flight + AI inference (AI reports only)
5. Position hold + waypoint test (no AI decisions)
6. Waypoint inspection + AI detection (AI may request hover)
7. Dashboard integration + operational handoff

**AI NEVER CONTROLS MOTORS DIRECTLY** — only detects and reports.

## NVIDIA Tools Used

- **Isaac Sim Replicator**: Synthetic data generation with domain randomization
- **Cosmos Transfer** (optional): Synthetic-to-real style transfer
- **TAO Toolkit**: Quantization-aware training for INT8
- **TensorRT**: FP16/INT8 inference on Jetson
- **Isaac ROS** (selective): `isaac_ros_image_proc`, `isaac_ros_tensorrt`

## Jetson Orin Nano Super Optimizations

```bash
# Enable SUPER mode (25W)
sudo nvpmodel -m 0
sudo jetson_clocks

# TensorRT FP16 build
trtexec --onnx=model.onnx --saveEngine=model_fp16.trt \
        --fp16 --workspace=4096 \
        --minShapes=images:1x3x640x640 \
        --optShapes=images:1x3x640x640 \
        --maxShapes=images:4x3x640x640
```

## License

Apache-2.0 — See LICENSE file.

## Contributing

1. Write contract test first (Red)
2. Implement to pass (Green)
3. Refactor with quality (Refactor)
4. All PRs must pass `pytest tests/contracts/ -v`
