import logging
import random
import threading
import time
from utils.AdbProcess import AdbProcess
from utils.Detect import Detect
logger = logging.getLogger(__name__)

class Farm:
    def __init__(self, adb_process: AdbProcess, detect: Detect, device_id=None):
        self.adb_process = adb_process
        self.detect = detect
        self.device_id = device_id

    def perform_action_using_up(self) -> bool:
        image_paths = {
            "bag": "./data/images/bag.png",
            "list": "./data/images/farm/list.png",
            "up": "./data/images/farm/up.png",
            "farm_8": "./data/images/farm/farm_8.png",
            "farm_24": "./data/images/farm/farm_24.png",
            "using": "./data/images/farm/using.png",
            "close": "./data/images/always_check/close.png",
            "confirmHas": "./data/images/confirmHas.png",
        }

        def tap_wait(image_key):
            coords = self.detect.wait_until_found(
                self.device_id, image_paths[image_key]
            )
            if not coords:
                return None
            self.adb_process.tap(self.device_id, *coords)
            time.sleep(2 * random.uniform(0.7, 1.4))
            return True

        # Step 1: open bag
        if tap_wait("bag") is None:
            if tap_wait("list") is None or tap_wait("bag") is None:
                return False

        # Step 2: open up menu
        time.sleep(2)
        self.adb_process.tap(self.device_id, 620, 80)

        stop_event = threading.Event()
        success_flag = threading.Event()  # <-- will be set if success

        def find_24():
            if self.detect.wait_until_found(self.device_id, image_paths["farm_24"]):
                if not stop_event.is_set():
                    stop_event.set()
                    for key in ["farm_24", "using"]:
                        if tap_wait(key) is None:
                            return

                    stop_event_close_or_use = threading.Event()

                    def find_close():
                        if self.detect.wait_until_found(
                            self.device_id, image_paths["close"]
                        ):
                            if not stop_event_close_or_use.is_set():
                                stop_event_close_or_use.set()
                                tap_wait("close")
                                success_flag.set()  # success

                    def find_using():
                        if self.detect.wait_until_found(
                            self.device_id, image_paths["confirmHas"]
                        ):
                            if not stop_event_close_or_use.is_set():
                                stop_event_close_or_use.set()
                                tap_wait("confirmHas")
                                tap_wait("close")
                                success_flag.set()  # success

                    t_close = threading.Thread(target=find_close)
                    t_using = threading.Thread(target=find_using)
                    t_close.start()
                    t_using.start()
                    t_close.join()
                    t_using.join()

        t2 = threading.Thread(target=find_24)
        t2.start()
        t2.join()

        # Return True if success_flag was set
        return success_flag.is_set()

    def perform_action_farm(
        self, resource="food", farm_alliance: bool = False
    ):
        """Perform search farm action by detecting and tapping on specific icons."""

        image_paths = {
            "home": "./data/images/home.png",
            "search": "./data/images/search.png",
            "resource": f"./data/images/farm/{resource}.png",
            "searching": "./data/images/searching.png",
            "gather_btn": "./data/images/farm/GatherButton.png",
            "matching": "./data/images/matching.png",
            "resource_gather_btn": "./data/images/resource_gather_button.png",
            "matched": "./data/images/matched.png",
            "noAlliance": "./data/images/farm/noAlliance.png",
            "goback": "data/images/goback.png",
        }

        def tap_wait(image_key):
            coords = self.detect.wait_until_found(
                self.device_id, image_paths[image_key]
            )
            if not coords:
                return None
            if image_key == "matching":
                self.adb_process.tap(self.device_id, 640, 360)
            else:
                self.adb_process.tap(self.device_id, *coords)
            time.sleep(random.uniform(2.0, 2.5))
            return True

        if tap_wait("home") is None:
            return
        time.sleep(2)
        for key in ["search", "resource", "searching"]:
            if tap_wait(key) is None:
                return

        if farm_alliance is False:
            time.sleep(2)
            position = self.detect.wait_until_found(
                self.device_id, image_paths["noAlliance"], timeout=5
            )
            if position is None:
                while True:
                    if self.detect.wait_until_found(
                        self.device_id, image_paths["noAlliance"], timeout=6
                    ):
                        break
                    for key in ["search", "resource", "searching"]:
                        if tap_wait(key) is None:
                            return
                    time.sleep(2)

        if tap_wait("gather_btn") is None:
            return
        # --- chạy matching và resource_gather_btn song song ---
        stop_event = threading.Event()

        def find_matching():
            if self.detect.wait_until_found(self.device_id, image_paths["matching"]):
                if not stop_event.is_set():
                    stop_event.set()
                    self.adb_process.tap(self.device_id, 640, 360)
                    time.sleep(2)
                    tap_wait("goback")
                    self.detect.wait_until_found(self.device_id, "./data/images/home.png")

        def find_gather_btn():
            if self.detect.wait_until_found(
                self.device_id, image_paths["resource_gather_btn"]
            ):
                if not stop_event.is_set():
                    stop_event.set()
                    tap_wait("resource_gather_btn")
                    coords = self.detect.wait_until_found(
                        self.device_id, "./data/images/farm/rm_farm.png", timeout=3
                    )
                    if coords is not None:
                        self.adb_process.tap(self.device_id, *coords)
                    if tap_wait("matched") is not None:
                        tap_wait("goback")
                        self.detect.wait_until_found(
                            self.device_id, "./data/images/home.png"
                        )

        t1 = threading.Thread(target=find_matching)
        t2 = threading.Thread(target=find_gather_btn)

        t1.start()
        t2.start()

        t1.join()
        t2.join()

    ### add task get reource

    def perform_action_get_resource(self) -> bool:
        # Guard: device must be valid
        if not self.device_id:
            logger.warning("perform_action_get_resource aborted: device_id is None")
            return False

        image_paths = {
            "food": "./data/images/resource/food_2.png",
            "wood": "./data/images/resource/wood_2.png",
            "stone": "./data/images/resource/stone_2.png",
            "gold": "./data/images/resource/gold_2.png",
            "home": "./data/images/home.png",
            "goback": "./data/images/goback.png",  # FIX path
        }

        def tap_wait(image_key, timeout=10):
            image_path = image_paths.get(image_key)
            if not image_path:
                logger.error(f"Image key not found: {image_key}")
                return None

            coords = self.detect.wait_until_found(
                self.device_id,
                image_path,
                timeout=timeout,
            )
            if not coords:
                logger.warning(f"Image not found: {image_key}")
                return None

            self.adb_process.tap(self.device_id, *coords)
            time.sleep(2 * random.uniform(0.7, 1.4))
            return True
        for resource in image_paths:
            logger.info(f"Getting resource: {resource}")
            if tap_wait(resource) is None:
                logger.warning(f"Failed to get resource: {resource}")
                return False

        return True

    ### add task get vip

    def perform_action_get_vip(self):
        def tap_wait(image_key, timeout=10):
            image_path = image_paths.get(image_key)
            if not image_path:
                logger.error(f"Image key not found: {image_key}")
                return None

            coords = self.detect.wait_until_found(
                self.device_id,
                image_path,
                timeout=timeout,
            )
            if not coords:
                logger.warning(f"Image not found: {image_key}")
                return None

            self.adb_process.tap(self.device_id, *coords)
            time.sleep(2 * random.uniform(0.7, 1.4))
            return True
        image_paths = {
            "bag": "./data/images/bag.png",
            "list": "./data/images/farm/list.png",
        }
        # Step 1: open bag
        if self.detect.find_object_position(
            self.device_id, image_paths["bag"]
        ) is None:
            if tap_wait("list") is None:
                return False

        position_menu_vip = (140, 60)
        position_claim = (942, 360)
        position_screen_to_close = (605, 635)
        position_claim_daily_chest = (1020, 165)
        position_screen_to_close_2 = (605, 635)
        position_close_menu = (1090, 83)
        self.adb_process.tap(self.device_id, *position_menu_vip)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_claim)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_screen_to_close)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_claim_daily_chest)
        time.sleep(4)
        self.adb_process.tap(self.device_id, *position_screen_to_close_2)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_close_menu)
        time.sleep(3.5)
        return True
    ### add task get vip

    def perform_action_claim_cd(self):
        coords = self.detect.wait_until_found(self.device_id, "./data/images/farm/claim_cd/cd_1.png")
        if not coords:
            return None
        self.adb_process.tap(self.device_id, *coords)
        position_cd = (187, 217)
        position_claim_cd = (125, 224)
        position_confirm = (634, 532)
        position_back = (40, 33)
        self.adb_process.tap(self.device_id, *position_cd)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_claim_cd)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_confirm)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_back)
        time.sleep(3.5)
        self.adb_process.tap(self.device_id, *position_back)
        time.sleep(3.5)
        return True