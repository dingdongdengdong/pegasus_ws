"""
Diagnostic listener for Isaac Sim Pegasus camera and AI defect JSON topics.
"""

import time

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import String


class IsaacSimListener(Node):
    """Log camera and inference output messages from the Isaac Sim integration."""

    def __init__(self):
        super().__init__("isaac_sim_listener")

        self.camera_topic = "/pegasus/inspection_camera/color/image_raw"
        self.defect_json_topic = "/pegasus/ai/defect_json"
        self.frame_count = 0
        self.last_fps_time = time.monotonic()

        sensor_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.create_subscription(Image, self.camera_topic, self._on_image, sensor_qos)
        self.create_subscription(String, self.defect_json_topic, self._on_defect_json, 10)

        self.get_logger().info(f"Subscribed to camera: {self.camera_topic}")
        self.get_logger().info(f"Subscribed to defect JSON: {self.defect_json_topic}")

    def _on_image(self, msg: Image):
        self.frame_count += 1
        self.get_logger().info(
            "Received camera frame "
            f"{msg.width}x{msg.height} encoding={msg.encoding} frame_id={msg.header.frame_id}"
        )

        now = time.monotonic()
        elapsed = now - self.last_fps_time
        if elapsed >= 1.0:
            fps = self.frame_count / elapsed
            self.get_logger().info(f"Camera FPS: {fps:.2f}")
            self.frame_count = 0
            self.last_fps_time = now

    def _on_defect_json(self, msg: String):
        self.get_logger().info(f"Received defect JSON message ({len(msg.data)} bytes)")


def main(args=None):
    rclpy.init(args=args)
    node = IsaacSimListener()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
