import subprocess
import logging
import config

logger = logging.getLogger(__name__)


class InstanceUtils:

    @staticmethod
    def start_instance(name):
        try:
            subprocess.run(
                [
                    config.DNCONSOLE,
                    "launch",
                    "--name",
                    str(name),
                ],
                cwd=config.LD_PATH,
                creationflags=subprocess.CREATE_NO_WINDOW,
                check=True,
            )
            logger.info(f"Started instance: {name}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to start instance {name}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error starting instance {name}: {e}")

    @staticmethod
    def close_instance(name):
        """
        Close LDPlayer instance by name
        """
        try:
            subprocess.run(
                [
                    config.DNCONSOLE,
                    "quit",
                    "--name",
                    str(name),
                ],
                cwd=config.LD_PATH,
                creationflags=subprocess.CREATE_NO_WINDOW,
                check=True,
            )
            logger.info(f"Closed instance: {name}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to close instance {name}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error closing instance {name}: {e}")
