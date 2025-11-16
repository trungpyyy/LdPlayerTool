import subprocess
import logging

logger = logging.getLogger(__name__)


class InstanceUtils:
    @staticmethod
    def start_instance(instance):
        bluestacks_path = r"C:\Program Files\BlueStacks_msi5\HD-Player.exe"
        try:
            subprocess.run([bluestacks_path, "--instance", instance], check=True)
            logger.info(f"Started BlueStacks instance: {instance}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to start instance {instance}: {e}")

    @staticmethod
    def close_instance(instance_name):
        try:
            subprocess.run(
                [
                    "taskkill",
                    "/fi",
                    f"WINDOWTITLE eq {instance_name}",
                    "/IM",
                    "HD-Player.exe",
                    "/F",
                ],
                check=True,
            )
            logger.info(f"Closed BlueStacks instance: {instance_name}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to close instance {instance_name}: {e}")
