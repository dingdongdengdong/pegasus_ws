# Pegasus AI — Crane Inspection Drone
## Sim-to-Real Defect Detection Pipeline

> **Maintainer Guide** — for developers setting up or continuing this project

---

## 1. Quick Start

### Prerequisites
```bash
# System
Ubuntu 22.04, NVIDIA GPU (tested on RTX 4060 Ti 16GB)
Docker, NVIDIA Container Toolkit

# Python
python3.10+, pip

# ROS2 Humble
sudo apt install ros-humble-ros-base python3-colcon-common-extensions
```

### Clone & Install
```bash
git clone <repo-url> /workspaces/pegasus_ws
cd /workspaces/pegasus_ws

# Python deps
pip install -e ".[dev]"
# Or: pip install numpy opencv-python ultralytics onnx onnxruntime pyyaml pytest fastapi uvicorn

# ROS2 workspace
cd ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

### Run All Tests
```bash
cd /workspaces/pegasus_ws
source /opt/ros/humble/setup.bash

# All unit tests (72+ total)
python3 -m pytest scripts/train_yolo_test.py tests/api/ tests/safety/ scripts/isaac_sim_replicator_advanced_test.py -v

# ROS2 tests (source workspace first)
cd ros2_ws && source install/setup.bash && cd .. && python3 -m pytest tests/milestone3/test_ros2_integration.py -v

# Contract tests
python3 -m pytest tests/contracts/ -v

# YOLO training tests
python3 -m pytest tests/yolo/ -v
```

---

## 2. Project Structure

```
pegasus_ws/
├── scripts/                    # Python scripts
│   ├── train_yolo.py           # YOLO training with argparse
│   ├── api_server.py           # FastAPI inference server
│   ├── deploy_api.sh           # uvicorn launcher
│   ├── isaac_sim_pegasus_test.py       # Isaac Sim ROS2 bridge test
│   ├── spawn_pegasus_drone.py          # Spawn Iris drone with camera
│   ├── isaac_sim_replicator_advanced.py        # Synthetic data generator
│   ├── safety_boundaries.py             # Safety filter/audit classes
│   └── cosmos_augment_pipeline.py       # Cosmos Transfer augmentation stub
│
├── ros2_ws/
│   ├── src/
│   │   ├── pegasus_msgs/       # Custom ROS2 messages
│   │   │   └── msg/            # DefectDetection, DefectArray, etc.
│   │   ├── pegasus_ai/         # AI inference node
│   │   │   ├── inference_node.py       # TensorRT/ONNX/mock YOLO inference
│   │   │   ├── mock_camera_node.py      # Test camera publisher
│   │   │   ├── test_publisher.py        # Integration test
│   │   │   └── isaac_sim_listener.py    # Isaac Sim camera listener
│   │   └── pegasus_bringup/    # Launch files
│   └── build/ install/ log/    # Colcon artifacts (gitignored)
│
├── tests/
│   ├── contracts/              # Immutable contract tests (51 tests)
│   ├── api/                    # FastAPI tests (5 tests)
│   ├── milestone3/             # ROS2 integration tests (6 tests)
│   ├── yolo/                   # YOLO training tests (3 tests)
│   └── safety/                 # Safety boundary tests (11 tests)
│
├── dataset/
│   ├── synthetic_v2/           # Generated synthetic data (100 images)
│   │   ├── images/             # PNG images (640x640)
│   │   ├── labels_yolo/        # YOLO .txt labels
│   │   ├── masks/              # (placeholder for seg masks)
│   │   └── metadata.json       # Per-image randomization params
│   ├── synthetic/              # (legacy — use synthetic_v2)
│   ├── real/                   # Real-world images (add your own)
│   └── mixed_train/            # Hybrid training set
│
├── runs/
│   └── yolo_baseline/          # Trained model
│       └── weights/
│           ├── best.pt         # PyTorch weights (mAP50: 0.977)
│           ├── best.onnx       # ONNX export
│           └── last.pt         # Last epoch weights
│
├── docs/
│   ├── SAFETY_PROCEDURES.md
│   ├── AI_SAFETY_BOUNDARIES.md
│   ├── OPERATIONS_CHECKLIST.md
│   ├── TDD_MILESTONE_AI_ISAAC_SIM.md
│   ├── SIM2REAL_PIPELINE_DEEP.md
│   └── COSMOS_SETUP.md
│
├── reference/
│   ├── VERIFICATION_RESULTS.md
│   ├── FINAL_SUMMARY.md
│   ├── ISAAC_SIM_PEGASUS_VNC_SETUP_updated.md
│   └── screenshot_*.png        # Screenshots of running system
│
├── .github/workflows/ci.yml   # CI pipeline
├── docker-compose.yml          # Isaac Sim + ROS2 services
├── .pre-commit-config.yaml     # Ruff, mypy, pre-commit hooks
└── pyproject.toml              # Python package config
```

---

## 3. Test Suite Reference

| Suite | File | Tests | What it verifies |
|-------|------|-------|------------------|
| M0 Contracts | `tests/contracts/` | 8+1 skip | ROS2 workspace, CI, docker, pre-commit, dataset |
| M1 Contracts | `tests/contracts/` | 6 | Synthetic dataset: dirs, count, YOLO format, metadata |
| M1 Replicator | `scripts/..._test.py` | 31 | Randomization, bbox, labels, metadata, images |
| M2 YOLO | `scripts/train_yolo_test.py` | 11 | CLI args, data.yaml validation, error handling |
| M2 API | `tests/api/` | 5 | /predict, /batch-predict, /health, error cases |
| M3 ROS2 | `tests/milestone3/` | 6 | Node imports, preprocessor, postprocessor, msgs |
| M7 Safety | `tests/safety/` | 11 | Confidence, area, temporal, audit, fallback |
| Training | `tests/yolo/` | 3 | best.pt, best.onnx, results.csv, mAP>0 |
| **Total** | | **72+** | |

### Running specific suites
```bash
# Quick smoke test
python3 -m pytest tests/contracts/ -v -k "EnvironmentContracts"

