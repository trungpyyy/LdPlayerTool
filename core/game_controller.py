from datetime import datetime, timezone
import threading
import time
import logging
import traceback
import config
from utils.HouseManager import HouseManager, load_data
from utils.AdbProcess import AdbProcess
from utils.Detect import Detect
from task.train import TroopTrainer
from task.explore import Explore
from task.farm import Farm
from task.requirement import Recruitment
from utils.InstanceUtils import InstanceUtils
import requests
import json
import os
import random
import subprocess

logger = logging.getLogger(__name__)


class GameController:
    def __init__(self):
        """Initialize game controller with business logic"""
        try:
            self.adbProcess = AdbProcess()
            self.home_manager = HouseManager(adb_process=self.adbProcess)
            self.device_tasks = {}
            self.current_device = None
            self.device_threads = {}
            self._connected_devices = (
                set()
            )  # Track connected devices to avoid repeated checks
            self.device_paused = {}
            self.farm_priority = {}
            self.current_farm_index = {}
            # BlueStacks instance mapping
            self.bluestacks_instances = {}
            self._load_instances()
            # Persisted tasks file
            self.tasks_state_file = os.path.join("data", "tasks.json")
            self._load_tasks_from_file()
            # Lock để tránh nhiều device login cùng lúc
            self.login_lock = threading.Lock()
            self.last_login_time = 0
            self.min_login_delay = random.randint(120, 240)
            # Lock để tránh nhiều device start instance cùng lúc
            self.instance_start_lock = threading.Lock()
            self.last_instance_start_time = 0
            self.min_instance_start_delay = random.randint(60, 120)
            # Lock để chỉ 1 instance chạy task (không phải cave/explore) tại một thời điểm
            self.single_instance_lock = threading.Lock()
            self.current_running_device = None
            logger.info("GameController initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize GameController: {e}")
            raise

    def _load_instances(self):
        """Load LDPlayer instances using dnconsole"""
        try:
            ld_path = r"C:\LDPlayer\LDPlayer9"
            dnconsole_path = os.path.join(ld_path, "dnconsole.exe")

            if not os.path.exists(dnconsole_path):
                logger.warning("dnconsole not found")
                return

            result = subprocess.run(
                [dnconsole_path, "list2"], capture_output=True, text=True, cwd=ld_path
            )

            if result.returncode != 0:
                logger.error("Failed to execute dnconsole list2")
                return

            self.bluestacks_instances = {}

            for line in result.stdout.strip().splitlines():
                parts = line.split(",")

                if len(parts) >= 2:
                    index = parts[0]
                    name_id = parts[1]
                    adb_device = f"emulator-{5554 + int(index) * 2}"
                    self.bluestacks_instances[adb_device] = {
                        "instance": name_id,
                        "display_name": name_id,
                    }
            logger.info(f"Loaded {len(self.bluestacks_instances)} LDPlayer instances")

        except Exception as e:
            logger.error(f"Failed to load LDPlayer instances: {e}")

    def get_device_display_name(self, device):
        """Get display name for device"""
        if device in self.bluestacks_instances:
            return f"{self.bluestacks_instances[device]['display_name']} ({device})"
        return device

    def _default_log(self, message, level="INFO"):
        """Default logging callback if no UI callback provided"""
        if level == "ERROR":
            logger.error(message)
        elif level == "WARNING":
            logger.warning(message)
        else:
            logger.info(message)

    def get_current_device(self):
        """Get currently selected device"""
        return self.current_device

    def is_device_paused(self, device):
        """Check if device is paused"""
        return self.device_paused.get(device, False)

    def refresh_devices(self):
        """Refresh connected devices and return result"""
        try:
            # Reload BlueStacks instances
            self._load_instances()

            # Reload saved tasks from disk so UI can reflect defaults on refresh
            self._load_tasks_from_file()

            # Use BlueStacks instances directly instead of ADB connected devices
            if not self.bluestacks_instances:
                return {
                    "success": True,
                    "devices": [],
                    "message": "No BlueStacks instances found",
                }

            # Build device list from BlueStacks instances
            devices_with_names = []
            for device_id, info in self.bluestacks_instances.items():
                print("Devices ", device_id, "info ", info)
                devices_with_names.append(
                    {
                        "id": device_id,  # 127.0.0.1:5555
                        "display_name": info["display_name"],  # "1", "2", etc.
                    }
                )

            # Sort by display_name for consistent ordering
            devices_with_names.sort(key=lambda x: x["display_name"])

            return {
                "success": True,
                "devices": devices_with_names,
                "message": f"Found {len(devices_with_names)} BlueStacks instance(s)",
            }

        except requests.exceptions.ConnectionError:
            return {
                "success": False,
                "message": "❌ Failed to connect to server (connection error).",
                "show_error": True,
            }
        except requests.exceptions.Timeout:
            return {
                "success": False,
                "message": "❌ Request timed out.",
                "show_error": True,
            }
        except requests.exceptions.HTTPError as e:
            return {
                "success": False,
                "message": f"❌ HTTP error: {e}",
                "show_error": True,
            }
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "message": f"❌ Unexpected error: {e}",
                "show_error": True,
            }
        except Exception as e:
            logger.error(traceback.format_exc())
            return {
                "success": False,
                "message": f"Failed to refresh devices: {e}",
                "show_error": True,
            }

    def _ensure_data_dir(self):
        data_dir = os.path.dirname(self.tasks_state_file)
        if data_dir and not os.path.exists(data_dir):
            os.makedirs(data_dir, exist_ok=True)

    def _load_tasks_from_file(self):
        """Load device tasks from JSON file into memory."""
        try:
            if os.path.exists(self.tasks_state_file):
                with open(self.tasks_state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        # Only accept dict[str, dict]
                        self.device_tasks.update(
                            {k: v for k, v in data.items() if isinstance(v, dict)}
                        )
        except Exception as e:
            logger.warning(f"Failed to load tasks state: {e}")

    def _save_tasks_to_file(self):
        """Persist current device tasks to JSON file."""
        try:
            self._ensure_data_dir()
            with open(self.tasks_state_file, "w", encoding="utf-8") as f:
                json.dump(self.device_tasks, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save tasks state: {e}")

    def get_tasks_for_device(self, device):
        """Return saved tasks for a device without changing selection."""
        return self.device_tasks.get(device, {})

    def select_device(self, device, current_tasks=None):
        """Select a device and return its saved tasks"""
        try:
            # Save current device tasks if there's a current device
            if self.current_device and current_tasks:
                # Preserve internal state fields when saving current device
                existing_current_tasks = self.device_tasks.get(self.current_device, {})
                preserved_fields = ["using_up", "wait_until", "last_wait_duration"]
                for field in preserved_fields:
                    # Preserve from existing if field not in current_tasks from UI
                    if field not in current_tasks:
                        if field in existing_current_tasks:
                            current_tasks[field] = existing_current_tasks[field]
                        else:
                            # Set default only if doesn't exist anywhere
                            if field == "using_up":
                                current_tasks[field] = False
                            elif field == "wait_until":
                                current_tasks[field] = None
                            elif field == "last_wait_duration":
                                current_tasks[field] = 0
                self.device_tasks[self.current_device] = current_tasks

            self.current_device = device
            # Default new device to paused state so UI shows 'Start' until user resumes
            if device not in self.device_paused:
                self.device_paused[device] = True

            # Get saved tasks for the selected device, or empty dict
            saved_tasks = self.device_tasks.get(device, {})
            logger.info(saved_tasks)
            # Ensure required fields exist with default values (preserve existing values)
            if "using_up" not in saved_tasks:
                saved_tasks["using_up"] = False
            if "wait_until" not in saved_tasks:
                saved_tasks["wait_until"] = None
            if "last_wait_duration" not in saved_tasks:
                saved_tasks["last_wait_duration"] = 0
            logger.info(saved_tasks)
            # Save initialized tasks back
            self.device_tasks[device] = saved_tasks
            self._save_tasks_to_file()

            return saved_tasks

        except Exception as e:
            logger.error(f"Failed to select device: {e}")
            raise

    def toggle_pause(self):
        """Toggle pause state for current device and return new state"""
        device = self.current_device
        if not device:
            raise ValueError("No device selected")

        paused = self.device_paused.get(device, False)
        self.device_paused[device] = not paused

        return self.device_paused[device]

    def update_device_tasks(self, device, tasks):
        """Update tasks for a device and start/manage threads"""
        try:
            # Get existing tasks to preserve internal state fields
            existing_tasks = self.device_tasks.get(device, {})

            # Preserve internal state fields that shouldn't be overwritten by UI
            preserved_fields = ["using_up", "wait_until", "last_wait_duration"]
            for field in preserved_fields:
                # Always preserve from existing_tasks if it exists, unless UI explicitly provides it
                if field not in tasks:
                    if field in existing_tasks:
                        tasks[field] = existing_tasks[field]
                    else:
                        # Only set default if field doesn't exist in either place
                        if field == "using_up":
                            tasks[field] = False
                        elif field == "wait_until":
                            tasks[field] = None
                        elif field == "last_wait_duration":
                            tasks[field] = 0

            self.device_tasks[device] = tasks
            # Persist tasks change
            self._save_tasks_to_file()

            # Start task thread if not exists and not paused
            if device not in self.device_threads and not self.device_paused.get(
                device, False
            ):
                t = threading.Thread(
                    target=self.run_device_tasks, args=(device,), daemon=True
                )
                self.device_threads[device] = t
                t.start()

        except Exception as e:
            logger.error(f"Failed to update device tasks: {e}")
            raise

    def open_house_manager(self):
        """Open house manager for current device"""
        if not self.current_device:
            raise ValueError("No device selected")

        house_manager = HouseManager(
            parent=None, adb_process=self.adbProcess, device_id=self.current_device
        )
        house_manager.run()

    def ensure_device_farm_state(self, device):
        """Ensure device has farm priority and current index initialized"""
        if device not in self.farm_priority:
            self.farm_priority[device] = ["food", "wood", "stone", "gold"]
        if device not in self.current_farm_index:
            self.current_farm_index[device] = 0

    def get_next_farm_type(self, device, tasks):
        """Get next farm resource type based on priority and availability"""
        self.ensure_device_farm_state(device)
        priority = self.farm_priority.get(device, ["food", "wood", "stone", "gold"])
        start_index = self.current_farm_index.get(device, 0)

        n = len(priority)
        for i in range(n):
            idx = (start_index + i) % n
            res_type = priority[idx]
            if tasks.get(res_type):
                # set next start index to the following resource
                self.current_farm_index[device] = (idx + 1) % n
                return res_type
        return None

    def _safe_login(self, device, adb_process: AdbProcess, tasks):
        current_time = time.time()
        time_since_last_login = current_time - self.last_login_time

        if time_since_last_login < self.min_login_delay:
            additional_wait = self.min_login_delay - time_since_last_login
            time.sleep(additional_wait)

        # Thực hiện login
        adb_process.start_app(device, tasks.get("global"))

        # Cập nhật thời gian login cuối
        self.last_login_time = time.time()

    def _safe_start_instance(self, instance_name):
        """Safely start a BlueStacks instance with delays and locking"""
        # Thêm random delay ban đầu trước khi thử start instance (10-30 giây)
        initial_delay = random.randint(10, 15)
        time.sleep(initial_delay)

        # Acquire lock để đảm bảo chỉ 1 device start instance tại một thời điểm
        with self.instance_start_lock:
            # Kiểm tra thời gian từ lần start instance cuối
            current_time = time.time()
            time_since_last_start = current_time - self.last_instance_start_time

            if time_since_last_start < self.min_instance_start_delay:
                additional_wait = self.min_instance_start_delay - time_since_last_start
                time.sleep(additional_wait)

            # Thực hiện start instance
            InstanceUtils.start_instance(instance_name)

            # Cập nhật thời gian start instance cuối
            self.last_instance_start_time = time.time()

            # Thêm delay sau khi start instance
            post_start_delay = random.randint(20, 40)
            time.sleep(post_start_delay)

    def is_within_blocked_hours(self):
        """Check if current time is within blocked hours (9:00-15:00 UTC)"""
        now_utc = datetime.now(timezone.utc)
        current_hour = now_utc.hour
        return 1 <= current_hour <= 1

    def _get_instance_info(self, device):
        """Get BlueStacks instance info for device"""
        if device in self.bluestacks_instances:
            return self.bluestacks_instances[device]
        return None

    def run_device_tasks(self, device):
        """Run device tasks with comprehensive error handling"""
        try:
            adb_process = AdbProcess()
            detect = Detect(adb=adb_process)
            train = TroopTrainer(adb_process=adb_process, detect=detect, device=device)
            explorer = Explore(adb_process=adb_process, detect=detect)
            farm = Farm(adb_process=adb_process, detect=detect)
            recruitment = Recruitment(adb_process=adb_process, detect=detect)
            no_action_counter = 0
            is_get_resource = False

            enable_close_instance = True

            # Load persisted tasks and ensure defaults
            tasks = self.device_tasks[device]
            using_up = tasks.get("using_up", False)
            instance_info = self._get_instance_info(device)
            # Ensure all required fields exist
            if "using_up" not in tasks:
                tasks["using_up"] = False
            if "wait_until" not in tasks:
                tasks["wait_until"] = None
            if "last_wait_duration" not in tasks:
                tasks["last_wait_duration"] = 0

            # Check if we need to resume waiting from a previous session
            wait_until = tasks.get("wait_until")
            _last_wait_duration = tasks.get("last_wait_duration", 0)
            if wait_until:
                current_time = time.time()
                if current_time < wait_until + _last_wait_duration * 60:
                    remaining_seconds = int(
                        wait_until + _last_wait_duration * 60 - current_time
                    )
                    remaining_minutes = remaining_seconds // 60
                    logger.info(
                        f"[{device}] ⏰ Resuming wait: {remaining_minutes} minutes remaining..."
                    )
                    time.sleep(remaining_seconds)
                # Clear wait_until after resuming
                tasks["wait_until"] = None
                self.device_tasks[device] = tasks
                self._save_tasks_to_file()
            if adb_process.is_booted(instance_info["display_name"]) is False:
                self._safe_start_instance(instance_info["instance"])
                logger.info(
                    f"[{device}] ⏳ Waiting for instance to boot (100 seconds)..."
                )
                time.sleep(60)
            self.adbProcess.tap(device, 1230, 665)
            time.sleep(0.5 * random.uniform(1.5, 2))
            while True:
                try:
                    if self.device_paused.get(device, False):
                        time.sleep(5 * random.uniform(0.7, 1.4))
                        continue

                    tasks = self.device_tasks.get(device, {})

                    # Global blocked-hours guard: luôn ưu tiên check giờ chặn
                    if self.is_within_blocked_hours():
                        instance_closed = False
                        try:
                            if instance_info and enable_close_instance:
                                # Đảm bảo app/instance được đóng trong giờ chặn
                                logger.info(
                                    f"[{device}] 🛑 Entering blocked hours (global guard). Closing app and instance..."
                                )
                                try:
                                    adb_process.close_app(device, tasks.get("global"))
                                except Exception:
                                    pass  # App có thể đã tắt
                                time.sleep(5)
                                InstanceUtils.close_instance(
                                    instance_info["display_name"]
                                )
                                self._connected_devices.discard(device)
                                instance_closed = True

                            # Luôn set using_up để sau khi hết blocked sẽ chạy using_up
                            using_up = True
                            tasks["using_up"] = True
                            self.device_tasks[device] = tasks
                            self._save_tasks_to_file()

                            # Ở yên trong blocked hours, 5 phút check một lần
                            while self.is_within_blocked_hours():
                                now_utc = datetime.now(timezone.utc)
                                current_time = now_utc.strftime("%H:%M:%S UTC")
                                logger.info(
                                    f"[{device}] ⏸️  Blocked time (global guard {current_time}). Sleeping 5 minutes..."
                                )
                                time.sleep(300)

                            logger.info(
                                f"[{device}] 🎯 Exited blocked hours (global guard). Instance closed: {instance_closed}"
                            )

                            if (
                                instance_closed
                                and instance_info
                                and enable_close_instance
                            ):
                                logger.info(
                                    f"[{device}] ⏳ Waiting for single instance lock (after blocked hours)..."
                                )
                                while True:
                                    with self.single_instance_lock:
                                        if self.current_running_device is None:
                                            self.current_running_device = device
                                            logger.info(
                                                f"[{device}] 🔓 Acquired single instance lock (after blocked hours)"
                                            )
                                            break
                                    time.sleep(10 * random.uniform(0.7, 1.4))

                                logger.info(
                                    f"[{device}] ✅ Exiting blocked hours. Starting instance: {instance_info['display_name']}..."
                                )
                                self._safe_start_instance(instance_info["instance"])
                                logger.info(
                                    f"[{device}] ⏳ Waiting for instance to boot (60 seconds)..."
                                )
                                time.sleep(60)

                                logger.info(
                                    f"[{device}] 🔌 Reconnecting ADB after blocked hours..."
                                )
                                max_retries = 5
                                for retry in range(max_retries):
                                    if adb_process.is_booted(device):
                                        logger.info(
                                            f"[{device}] ✅ ADB reconnected successfully"
                                        )
                                        break

                                    if retry < max_retries - 1:
                                        time.sleep(10)
                                    else:
                                        logger.error(
                                            f"[{device}] ❌ Failed to reconnect ADB after {max_retries} attempts"
                                        )
                                        raise Exception(
                                            f"ADB reconnect failed for {device}"
                                        )

                            # Luôn login lại sau khi hết blocked hours
                            logger.info(
                                f"[{device}] 🔐 Starting login sequence after blocked hours..."
                            )
                            self._safe_login(device, adb_process, tasks)
                            logger.info(
                                f"[{device}] ✅ Login sequence completed after blocked hours"
                            )

                            no_action_counter = 0
                            continue
                        except Exception as e:
                            logger.error(
                                f"[{device}] ❌ Error during global blocked-hours guard: {e}"
                            )
                            logger.error(traceback.format_exc())
                            # Thử recover nếu instance đã đóng
                            if instance_closed and instance_info:
                                try:
                                    logger.info(
                                        f"[{device}] 🔄 Attempting recovery after blocked-hours error: restarting instance..."
                                    )
                                    self._safe_start_instance(instance_info["instance"])
                                    time.sleep(60)
                                    adb_process.connect_device(device)
                                except Exception:
                                    logger.error(
                                        f"[{device}] ❌ Recovery after blocked-hours error failed"
                                    )
                            continue

                    # Check if this is cave/explore task (allowed to run concurrently)
                    is_cave_or_explore = tasks.get("cave") or tasks.get("explore")

                    # For non-cave/explore tasks, only allow 1 instance at a time
                    if not is_cave_or_explore:
                        if (
                            self.current_running_device is not None
                            and self.current_running_device != device
                        ):
                            # Another device is running, wait
                            logger.info(
                                f"[{device}] ⏳ Waiting for another device to finish..."
                            )
                            time.sleep(10 * random.uniform(0.7, 1.4))
                            continue
                        # Acquire lock for this device
                        if self.current_running_device != device:
                            with self.single_instance_lock:
                                if self.current_running_device is None:
                                    self.current_running_device = device
                                else:
                                    logger.info(
                                        f"[{device}] ⏳ Waiting for another device to finish..."
                                    )
                                    time.sleep(10 * random.uniform(0.7, 1.4))
                                    continue
                    # Only check connection if not already connected or failed recently
                    if device not in self._connected_devices:
                        if adb_process.connect_device(device) is False:
                            logger.info(
                                f"[{device}] 🔄 Starting instance: {instance_info['display_name']}..."
                            )
                            self._safe_start_instance(instance_info["instance"])
                            logger.info(
                                f"[{device}] ⏳ Waiting for instance to boot (100 seconds)..."
                            )
                            time.sleep(60)
                        else:
                            self._connected_devices.add(device)
                    executed_any = False
                    houses = load_data().get(device, {}).get("houses", [])

                    # Capture screenshot
                    img = adb_process.capture(device)
                    if img is None:
                        self._connected_devices.discard(device)  # Mark as disconnected
                        time.sleep(2 * random.uniform(0.7, 1.4))
                        continue
                    tasks = self.device_tasks[device]

                    check_home = detect.check_object_exists(
                        img, "./data/images/home.png"
                    )
                    if not check_home:
                        # Check for disconnection
                        disconnected_pos = detect.find_object_position(
                            img, "./data/images/disconnected.png"
                        )
                        if disconnected_pos:
                            adb_process.tap(device, 638, 471)
                            detect.wait_until_found(
                                device, "./data/images/home.png", timeout=100
                            )
                            time.sleep(0.5 * random.uniform(0.7, 1.4))
                            continue

                        # Always check
                        pos = detect.find_object_directory(
                            img, "./data/images/always_check"
                        )
                        if pos:
                            adb_process.tap(device, *pos)
                            time.sleep(0.5 * random.uniform(0.7, 1.4))
                            continue

                        goback_pos = detect.find_object_position(
                            img, "./data/images/goback.png"
                        )
                        if goback_pos:
                            adb_process.tap(device, *goback_pos)
                            detect.wait_until_found(device, "./data/images/home.png")
                            time.sleep(0.5 * random.uniform(0.7, 1.4))
                            continue

                        # Nếu không tìm thấy home và các trường hợp trên, restart app
                        adb_process.close_app(device, tasks.get("global"))
                        time.sleep(10 * random.uniform(0.7, 1.4))
                        adb_process.start_app(device, tasks.get("global"))
                        time.sleep(30 * random.uniform(0.7, 1.4))
                        continue

                    # Explore / Cave
                    if tasks.get("explore") or tasks.get("cave"):
                        explorer.houses = houses
                        explorer.device_id = device
                        if detect.check_object_exists_directory(
                            img, "./data/images/explore_check"
                        ):
                            if tasks.get("explore"):
                                explorer.perform_action_sequence()
                                executed_any = True
                                continue
                            elif tasks.get("cave"):
                                explorer.perform_action_cave_probe()
                                executed_any = True
                                continue
                    # Dismiss helper popups if present
                    helper_check = detect.find_object_directory(
                        img, "./data/images/helpers_check"
                    )
                    if helper_check:
                        adb_process.tap(device, *helper_check)

                    # Recruitment
                    if tasks.get("recruitment"):
                        recruitment.houses = houses
                        recruitment.device_id = device
                        requirement_pos = detect.find_object_directory(
                            img, "./data/images/recruitment/check"
                        )
                        if requirement_pos:
                            recruitment.perform_action_requirement(img)
                            executed_any = True

                    # Training
                    if tasks.get("train"):
                        train.device = device
                        train.houses = houses
                        check_existed = train.auto_train_units(img)
                        if check_existed:
                            executed_any = True
                    farm.device_id = device
                    ## Get resource
                    if is_get_resource is False:
                        farm.perform_action_get_resource()
                        is_get_resource = True
                    # Farming
                    if tasks.get("farm"):

                        if using_up is True:
                            ### using get vip
                            logger.info(f"[{device}] ⏳ Performing action get vip...")
                            farm.perform_action_get_vip()
                            time.sleep(0.5 * random.uniform(1.5, 2))
                            logger.info(f"[{device}] ⏳ Performing action using up...")
                            farm.perform_action_claim_cd()
                            time.sleep(0.5 * random.uniform(2, 2.5))

                            time.sleep(0.5 * random.uniform(0.7, 1.4))
                            if farm.perform_action_using_up():
                                using_up = False
                                # Save using_up state back to tasks
                                tasks["using_up"] = using_up
                                self.device_tasks[device] = tasks
                                self._save_tasks_to_file()

                        army_count = tasks.get("army_count")
                        next_resource = self.get_next_farm_type(device, tasks)

                        if not next_resource:
                            pass
                        else:
                            army_pos_1 = detect.find_object_position(
                                img, "./data/images/armies/army_1.png"
                            )
                            army_pos_2 = detect.find_object_position(
                                img, "./data/images/armies/army_2.png"
                            )
                            army_pos_3 = detect.find_object_position(
                                img, "./data/images/armies/army_3.png"
                            )
                            army_pos_4 = detect.find_object_position(
                                img, "./data/images/armies/army_4.png"
                            )
                            army_pos_5 = detect.find_object_position(
                                img, "./data/images/armies/army_5.png"
                            )

                            if army_pos_1 is None and army_count == 1:
                                farm.perform_action_farm(
                                    next_resource,
                                    farm_alliance=tasks.get("farm_alliance"),
                                )
                                executed_any = True
                            elif army_pos_2 is None and army_count == 2:
                                farm.perform_action_farm(
                                    next_resource,
                                    farm_alliance=tasks.get("farm_alliance"),
                                )
                                executed_any = True
                            elif army_pos_3 is None and army_count == 3:
                                farm.perform_action_farm(
                                    next_resource,
                                    farm_alliance=tasks.get("farm_alliance"),
                                )
                                executed_any = True
                            elif army_pos_4 is None and army_count == 4:
                                farm.perform_action_farm(
                                    next_resource,
                                    farm_alliance=tasks.get("farm_alliance"),
                                )
                                executed_any = True
                            elif army_pos_5 is None and army_count == 5:
                                farm.perform_action_farm(
                                    next_resource,
                                    farm_alliance=tasks.get("farm_alliance"),
                                )
                                executed_any = True
                            else:
                                pass

                    detect.wait_until_found(device, "./data/images/home.png")

                    # Decide sleep and no-action policy based on explore/cave
                    if tasks.get("cave"):
                        time.sleep(1 * random.uniform(0.7, 1.4))
                    elif tasks.get("explore"):
                        time.sleep(10 * random.uniform(0.7, 1.4))
                    else:
                        if executed_any:
                            time.sleep(random.randint(3, 5) * random.uniform(0.7, 1.4))
                        else:
                            # Fast retry when no actions executed
                            no_action_counter += 1
                            if no_action_counter >= 2:
                                try:
                                    # Release single instance lock before waiting
                                    if self.current_running_device == device:
                                        with self.single_instance_lock:
                                            self.current_running_device = None
                                    is_get_resource = False
                                    # LOGOUT: Đóng app
                                    adb_process.close_app(device, tasks.get("global"))

                                    # CHỜ delay
                                    delay_min = tasks.get("delay_min", 85)
                                    delay_max = tasks.get("delay_max", 90)
                                    wait_minutes = random.randint(delay_min, delay_max)
                                    wait_seconds = wait_minutes * 60

                                    # Calculate and save wait_until timestamp
                                    tasks["wait_until"] = time.time()
                                    tasks["last_wait_duration"] = wait_minutes
                                    self.device_tasks[device] = tasks
                                    self._save_tasks_to_file()

                                    instance_closed = False

                                    if instance_info and enable_close_instance:
                                        # Close instance initially
                                        logger.info(
                                            f"[{device}] 🔒 Closing instance: {instance_info['instance']}..."
                                        )
                                        InstanceUtils.close_instance(
                                            instance_info["display_name"]
                                        )
                                        self._connected_devices.discard(
                                            device
                                        )  # Mark as disconnected
                                        instance_closed = True

                                    logger.info(
                                        f"[{device}] 😴 No tasks available. Waiting {wait_minutes} minutes before retry..."
                                    )
                                    time.sleep(wait_seconds)

                                    # Clear wait_until after completing wait
                                    tasks["wait_until"] = None
                                    self.device_tasks[device] = tasks
                                    self._save_tasks_to_file()

                                    # Check blocked hours loop
                                    while self.is_within_blocked_hours():
                                        # Close instance on first entry to blocked hours
                                        if (
                                            not instance_closed
                                            and instance_info
                                            and enable_close_instance
                                        ):
                                            logger.info(
                                                f"[{device}] 🛑 Entering blocked hours. Closing app and instance..."
                                            )
                                            try:
                                                adb_process.close_app(
                                                    device, tasks.get("global")
                                                )
                                            except:
                                                pass  # App might already be closed
                                            time.sleep(5)
                                            InstanceUtils.close_instance(
                                                instance_info["display_name"]
                                            )
                                            self._connected_devices.discard(
                                                device
                                            )  # Mark as disconnected
                                            instance_closed = True

                                        # Save using_up state back to tasks
                                        tasks["using_up"] = True
                                        self.device_tasks[device] = tasks
                                        self._save_tasks_to_file()

                                        now_utc = datetime.now(timezone.utc)
                                        current_time = now_utc.strftime("%H:%M:%S UTC")
                                        logger.info(
                                            f"[{device}] ⏸️  Blocked time ({current_time}). Sleeping 5 minutes..."
                                        )
                                        time.sleep(300)  # Sleep 5 minutes and recheck

                                    logger.info(
                                        f"[{device}] 🎯 Exited blocked hours loop. Instance closed: {instance_closed}"
                                    )

                                    # Restart instance after exiting blocked hours
                                    if (
                                        instance_closed
                                        and instance_info
                                        and enable_close_instance
                                    ):
                                        # Wait to acquire single instance lock before starting
                                        logger.info(
                                            f"[{device}] ⏳ Waiting for single instance lock..."
                                        )
                                        while True:
                                            with self.single_instance_lock:
                                                if self.current_running_device is None:
                                                    self.current_running_device = device
                                                    logger.info(
                                                        f"[{device}] 🔓 Acquired single instance lock"
                                                    )
                                                    break
                                            time.sleep(10 * random.uniform(0.7, 1.4))

                                        logger.info(
                                            f"[{device}] ✅ Exiting blocked hours. Starting instance: {instance_info['display_name']}..."
                                        )
                                        self._safe_start_instance(
                                            instance_info["instance"]
                                        )
                                        logger.info(
                                            f"[{device}] ⏳ Waiting for instance to boot (60 seconds)..."
                                        )
                                        time.sleep(60)

                                        # Reconnect ADB after instance restart
                                        logger.info(
                                            f"[{device}] 🔌 Reconnecting ADB..."
                                        )
                                        max_retries = 5
                                        for retry in range(max_retries):
                                            if adb_process.is_booted(device):
                                                logger.info(
                                                    f"[{device}] ✅ ADB reconnected successfully"
                                                )
                                                break

                                            if retry < max_retries - 1:
                                                time.sleep(10)
                                            else:
                                                logger.error(
                                                    f"[{device}] ❌ Failed to reconnect ADB after {max_retries} attempts"
                                                )
                                                raise Exception(
                                                    f"ADB reconnect failed for {device}"
                                                )

                                        instance_closed = (
                                            False  # RESET FLAG after starting
                                        )

                                    # Always login after exiting blocked hours or wait period
                                    logger.info(
                                        f"[{device}] 🔐 Starting login sequence..."
                                    )
                                    self._safe_login(device, adb_process, tasks)
                                    logger.info(
                                        f"[{device}] ✅ Login sequence completed"
                                    )

                                    no_action_counter = 0
                                except Exception as e:
                                    logger.error(
                                        f"[{device}] ❌ Error during wait/restart sequence: {e}"
                                    )
                                    logger.error(traceback.format_exc())
                                    # Try to recover by restarting instance if it's closed
                                    if instance_closed and instance_info:
                                        try:
                                            logger.info(
                                                f"[{device}] 🔄 Attempting recovery: restarting instance..."
                                            )
                                            self._safe_start_instance(
                                                instance_info["instance"]
                                            )
                                            time.sleep(60)
                                            adb_process.connect_device(device)
                                            instance_closed = False
                                        except:
                                            logger.error(
                                                f"[{device}] ❌ Recovery failed"
                                            )
                                    # Continue to next iteration
                                continue
                            time.sleep(2 * random.uniform(0.7, 1.4))
                            continue

                    # Reset counter if something executed or we are in explore/cave mode
                    if executed_any or tasks.get("explore") or tasks.get("cave"):
                        no_action_counter = 0

                except Exception as e:
                    logger.error(traceback.format_exc())
                    time.sleep(config.ERROR_RETRY_DELAY)

        except Exception as e:
            # Release lock on error
            if self.current_running_device == device:
                with self.single_instance_lock:
                    self.current_running_device = None
            logger.error(traceback.format_exc())

            if device in self.device_threads:
                del self.device_threads[device]
