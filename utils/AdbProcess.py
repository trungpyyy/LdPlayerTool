import logging
import traceback
import time
import random
import socket
import uiautomator2 as u2
import adbutils
import subprocess, os
import config

logger = logging.getLogger(__name__)


class AdbProcess:
    def __init__(self, screen_width=720, screen_height=1280):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.devices = {}  # Cache device connections

    def _get_device(self, device_id: str):
        """Get or create a u2 device connection"""
        if device_id not in self.devices:
            try:
                # Clear any stale connection from cache if it exists
                if device_id in self.devices:
                    del self.devices[device_id]

                # Verify device is available via adbutils first
                try:
                    adb_devices = adbutils.adb.device_list()
                    device_found = any(d.serial == device_id for d in adb_devices)
                    if not device_found:
                        raise Exception(
                            f"Device {device_id} not found in ADB device list"
                        )
                except Exception as e:
                    logger.debug(f"Could not verify device via adbutils: {e}")

                # Connect using u2
                # Note: u2.connect() may internally call adbutils with timeout parameter
                # If that fails, we'll catch and handle it
                try:
                    self.devices[device_id] = u2.connect(device_id)
                except (TypeError, AttributeError) as e:
                    error_str = str(e).lower()
                    if "timeout" in error_str or "unexpected keyword" in error_str:
                        # This is the known issue - u2.connect() is trying to use timeout
                        # Try alternative: use adbutils to get device, then create u2 device directly
                        logger.warning(
                            f"u2.connect() failed with timeout error, trying alternative connection method..."
                        )
                        try:
                            # Get device via adbutils to verify it's available
                            adb_device = adbutils.adb.device(device_id)
                            if adb_device is None:
                                raise Exception(f"Device {device_id} not available")

                            # Parse host and port from device_id (e.g., "127.0.0.1:5555")
                            if ":" in device_id:
                                host, port = device_id.split(":")
                                # Verify connection is reachable
                                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                                sock.settimeout(2)
                                result = sock.connect_ex((host, int(port)))
                                sock.close()
                                if result != 0:
                                    raise Exception(f"Cannot reach {device_id}")

                            # Retry u2.connect() - sometimes it works on second try after verification
                            time.sleep(0.5)
                            self.devices[device_id] = u2.connect(device_id)
                            logger.info(
                                f"Connected to device {device_id} using alternative method"
                            )
                        except Exception as e2:
                            logger.error(
                                f"Alternative connection method also failed: {e2}"
                            )
                            # Re-raise the original timeout error with clearer message
                            raise Exception(f"ADB connect verification failed: {e}")
                    else:
                        raise

                logger.info(f"Connected to device {device_id}")
            except Exception as e:
                # Clear cache entry on failure
                if device_id in self.devices:
                    del self.devices[device_id]
                error_msg = str(e)
                if (
                    "timeout" in error_msg.lower()
                    or "unexpected keyword" in error_msg.lower()
                ):
                    logger.error(f"ADB connected but verification failed: {error_msg}")
                else:
                    logger.error(
                        f"1. Failed to connect to device {device_id}: {error_msg}"
                    )
                raise
        return self.devices[device_id]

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
            # Clear cache to force fresh connection
            if device_id in self.devices:
                del self.devices[device_id]
            d = self._get_device(device_id)
            logger.info(f"Device {device_id} connected successfully")
            return True
        except Exception as e:
            error_msg = str(e)
            if "timeout" in error_msg.lower():
                logger.error(
                    f"2. Failed to connect to device {device_id}: connect() got an unexpected keyword argument 'timeout'"
                )
            else:
                logger.error(f"3. Failed to connect to device {device_id}: {error_msg}")
            # Clear cache on failure
            if device_id in self.devices:
                del self.devices[device_id]
            return False

    def start_app(self, device_id: str, is_global: bool):
        """Start the RoK app gracefully"""
        try:
            d = self._get_device(device_id)
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"

            # Start the app
            d.app_start(package)

            # Randomized post-launch wait
            time.sleep(random.uniform(40, 55))

            # Tap center with jitter
            x = 360 + random.randint(-15, 15)
            y = 640 + random.randint(-15, 15)
            self.tap(device_id, x, y)

            # Random small wait after tap
            time.sleep(random.uniform(45, 55))
            self.tap(device_id, 1230, 665)
            time.sleep(0.5 * random.uniform(1.5, 2))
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

    def capture(self, device_id: str, max_retries=3):
        """Capture screenshot from device and return as OpenCV image"""
        for attempt in range(max_retries):
            try:

                # Clear device cache if this is a retry to force reconnection
                if attempt > 0 and device_id in self.devices:
                    del self.devices[device_id]
                    time.sleep(1)  # Brief delay before retry

                d = self._get_device(device_id)

                # Get screenshot as OpenCV image
                screenshot = d.screenshot(format="opencv")

                if screenshot is not None:
                    return screenshot

            except Exception as e:
                error_msg = str(e)
                if attempt < max_retries - 1:
                    if "timeout" in error_msg.lower():
                        logger.warning(
                            f"Connection verification failed (attempt {attempt + 1}/{max_retries}), retrying..."
                        )
                    else:
                        logger.warning(
                            f"Failed to capture screenshot (attempt {attempt + 1}/{max_retries}): {error_msg}"
                        )
                    # Clear cache and wait before retry
                    if device_id in self.devices:
                        del self.devices[device_id]
                    time.sleep(2)
                else:
                    if "timeout" in error_msg.lower():
                        logger.error(
                            f"Failed to capture screenshot from {device_id} after {max_retries} attempts: ADB connect verification failed: {error_msg}"
                        )
                    else:
                        logger.error(
                            f"Failed to capture screenshot from {device_id} after {max_retries} attempts: {error_msg}"
                        )

        return None

    def _dn_adb(self, name: str, cmd: str):
        """Run adb command via dnconsole"""
        result = subprocess.run(
            [config.DNCONSOLE, "adb", "--name", str(name), "--command", cmd],
            capture_output=True,
            text=True,
            cwd=config.LD_PATH,
        )
        return result

    def is_running(self, name: str):
        result = subprocess.run(
            [config.DNCONSOLE, "isrunning", "--name", str(name)],
            capture_output=True,
            text=True,
            cwd=config.LD_PATH,
        )
        return "running" in result.stdout.lower()

    def is_booted(self, name: str) -> bool:
        """Connect to a device using adb connect"""

        try:
            adb = self._dn_adb(name, "shell getprop sys.boot_completed")

            result = adb.stdout.strip().lower()

            if result == "1":
                return True
            else:
                return False

        except Exception as e:
            return False
