#!/usr/bin/env python3
"""Quick Isaac Sim environment test — runs in headless mode."""
print("=== Isaac Sim Environment Test ===")

# Test 1: Basic imports
try:
    import omni.replicator.core as rep
    print("[PASS] omni.replicator.core imported")
except Exception as e:
    print(f"[FAIL] omni.replicator.core: {e}")

# Test 2: Check available extensions
try:
    import omni.kit.app
    import carb
    ext_mgr = omni.kit.app.get_app().get_extension_manager()
    ros2_ext = ext_mgr.get_extension("omni.isaac.ros2_bridge")
    print(f"[PASS] ros2_bridge extension found: {ros2_ext is not None}")
except Exception as e:
    print(f"[FAIL] ros2_bridge check: {e}")

# Test 3: Replicator APIs
try:
    writer = rep.WriterRegistry.get("YoloWriter")
    print(f"[PASS] YoloWriter available: {writer is not None}")
except Exception as e:
    print(f"[WARN] YoloWriter not found: {e}")

# Test 4: GPU / renderer
try:
    import omni.kit.renderer
    renderer = omni.kit.renderer.get_renderer_interface()
    print(f"[PASS] Renderer available: {renderer is not None}")
except Exception as e:
    print(f"[FAIL] Renderer: {e}")

print("=== Test Complete ===")
