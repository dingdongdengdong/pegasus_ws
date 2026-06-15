# Isaac Sim + Pegasus Simulator VNC Setup

## Launch Isaac Sim with Pegasus Simulator Extension

To launch the real GUI via VNC (port 5900):

```bash
export DISPLAY=:1
export OMNI_KIT_ALLOW_ROOT=1
export ROS_DISTRO=humble
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export LD_LIBRARY_PATH=/workspace/isaacsim/exts/isaacsim.ros2.bridge/humble/lib

/workspace/isaacsim/isaac-sim.sh --allow-root \
  --ext-path /workspace/pegasus/PegasusSimulator/extensions/pegasus.simulator \
  --enable pegasus.simulator
```

## Key Details

- **DISPLAY=:1** — X11 display for VNC (port 5900)
- **OMNI_KIT_ALLOW_ROOT=1** — required when running as root in container
- **ROS_DISTRO=humble** / **RMW_IMPLEMENTATION=rmw_fastrtps_cpp** — enables internal ROS2 bridge
- **LD_LIBRARY_PATH** — points to Isaac Sim's built-in ROS2 Humble libraries
- **--ext-path** — points to the Pegasus Simulator extension directory
- **--enable pegasus.simulator** — enables the Pegasus extension

## Do NOT use

- `--no-window` — suppresses the GUI
- `--list-exts` — just lists extensions and exits
- `--headless` — no GUI

## Verification

1. Connect VNC client to `localhost:5900`
2. Isaac Sim GUI should appear with Pegasus Simulator panel
3. Check Extensions menu → `pegasus.simulator` should be active

## Pegasus Simulator Capabilities (Installed)

Location: `/workspace/pegasus/PegasusSimulator/extensions/pegasus.simulator/`

| Feature | Details |
|---------|---------|
| **Vehicles** | Iris quadrotor, Flying Cube |
| **Backends** | PX4 MAVLink, ArduPilot, ROS2 |
| **Worlds** | Empty, Lisbon, Lisbon_Parque_Nacoes |
| **Graphical Sensors** | MonocularCamera, Lidar |
| **Physical Sensors** | IMU, Barometer, GPS, Magnetometer |
| **ROS2 Camera Topics** | `{namespace}/{camera_name}/color/image_raw`, `/depth`, `/color/camera_info` |

### ROS2 Backend Config

The ROS2 backend automatically publishes:
- `/drone{id}/state/pose` — PoseStamped (ENU)
- `/drone{id}/state/twist` — TwistStamped (body frame)
- `/drone{id}/state/accel` — AccelStamped
- `/drone{id}/sensors/imu` — IMU data
- `/drone{id}/sensors/gps` — NavSatFix
- `/drone{id}/sensors/mag` — MagneticField
- `/drone{id}/{camera}/color/image_raw` — RGB images (via Replicator SDGPipeline)
- `/drone{id}/{camera}/depth` — Depth images
- `/drone{id}/{camera}/color/camera_info` — CameraInfo

## NVIDIA's Official ROS2 Bridge (Standalone)

For the standalone ROS2 bridge test (without Pegasus), the official example at:
`/workspace/isaacsim/standalone_examples/api/isaacsim.ros2.bridge/camera_periodic.py`

Uses `isaacsim.ros2.bridge.ROS2CameraHelper` OmniGraph nodes.

## Running Custom Python Scripts

From the running GUI, use Window > Script Editor. Or:

```bash
export DISPLAY=:1
export OMNI_KIT_ALLOW_ROOT=1
export ROS_DISTRO=humble
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export LD_LIBRARY_PATH=/workspace/isaacsim/exts/isaacsim.ros2.bridge/humble/lib

/workspace/isaacsim/isaac-sim.sh --allow-root \
  --ext-path /workspace/pegasus/PegasusSimulator/extensions/pegasus.simulator \
  --enable pegasus.simulator \
  -p /workspaces/pegasus_ws/scripts/isaac_sim_pegasus_test.py
```
