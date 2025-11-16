import subprocess
import logging

logger = logging.getLogger(__name__)


class InstanceUtils:
    @staticmethod
    def start_instance(instance):
        """
        Start a BlueStacks instance by its instance name (e.g., "Pie64", "Pie64_1")
        """
        bluestacks_path = r"C:\Program Files\BlueStacks_msi5\HD-Player.exe"
        try:
            subprocess.Popen(
                [bluestacks_path, "--instance", instance],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            logger.info(f"Started BlueStacks instance: {instance}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to start instance {instance}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error starting instance {instance}: {e}")

    @staticmethod
    def close_instance(instance):
        """
        Close a BlueStacks instance by its instance name (e.g., "Pie64", "Pie64_1")
        This kills the HD-Player.exe process for the specific instance
        """
        try:
            # Use instance name directly with taskkill
            # BlueStacks window title format: "BlueStacks App Player"
            # But we need to kill by instance, so use a different approach
            
            # Method 1: Try killing by window title (if display name works)
            # This might not work reliably, so we'll use a more robust method
            
            # Method 2: Kill all HD-Player.exe processes with the instance name in command line
            # First, get the PID of the instance
            result = subprocess.run(
                [
                    "wmic",
                    "process",
                    "where",
                    f"name='HD-Player.exe' and commandline like '%--instance {instance}%'",
                    "get",
                    "processid"
                ],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0 and result.stdout:
                lines = result.stdout.strip().split('\n')
                for line in lines[1:]:  # Skip header
                    pid = line.strip()
                    if pid and pid.isdigit():
                        subprocess.run(
                            ["taskkill", "/F", "/PID", pid],
                            check=True,
                            creationflags=subprocess.CREATE_NO_WINDOW
                        )
                        logger.info(f"Closed BlueStacks instance: {instance} (PID: {pid})")
            else:
                logger.warning(f"Could not find running instance: {instance}")
                
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to close instance {instance}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error closing instance {instance}: {e}")