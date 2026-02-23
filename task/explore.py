import time

from utils.AdbProcess import AdbProcess
from utils.Detect import Detect
import logging

logger = logging.getLogger(__name__)
ACTION_IMAGES = [
    "./data/images/dotham_1.png",
    "./data/images/dotham_2.png",
    "./data/images/dotham_3.png",
    "./data/images/send.png",
    "./data/images/goback.png",
]

ACTION_IMAGES_CAVE_PROBE = [
    "./data/images/cave_probe_4.png",
    "./data/images/send.png",
    "./data/images/goback.png",
]


class Explore:
    def __init__(
        self, adb_process: AdbProcess, detect: Detect, device_id=None, houses=None
    ):
        """
        :param adb_process: Instance of AdbProcess to interact with the device.
        :param device_id: ID of the device to perform actions on.
        :param detect: Instance of Detect to find objects on the screen.
        """
        self.detect = detect
        self.adb_process = adb_process
        self.device_id = device_id
        self.houses = houses or []

    def _tap_by_template_list(self, image_list: list):
        """Dò tìm và tap theo danh sách ảnh template."""
        for idx, image_path in enumerate(image_list, start=1):
            pos = self.detect.wait_until_found(self.device_id, image_path)
            if pos:
                self.adb_process.tap(self.device_id, *pos)
                time.sleep(0.3)
            else:
                return

    def _tap_by_template_cave_list(self, image_list: list):
        """Dò tìm và tap theo danh sách ảnh template."""
        for idx, image_path in enumerate(image_list, start=1):
            pos = self.detect.wait_until_found(self.device_id, image_path, time_delay=1)
            if pos:
                self.adb_process.tap(self.device_id, *pos)
                time.sleep(0.3)
            else:
                return

    def perform_action_sequence(self):
        coord = next((h for h in self.houses if h["name"] == "Trinh sát"), None)
        if coord:
            pos_tap = (coord["x"], coord["y"])
            self.adb_process.tap(self.device_id, *pos_tap)
        else:
            logger.error("❌ Không tìm thấy tọa độ Trinh sát, không thể dò mây.")
            return
        time.sleep(0.5)
        self._tap_by_template_list(ACTION_IMAGES)
        time.sleep(5)

    def perform_action_cave_probe(self):
        coord = next((h for h in self.houses if h["name"] == "Trinh sát"), None)
        if coord:
            pos_tap = (coord["x"], coord["y"])
            self.adb_process.tap(self.device_id, *pos_tap)
        else:
            logger.error("❌ Không tìm thấy tọa độ Trinh sát, không thể dò mây.")
            return
        time.sleep(0.5)

        cave_probe_pos = self.detect.wait_until_found(
            self.device_id, "./data/images/dotham_1.png", time_delay=1
        )
        if cave_probe_pos:
            self.adb_process.tap(self.device_id, *cave_probe_pos)
        else:
            logger.error("❌ Không tìm thấy dotham_1.png")
            return

        time.sleep(0.85)
        # Tap vào 2 tọa độ cố định (nếu cần, bạn có thể tìm template thay vì hardcode)
        self.adb_process.tap(self.device_id, 750, 212)  # CAVE_PROBE 2
        time.sleep(0.85)
        self.adb_process.tap(self.device_id, 993, 605)  # CAVE_PROBE 3
        time.sleep(0.85)

        # Thực hiện các bước còn lại
        self._tap_by_template_cave_list(ACTION_IMAGES_CAVE_PROBE)
        time.sleep(5)
