import subprocess
import cv2
import numpy as np
import logging
import traceback
import time

logger = logging.getLogger(__name__)
from subprocess import CREATE_NO_WINDOW
import subprocess
import time
import random


class AdbProcess:
    def __init__(self, adb_path="adb/adb.exe", screen_width=720, screen_height=1280):
        self.adb_path = adb_path
        self._test_adb_connection()
        self.screen_width = screen_width
        self.screen_height = screen_height

    def _test_adb_connection(self):
        """Test if ADB is accessible and working"""
        try:
            result = subprocess.run(
                [self.adb_path, "version"],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
            )
            if result.returncode == 0:
                logger.info(f"ADB initialized successfully: {result.stdout.strip()}")
            else:
                logger.error(f"ADB version check failed: {result.stderr}")
        except FileNotFoundError:
            logger.error(f"ADB executable not found at: {self.adb_path}")
            raise FileNotFoundError(f"ADB executable not found at: {self.adb_path}")
        except subprocess.TimeoutExpired:
            logger.error("ADB version check timed out")
            raise TimeoutError("ADB version check timed out")
        except Exception as e:
            logger.error(f"Failed to test ADB connection: {e}")
            raise

    def check_notification(self, device_id: str, is_global: bool) -> bool:
        """Check if a specific package has active notifications on the device"""
        try:
            result = subprocess.run(
                [self.adb_path, "-s", device_id, "shell", "dumpsys", "notification"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW,
            )

            if result.returncode != 0:
                logger.error(f"Failed to get notifications: {result.stderr}")
                return False
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"
            for line in result.stdout.splitlines():
                if "NotificationRecord" in line and f"pkg={package}" in line:
                    return True
            return False
        except Exception as e:
            logger.error(
                f"Error checking notifications for com.rok.gp.vn on {device_id}: {e}"
            )
            return False

    def close_app(self, device_id, is_global):
        """Close an app on the device"""
        try:
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"
            command = [
                self.adb_path,
                "-s",
                device_id,
                "shell",
                "am",
                "force-stop",
                package,
            ]
            subprocess.run(command, capture_output=True, creationflags=CREATE_NO_WINDOW)
        except Exception as e:
            self.log_message(f"Error closing app: {e}", "ERROR")

    def start_app(self, device_id, is_global):
        """Start the RoK app gracefully without monkey"""
        try:
            # Select correct package name
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"

            # Try to resolve launcher activity dynamically
            resolve_cmd = [
                self.adb_path,
                "-s",
                device_id,
                "shell",
                "cmd",
                "package",
                "resolve-activity",
                "--brief",
                package,
            ]
            result = subprocess.run(
                resolve_cmd,
                capture_output=True,
                text=True,
                creationflags=CREATE_NO_WINDOW,
            )
            activity = (
                result.stdout.strip().splitlines()[-1] if result.returncode == 0 else ""
            )

            # Fallback if not resolved
            if not activity or "/" not in activity:
                activity = f"{package}/.MainActivity"

            # Launch app directly
            launch_cmd = [
                self.adb_path,
                "-s",
                device_id,
                "shell",
                "am",
                "start",
                "-n",
                activity,
            ]
            subprocess.run(
                launch_cmd, capture_output=True, creationflags=CREATE_NO_WINDOW
            )

            # Randomized post-launch wait (avoid fixed 30s)
            time.sleep(random.uniform(15, 25))

            # Optionally detect home or specific UI state here
            # If not available, tap center with jitter
            x = 360 + random.randint(-15, 15)
            y = 640 + random.randint(-15, 15)
            self.tap(device_id, x, y)

            # Random small wait after tap
            time.sleep(random.uniform(15, 25))

        except Exception as e:
            self.log_message(f"Error starting app: {e}", "ERROR")

    def tap(self, device_id, x, y):
        """Tap on device screen with slight random jitter"""
        try:
            command = [
                self.adb_path,
                "-s",
                device_id,
                "shell",
                "input",
                "tap",
                str(x),
                str(y),
            ]
            subprocess.run(command, capture_output=True, creationflags=CREATE_NO_WINDOW)
            time.sleep(random.uniform(0.8, 1.3))  # small random delay
        except Exception as e:
            print(f"[WARN] Tap failed on {device_id}: {e}")

    def get_connected_devices(self, limit=None, offset=0):
        """Get list of connected devices with pagination support"""
        try:
            logger.debug("Getting connected devices...")
            result = subprocess.run(
                [self.adb_path, "devices"],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=CREATE_NO_WINDOW,
            )

            if result.returncode != 0:
                error_msg = f"Failed to get devices list: {result.stderr}"
                logger.error(error_msg)
                return []

            lines = result.stdout.strip().splitlines()[1:]  # Skip header line
            devices = []

            for line in lines:
                if "device" in line and not line.strip().startswith("*"):
                    device_id = line.split()[0]
                    devices.append(device_id)
                    logger.debug(f"Found device: {device_id}")

            # Thêm delay nhỏ để tránh check quá nhanh
            time.sleep(random.uniform(0.2, 0.5))

            # Pagination
            if limit is not None:
                devices = devices[offset : offset + limit]

            logger.info(f"Found {len(devices)} connected device(s)")
            return devices

        except subprocess.TimeoutExpired:
            error_msg = "Device list command timed out"
            logger.error(error_msg)
            return []
        except Exception as e:
            error_msg = f"Unexpected error getting devices: {e}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            return []

    def capture(self, device_id):
        """Capture screenshot from device and return as OpenCV image"""
        try:
            command = [self.adb_path, "-s", device_id, "exec-out", "screencap", "-p"]
            result = subprocess.run(
                command, capture_output=True, creationflags=CREATE_NO_WINDOW
            )

            if result.returncode != 0 or not result.stdout:
                return None

            return cv2.imdecode(
                np.frombuffer(result.stdout, np.uint8), cv2.IMREAD_COLOR
            )
        except:
            return None

    def restart_adb_server(self):
        """Restart ADB server to resolve connection issues"""
        try:
            logger.info("Restarting ADB server...")

            # Kill ADB server
            subprocess.run(
                [self.adb_path, "kill-server"],
                capture_output=True,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
            )

            # Start ADB server
            subprocess.run(
                [self.adb_path, "start-server"],
                capture_output=True,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
            )

            logger.info("ADB server restarted successfully")
            return True

        except Exception as e:
            error_msg = f"Failed to restart ADB server: {e}"
            logger.error(error_msg)
            return False

    def disconnect_all_devices(self):
        """Disconnect all connected devices"""
        try:
            logger.info("Disconnecting all devices...")
            subprocess.run(
                [self.adb_path, "disconnect"],
                capture_output=True,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
            )
            logger.info("All devices disconnected")
        except Exception as e:
            error_msg = f"Failed to disconnect devices: {e}"
            logger.error(error_msg)
