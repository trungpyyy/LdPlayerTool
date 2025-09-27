import subprocess
import cv2
import numpy as np
import logging
import traceback
import time

logger = logging.getLogger(__name__)
CREATE_NO_WINDOW = 0x08000000 
class AdbProcess:
    def __init__(self, adb_path="adb/adb.exe"):
        self.adb_path = adb_path
        self._test_adb_connection()

    def _test_adb_connection(self):
        """Test if ADB is accessible and working"""
        try:
            result = subprocess.run([self.adb_path, "version"], 
                                  capture_output=True, text=True, timeout=10, creationflags=CREATE_NO_WINDOW)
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
        
    def check_app_running(self, device_id: str) -> bool:
        """Check if a specific app is running on the device"""
        try:
            result = subprocess.run(
                [self.adb_path, "-s", device_id, "shell", "pidof", "com.rok.gp.vn"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW
            )
            
            if result.returncode != 0:
                logger.error(f"Failed to check app running: {result.stderr}")
                return False
            
            return bool(result.stdout.strip())
        except Exception as e:
            logger.error(f"Error checking if com.rok.gp.vn is running on {device_id}: {e}")
            return False
        
    def check_notification(self, device_id: str, is_global: bool) -> bool:
        """Check if a specific package has active notifications on the device"""
        try:
            result = subprocess.run(
                [self.adb_path, "-s", device_id, "shell", "dumpsys", "notification"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW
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
            logger.error(f"Error checking notifications for com.rok.gp.vn on {device_id}: {e}")
            return False
    def close_app(self, device_id, is_global):
        """Close an app on the device"""
        try:
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"
            command = [self.adb_path, "-s", device_id, "shell", "am", "force-stop", package]
            subprocess.run(command, capture_output=True, creationflags=CREATE_NO_WINDOW)
        except Exception as e:
            self.log_message(f"Error closing app: {e}", "ERROR")

    def start_app(self, device_id, is_global):
        """Open an app on the device"""
        try:
            package = "com.lilithgame.roc.gp" if is_global else "com.rok.gp.vn"
            command = [self.adb_path, "-s", device_id, "shell", "monkey",
                    "-p", package, "-c", "android.intent.category.LAUNCHER", "1"]
            subprocess.run(command, capture_output=True, creationflags=CREATE_NO_WINDOW)
            
            time.sleep(30)
            self.tap(device_id, 360, 640)
            time.sleep(25)
        except Exception as e:
            self.log_message(f"Error starting app: {e}", "ERROR")

    def tap(self, device_id, x, y):
        """Tap on device screen"""
        try:
            command = [self.adb_path, "-s", device_id, "shell", "input", "tap", str(x), str(y)]
            subprocess.run(command, capture_output=True, creationflags=CREATE_NO_WINDOW)
        except:
            pass


    def get_connected_devices(self):
        """Get list of connected devices with error handling and logging"""
        try:
            logger.debug("Getting connected devices...") 
            result = subprocess.run([self.adb_path, "devices"],
                                    capture_output=True, text=True, timeout=15,
                                    creationflags=CREATE_NO_WINDOW)
            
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
            
            logger.info(f"Found {len(devices)} connected device(s)")
            return devices
            
        except subprocess.TimeoutExpired:
            error_msg = "Device list command timed out"
            logger.error(error_msg)
            return []
        except subprocess.CalledProcessError as e:
            error_msg = f"Error listing devices: {e}"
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
            result = subprocess.run(command, capture_output=True, creationflags=CREATE_NO_WINDOW)

            if result.returncode != 0 or not result.stdout:
                return None

            return cv2.imdecode(np.frombuffer(result.stdout, np.uint8), cv2.IMREAD_COLOR)
        except:
            return None


    def is_device_connected(self, device_id):
        """Check if a specific device is still connected"""
        try:
            devices = self.get_connected_devices()
            return device_id in devices
        except Exception as e:
            logger.error(f"Error checking device connection for {device_id}: {e}")
            return False

    def restart_adb_server(self):
        """Restart ADB server to resolve connection issues"""
        try:
            logger.info("Restarting ADB server...")
            
            # Kill ADB server
            subprocess.run([self.adb_path, "kill-server"], 
                         capture_output=True, timeout=10, creationflags=CREATE_NO_WINDOW)
            
            # Wait a moment
            time.sleep(2)
            
            # Start ADB server
            subprocess.run([self.adb_path, "start-server"], 
                         capture_output=True, timeout=10, creationflags=CREATE_NO_WINDOW)
            
            
            logger.info("ADB server restarted successfully")
            return True
            
        except Exception as e:
            error_msg = f"Failed to restart ADB server: {e}"
            logger.error(error_msg)
            return False