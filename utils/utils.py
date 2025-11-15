from asyncio import subprocess
import hashlib
import logging
from time import time

logger = logging.getLogger(__name__)


def get_hwid():
    try:
        # Lấy BIOS UUID (ổn định hơn so với IP)
        cmd = "wmic csproduct get uuid"
        uuid = subprocess.check_output(cmd, shell=True).decode().split("\n")[1].strip()
        return hashlib.sha256(uuid.encode()).hexdigest()
    except Exception:
        return None
