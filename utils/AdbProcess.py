import logging
import traceback
import time
import random
import uiautomator2 as u2
import adbutils

logger = logging.getLogger(__name__)


class AdbProcess:
    def __init__(self, adb_path="adb/adb.exe", screen_width=720, screen_height=1280):
        self.adb_path = adb_path
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.devices = {}  # Cache device connections

    def _get_device(self, device_id: str):
        """Get or create a u2 device connection"""
        if device_id not in self.devices:
            try:
                self.devices[device_id] = u2.connect(device_id)
                logger.info(f"Connected to device {device_id}")
            except Exception as e:
                logger.error(f"Failed to connect to device {device_id}: {e}")
                raise
        return self.devices[device_id]

    def check_notification(self, device_id: str, is_global: bool) -> bool:
        """Check if a specific package has active notifications on the device"""
        try:
            d = self._get_device(device_id)
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"

            # Open notification panel
            d.open_notification()
            time.sleep(1)

            # Check if notification exists for the package
            has_notification = d(packageName=package).exists

            # Close notification panel
            d.press("back")

            return has_notification
        except Exception as e:
            logger.error(f"Error checking notifications for {device_id}: {e}")
            return False

    def close_app(self, device_id: str, is_global: bool):
        """Close an app on the device"""
        try:
            d = self._get_device(device_id)
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"
            d.app_stop(package)
            logger.info(f"Closed app {package} on {device_id}")
        except Exception as e:
            logger.error(f"Error closing app: {e}")

    def connect_device(self, device_id: str):
        """Connect to a device using uiautomator2"""
        try:
            d = self._get_device(device_id)
            logger.info(f"Device {device_id} connected successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to device {device_id}: {e}")
            return False
    def start_app(self, device_id: str, is_global: bool):
        """Start the RoK app gracefully"""
        try:
            d = self._get_device(device_id)
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"

            # Start the app
            d.app_start(package)

            # Randomized post-launch wait
            time.sleep(random.uniform(25, 35))

            # Tap center with jitter
            x = 360 + random.randint(-15, 15)
            y = 640 + random.randint(-15, 15)
            self.tap(device_id, x, y)

            # Random small wait after tap
            time.sleep(random.uniform(15, 25))

            logger.info(f"Started app {package} on {device_id}")
        except Exception as e:
            logger.error(f"Error starting app: {e}")

    def tap(self, device_id: str, x: int, y: int):
        """Tap on device screen with slight random jitter"""
        try:
            d = self._get_device(device_id)
            d.click(x, y)
            time.sleep(random.uniform(0.5, 0.7))
        except Exception as e:
            logger.warning(f"Tap failed on {device_id}: {e}")

    def get_connected_devices(self, limit=None, offset=0):
        """Get list of connected devices with pagination support"""
        try:
            logger.debug("Getting connected devices...")

            # ✅ Use adbutils to get all connected devices
            devices = adbutils.adb.device_list()
            device_ids = [d.serial for d in devices]

            # Add delay to avoid checking too fast
            time.sleep(random.uniform(0.2, 0.5))

            # Pagination
            if limit is not None:
                device_ids = device_ids[offset : offset + limit]

            logger.info(f"Found {len(device_ids)} connected device(s)")
            return device_ids

        except Exception as e:
            error_msg = f"Unexpected error getting devices: {e}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            return []

    def capture(self, device_id: str):
        """Capture screenshot from device and return as OpenCV image"""
        try:
            d = self._get_device(device_id)

            # Get screenshot as PIL Image
            screenshot = d.screenshot(format="opencv")

            return screenshot
        except Exception as e:
            logger.error(f"Failed to capture screenshot from {device_id}: {e}")
            return None

    def restart_adb_server(self):
        """Restart ADB server to resolve connection issues"""
        try:
            logger.info("Restarting ADB server...")

            # Clear device cache
            self.devices.clear()

            # uiautomator2 doesn't directly manage ADB server
            # We can use adb commands if needed
            import subprocess

            subprocess.run(
                [self.adb_path, "kill-server"],
                capture_output=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            subprocess.run(
                [self.adb_path, "start-server"],
                capture_output=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW,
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

            # Clear device cache
            self.devices.clear()

            # Use adb disconnect
            import subprocess

            subprocess.run(
                [self.adb_path, "disconnect"],
                capture_output=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            logger.info("All devices disconnected")
        except Exception as e:
            error_msg = f"Failed to disconnect devices: {e}"
            logger.error(error_msg)

    def get_device_info(self, device_id: str):
        """Get device information"""
        try:
            d = self._get_device(device_id)
            return d.info
        except Exception as e:
            logger.error(f"Failed to get device info: {e}")
            return None

    def is_screen_on(self, device_id: str):
        """Check if device screen is on"""
        try:
            d = self._get_device(device_id)
            return d.info.get("screenOn", False)
        except Exception as e:
            logger.error(f"Failed to check screen state: {e}")
            return False

    def wake_screen(self, device_id: str):
        """Wake device screen"""
        try:
            d = self._get_device(device_id)
            d.screen_on()
            logger.info(f"Screen turned on for {device_id}")
        except Exception as e:
            logger.error(f"Failed to wake screen: {e}")
