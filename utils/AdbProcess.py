import logging
import traceback
import time
import random
import socket
import uiautomator2 as u2
import adbutils
import subprocess

logger = logging.getLogger(__name__)


class AdbProcess:
    def __init__(self, adb_path="adb/adb.exe", screen_width=720, screen_height=1280):
        self.adb_path = adb_path
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.devices = {}  # Cache device connections
        
    def adb_connect(self, device_id: str):
        """Connect to a device using adb connect"""
        try:
            adb = subprocess.run(
                [self.adb_path, "connect", device_id],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            output = adb.stdout.strip().lower()

            if "connected to" in output:
                # logger.info(f"ADB connected to {device_id}")
                return True
            else:
                logger.error(f"ADB failed to connect to {device_id}: {output}")
                raise Exception(f"ADB connect failed: {output}")

        except Exception as e:
            logger.error(f"Unexpected error during adb connect to {device_id}: {e}")
            raise   
    def adb_disconnect(self, device_id: str):
        """Disconnect a device using adb disconnect"""
        try:
            adb = subprocess.run(
                [self.adb_path, "disconnect", device_id],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            output = adb.stdout.strip().lower()

            if "disconnected" in output:
                logger.info(f"ADB disconnected from {device_id}")
                return True
            else:
                logger.error(f"ADB failed to disconnect from {device_id}: {output}")
                raise Exception(f"ADB disconnect failed: {output}")

        except Exception as e:
            logger.error(f"Unexpected error during adb disconnect from {device_id}: {e}")
            raise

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
                        raise Exception(f"Device {device_id} not found in ADB device list")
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
                        logger.warning(f"u2.connect() failed with timeout error, trying alternative connection method...")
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
                            logger.info(f"Connected to device {device_id} using alternative method")
                        except Exception as e2:
                            logger.error(f"Alternative connection method also failed: {e2}")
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
                if "timeout" in error_msg.lower() or "unexpected keyword" in error_msg.lower():
                    logger.error(f"ADB connected but verification failed: {error_msg}")
                else:
                    logger.error(f"Failed to connect to device {device_id}: {error_msg}")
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
            # Ensure ADB connection first
            self.adb_connect(device_id)
            # Clear cache to force fresh connection
            if device_id in self.devices:
                del self.devices[device_id]
            d = self._get_device(device_id)
            logger.info(f"Device {device_id} connected successfully")
            return True
        except Exception as e:
            error_msg = str(e)
            if "timeout" in error_msg.lower():
                logger.error(f"Failed to connect to device {device_id}: connect() got an unexpected keyword argument 'timeout'")
            else:
                logger.error(f"Failed to connect to device {device_id}: {error_msg}")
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
                # Ensure ADB connection first
                self.adb_connect(device_id)
                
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
                        logger.warning(f"Connection verification failed (attempt {attempt + 1}/{max_retries}), retrying...")
                    else:
                        logger.warning(f"Failed to capture screenshot (attempt {attempt + 1}/{max_retries}): {error_msg}")
                    # Clear cache and wait before retry
                    if device_id in self.devices:
                        del self.devices[device_id]
                    time.sleep(2)
                else:
                    if "timeout" in error_msg.lower():
                        logger.error(f"Failed to capture screenshot from {device_id} after {max_retries} attempts: ADB connect verification failed: {error_msg}")
                    else:
                        logger.error(f"Failed to capture screenshot from {device_id} after {max_retries} attempts: {error_msg}")
        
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