# Full validation
python3 -m pytest tests/contracts/ tests/api/ tests/safety/ tests/yolo/ -v

# ROS2-dependent (needs sourced workspace)
source /opt/ros/humble/setup.bash && cd ros2_ws && source install/setup.bash
python3 -m pytest ../tests/milestone3/test_ros2_integration.py -v
```

---

## 4. Training Pipeline

```bash
# Generate more synthetic data
python3 scripts/isaac_sim_replicator_advanced.py --num-images 10000

# Train baseline
python3 scripts/train_yolo.py --data dataset/synthetic_v2/data.yaml --epochs 100

# Export to ONNX
python3 -c "
from ultralytics import YOLO
model = YOLO('runs/detect/train/weights/best.pt')
model.export(format='onnx', imgsz=640)
"

# Deploy API server
bash scripts/deploy_api.sh

# Test API
curl -X POST -F "file=@test.jpg" http://localhost:8000/predict
```

### Current Model Performance
- **Model:** YOLOv8n (nano)
- **Data:** 100 synthetic images (crack, corrosion, paint_damage)
- **Training:** 50 epochs on RTX 4060 Ti (~6 min)
- **mAP50:** 0.977
- **mAP50-95:** 0.666
- **VRAM used:** 2.5 GB / 16 GB

---

## 5. Isaac Sim Setup

### Launch with Pegasus Simulator
```bash
export DISPLAY=:1
export OMNI_KIT_ALLOW_ROOT=1
export ROS_DISTRO=humble
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export LD_LIBRARY_PATH=/workspace/isaacsim/exts/isaacsim.ros2.bridge/humble/lib
export ROS_DOMAIN_ID=42

/workspace/isaacsim/isaac-sim.sh --allow-root \
  --ext-path /workspace/pegasus/PegasusSimulator/extensions/pegasus.simulator \
  --enable pegasus.simulator
```

### Spawn Drone
After Isaac Sim is running, open Window > Script Editor and paste the contents of `scripts/spawn_pegasus_drone.py`. Or use `--exec`:

```bash
/workspace/isaacsim/isaac-sim.sh --allow-root \
  --ext-path /workspace/pegasus/PegasusSimulator/extensions/pegasus.simulator \
  --enable pegasus.simulator \
  --/isaac/startup/ros_bridge_extension=isaacsim.ros2.bridge \
  --exec /workspaces/pegasus_ws/scripts/spawn_pegasus_drone.py
```

**Viewport:** Select `quadrotor` in the Stage panel and press `F` to frame it.

### Foxglove Visualization
Connect Foxglove Studio to `ws://localhost:8765` to view camera feeds and topics.

