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

    def close_instance(instance):
        try:
            # Get full process list with verbose output
            result = subprocess.run(
                ["tasklist", "/v", "/fo", "csv"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            lines = result.stdout.splitlines()

            for line in lines:
                if "HD-Player.exe" in line and instance in line:
                    cols = [x.strip('"') for x in line.split('","')]
                    pid = cols[1]  # PID is the second column
                    subprocess.run(
                        ["taskkill", "/F", "/PID", pid],
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    print(f"Killed instance {instance} (PID {pid})")
                    return

            print(f"No instance found for name: {instance}")

        except Exception as e:
            print("Error:", e)