### ROS2 Topics (from Pegasus drone)
| Topic | Type | Description |
|-------|------|-------------|
| `/pegasus/inspection_camera/color/image_raw` | `sensor_msgs/Image` | RGB camera feed |
| `/pegasus/inspection_camera/depth` | `sensor_msgs/Image` | Depth map |
| `/pegasus/inspection_camera/color/camera_info` | `sensor_msgs/CameraInfo` | Camera intrinsics |
| `/pegasus/state/pose` | `geometry_msgs/PoseStamped` | Drone position |
| `/pegasus/state/twist` | `geometry_msgs/TwistStamped` | Drone velocity |
| `/pegasus/sensors/imu` | `sensor_msgs/Imu` | IMU data |
| `/pegasus/ai/defect_json` | `std_msgs/String` | AI inference results |
| `/pegasus/ai/defect_array` | `pegasus_msgs/DefectArray` | Structured detections |
| `/pegasus/ai/node_health` | `pegasus_msgs/NodeHealth` | Inference node health |

---

## 6. Cosmos Transfer 2.5 Setup

See `docs/COSMOS_SETUP.md` for full instructions.

```bash
# Clone
git clone https://github.com/nvidia-cosmos/cosmos-transfer2.5 /tmp/cosmos-transfer2.5

# Install
cd /tmp/cosmos-transfer2.5
pip install -r requirements.txt

# Download model
huggingface-cli download nvidia/Cosmos-Transfer2.5

# Run augmentation pipeline
python3 /workspaces/pegasus_ws/scripts/cosmos_augment_pipeline.py \
  --input-dir /workspaces/pegasus_ws/dataset/synthetic_v2 \
  --output-dir /workspaces/pegasus_ws/dataset/augmented \
  --cosmos-repo /tmp/cosmos-transfer2.5 \
  --run-cosmos
```

---

## 7. Model Deployment

### TensorRT (for Jetson)
```bash
# On target device with TensorRT installed
trtexec --onnx=best.onnx --saveEngine=best_fp16.trt --fp16
trtexec --onnx=best.onnx --saveEngine=best_int8.trt --int8
```

### ROS2 Inference Node
```bash
source /opt/ros/humble/setup.bash
cd ros2_ws && source install/setup.bash

# Launch with Isaac Sim camera
ros2 run pegasus_ai inference_node --ros-args -p model_type:=mock

# Monitor camera feed
ros2 run pegasus_ai isaac_sim_listener

# Full bringup
ros2 launch pegasus_bringup pegasus_ai_bringup.launch.py
```

---

## 8. Known Issues & Workarounds

| Issue | Workaround |
|-------|-----------|
| `cv_bridge` numpy 1.x/2.x incompatibility | Use `model_type: "mock"` in inference.yaml to bypass |
| Codex bubblewrap sandbox in containers | Use `--sandbox danger-full-access` flag |
| Isaac Sim `--exec` scripts can't call `SimulationApp()` | Write scripts as async coroutines with `asyncio.ensure_future()` |
| `PegasusInterface().world` is None in GUI mode | Call `initialize_world()` then `world.initialize_simulation_context_async()` first |
| ROS2 launch test needs executables | Build workspace: `colcon build && source install/setup.bash` |

---

## 9. Three-Tier Coding Delegate

When working on this codebase, delegate tasks to the right agent:

| Tier | Agent | Use for |
|------|-------|---------|
| **1. Easy** | **DeepSeek v4 Pro** (Hermes itself) | Simple edits, config, README, quick fixes, test runs |
| **2. Complex** | **Claude Code** (`claude -p`) | Debugging, code review, NVIDIA Isaac Sim API work |
| **3. Big builds** | **Codex CLI** (`codex exec`) | Multi-file features, training pipelines, new modules |

Always verify after delegation: run tests, check `git diff`, commit per feature.

---

## 10. NVIDIA Resources

| Resource | Link |
|----------|------|
| Isaac Sim SDK examples | `/workspace/isaacsim/standalone_examples/api/isaacsim.ros2.bridge/` |
| Isaac Sim ROS2 bridge tests | `/workspace/isaacsim/exts/isaacsim.ros2.bridge/isaacsim/ros2/bridge/tests/` |
| Isaac Sim Docs | https://docs.isaacsim.omniverse.nvidia.com/ |
| Cosmos Transfer 2.5 | https://github.com/nvidia-cosmos/cosmos-transfer2.5 |
| Cosmos Cookbook | https://nvidia-cosmos.github.io/cosmos-cookbook/ |
| Isaac Lab | https://isaac-sim.github.io/IsaacLab/ |
| Pegasus Simulator | https://pegasussimulator.github.io/PegasusSimulator/ |
