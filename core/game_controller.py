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
import requests
import subprocess
import hashlib
import json
import os
import random
import time

logger = logging.getLogger(__name__)

def get_hwid():
    try:
        # Lấy BIOS UUID (ổn định hơn so với IP)
        cmd = "wmic csproduct get uuid"
        uuid = subprocess.check_output(cmd, shell=True).decode().split("\n")[1].strip()
        return hashlib.sha256(uuid.encode()).hexdigest()
    except Exception:
        return None

class GameController:
    def __init__(self):
        """Initialize game controller with business logic"""
        try:
            self.adbProcess = AdbProcess()
            self.home_manager = HouseManager(adb_process=self.adbProcess)
            self.device_tasks = {}
            self.current_device = None
            self.device_threads = {}
            self.device_paused = {}
            self.farm_priority = {}
            self.current_farm_index = {}
            # Persisted tasks file
            self.tasks_state_file = os.path.join("data", "tasks.json")
            self._load_tasks_from_file()
            # THÊM: Lock để tránh nhiều device login cùng lúc
            self.login_lock = threading.Lock()
            self.last_login_time = 0
            self.min_login_delay = random.randint(180, 300)
            logger.info("GameController initialized successfully")
            # Restart ADB trong thread phụ để không block UI
            threading.Thread(
                target=self.adbProcess.restart_adb_server,
                name="ADB-Restart-Thread",
                daemon=True
            ).start()

        except Exception as e:
            logger.error(f"Failed to initialize GameController: {e}")
            raise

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
            # Reload saved tasks from disk so UI can reflect defaults on refresh
            self._load_tasks_from_file()
            devices = self.adbProcess.get_connected_devices()
            
            if not devices:
                return {"success": True, "devices": [], "message": "No devices found"}
            
            # Filter out localhost devices
            if config.FILTER_LOCALHOST_DEVICES:
                devices = [d for d in devices if not any(pattern in d for pattern in config.LOCALHOST_PATTERNS)]
                
            if not devices:
                return {"success": True, "devices": [], "message": "No valid devices found (filtered out localhost)"}
                
            return {"success": True, "devices": devices, "message": f"Found {len(devices)} device(s)"}
            
        except requests.exceptions.ConnectionError:
            return {"success": False, "message": "❌ Failed to connect to server (connection error).", "show_error": True}
        except requests.exceptions.Timeout:
            return {"success": False, "message": "❌ Request timed out.", "show_error": True}
        except requests.exceptions.HTTPError as e:
            return {"success": False, "message": f"❌ HTTP error: {e}", "show_error": True}
        except requests.exceptions.RequestException as e:
            return {"success": False, "message": f"❌ Unexpected error: {e}", "show_error": True}
        except Exception as e:
            logger.error(traceback.format_exc())
            return {"success": False, "message": f"Failed to refresh devices: {e}", "show_error": True}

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
                        self.device_tasks.update({k: v for k, v in data.items() if isinstance(v, dict)})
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
                self.device_tasks[self.current_device] = current_tasks

            self.current_device = device
            # Default new device to paused state so UI shows 'Start' until user resumes
            if device not in self.device_paused:
                self.device_paused[device] = True
            
            # Get saved tasks for the selected device, or empty dict
            saved_tasks = self.device_tasks.get(device, {})
            
            # Ensure required fields exist with default values
            if "using_up" not in saved_tasks:
                saved_tasks["using_up"] = False
            if "wait_until" not in saved_tasks:
                saved_tasks["wait_until"] = None
            if "last_wait_duration" not in saved_tasks:
                saved_tasks["last_wait_duration"] = 0
            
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
                if field in existing_tasks and field not in tasks:
                    tasks[field] = existing_tasks[field]
            
            # Ensure required fields exist with default values
            if "using_up" not in tasks:
                tasks["using_up"] = False
            if "wait_until" not in tasks:
                tasks["wait_until"] = None
            if "last_wait_duration" not in tasks:
                tasks["last_wait_duration"] = 0
                
            self.device_tasks[device] = tasks
            # Persist tasks change
            self._save_tasks_to_file()

            # Start task thread if not exists and not paused
            if device not in self.device_threads and not self.device_paused.get(device, False):
                t = threading.Thread(target=self.run_device_tasks, args=(device,), daemon=True)
                self.device_threads[device] = t
                t.start()
                
        except Exception as e:
            logger.error(f"Failed to update device tasks: {e}")
            raise

    def open_house_manager(self):
        """Open house manager for current device"""
        if not self.current_device:
            raise ValueError("No device selected")
            
        house_manager = HouseManager(parent=None, adb_process=self.adbProcess, device_id=self.current_device)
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
    
    def _safe_login(self, device, adb_process, tasks):        
        # Thêm random delay ban đầu trước khi thử login (10-30 giây)
        initial_delay = random.randint(10, 30)
        time.sleep(initial_delay)
        
        # Acquire lock để đảm bảo chỉ 1 device login tại một thời điểm
        with self.login_lock:
            # Kiểm tra thời gian từ lần login cuối
            current_time = time.time()
            time_since_last_login = current_time - self.last_login_time
            
            if time_since_last_login < self.min_login_delay:
                additional_wait = self.min_login_delay - time_since_last_login
                time.sleep(additional_wait)
            
            # Thực hiện login
            adb_process.start_app(device, tasks.get("global"))
            
            # Cập nhật thời gian login cuối
            self.last_login_time = time.time()
            
            # Thêm delay sau khi login
            post_login_delay = random.randint(30, 60)
            time.sleep(post_login_delay)
    
    def is_within_blocked_hours(self):
        """Check if current time is within blocked hours (8:00-14:00 UTC)"""
        now_utc = datetime.now(timezone.utc)
        current_hour = now_utc.hour
        return 8 <= current_hour < 15
    
    def run_device_tasks(self, device):
        """Run device tasks with comprehensive error handling"""
        try:
            
            adb_process = AdbProcess(adb_path="adb/adb.exe")
            detect = Detect(adb=adb_process)
            train = TroopTrainer(adb_process=adb_process, detect=detect, device=device)
            explorer = Explore(adb_process=adb_process, detect=detect)
            farm = Farm(adb_process=adb_process, detect=detect)
            recruitment = Recruitment(adb_process=adb_process, detect=detect)
            no_action_counter = 0
            
            # Load persisted tasks and ensure defaults
            tasks = self.device_tasks[device]
            using_up = tasks.get("using_up", False)
            
            # Ensure all required fields exist
            if "using_up" not in tasks:
                tasks["using_up"] = False
            if "wait_until" not in tasks:
                tasks["wait_until"] = None
            if "last_wait_duration" not in tasks:
                tasks["last_wait_duration"] = 0
            
            # Check if we need to resume waiting from a previous session
            wait_until = tasks.get("wait_until")
            if wait_until:
                current_time = time.time()
                if current_time < wait_until:
                    remaining_seconds = int(wait_until - current_time)
                    remaining_minutes = remaining_seconds // 60
                    logger.info(f"[{device}] ⏰ Resuming wait: {remaining_minutes} minutes remaining...")
                    time.sleep(remaining_seconds)
                # Clear wait_until after resuming
                tasks["wait_until"] = None
                self.device_tasks[device] = tasks
                self._save_tasks_to_file()
            
            while True:
                try:
                    if self.device_paused.get(device, False):
                        time.sleep(5 * random.uniform(0.7, 1.4))
                        continue
                    executed_any = False
                    houses = load_data().get(device, {}).get("houses", [])
                    
                    # Capture screenshot
                    img = adb_process.capture(device)
                    if img is None:
                        time.sleep(2 * random.uniform(0.7, 1.4))
                        continue
                    tasks = self.device_tasks[device]     
                    
                    check_home = detect.check_object_exists(img, "./data/images/home.png")
                    if not check_home:
                        # Check for disconnection
                        disconnected_pos = detect.find_object_position(img, "./data/images/disconnected.png")
                        if disconnected_pos:
                            adb_process.tap(device, 638, 471)
                            detect.wait_until_found(device, "./data/images/home.png", timeout=100)
                            time.sleep(0.5 * random.uniform(0.7, 1.4))
                            continue
                           
                        # Always check
                        pos = detect.find_object_directory(img, "./data/images/always_check")
                        if pos:
                            adb_process.tap(device, *pos)
                            time.sleep(0.5 * random.uniform(0.7, 1.4))
                            continue
                            
                        goback_pos = detect.find_object_position(img, "./data/images/goback.png")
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
                        if detect.check_object_exists_directory(img, "./data/images/explore_check"):
                            if tasks.get("explore"):
                                explorer.perform_action_sequence()
                                executed_any = True
                                continue
                            elif tasks.get("cave"):
                                explorer.perform_action_cave_probe()
                                executed_any = True
                                continue
                    # Dismiss helper popups if present
                    helper_check = detect.find_object_directory(img, "./data/images/helpers_check")
                    if helper_check:
                        adb_process.tap(device, *helper_check)
                    
                    # Recruitment
                    if tasks.get("recruitment"):
                        recruitment.houses = houses
                        recruitment.device_id = device
                        requirement_pos = detect.find_object_directory(img, "./data/images/recruitment/check")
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
                        

                    # Farming
                    if tasks.get("farm"):
                        farm.device_id = device
                        
                        if using_up is True:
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
                            army_pos_1 = detect.find_object_position(img, "./data/images/armies/army_1.png")
                            army_pos_2 = detect.find_object_position(img, "./data/images/armies/army_2.png")
                            army_pos_3 = detect.find_object_position(img, "./data/images/armies/army_3.png")
                            army_pos_4 = detect.find_object_position(img, "./data/images/armies/army_4.png")
                            army_pos_5 = detect.find_object_position(img, "./data/images/armies/army_5.png")
                            
                            if army_pos_1 is None and army_count == 1:
                                farm.perform_action_farm(next_resource, farm_alliance=tasks.get("farm_alliance"))
                                executed_any = True
                            elif army_pos_2 is None and army_count == 2:
                                farm.perform_action_farm(next_resource, farm_alliance=tasks.get("farm_alliance"))
                                executed_any = True
                            elif army_pos_3 is None and army_count == 3:
                                farm.perform_action_farm(next_resource, farm_alliance=tasks.get("farm_alliance"))
                                executed_any = True
                            elif army_pos_4 is None and army_count == 4:
                                farm.perform_action_farm(next_resource, farm_alliance=tasks.get("farm_alliance"))
                                executed_any = True
                            elif army_pos_5 is None and army_count == 5:
                                farm.perform_action_farm(next_resource, farm_alliance=tasks.get("farm_alliance"))
                                executed_any = True
                            else:
                                pass
                                
                    detect.wait_until_found(device, "./data/images/home.png")
                    
                    # Decide sleep and no-action policy based on explore/cave
                    if tasks.get("cave"):
                        time.sleep(2 * random.uniform(0.7, 1.4))
                    elif tasks.get("explore"):
                        time.sleep(10 * random.uniform(0.7, 1.4))
                    else:
                        if executed_any:
                            time.sleep(random.randint(3, 5) * random.uniform(0.7, 1.4))
                        else:
                            # Fast retry when no actions executed
                            no_action_counter += 1
                            if no_action_counter >= 2:
                                
                                # LOGOUT: Đóng app
                                adb_process.close_app(device, tasks.get("global"))
                                
                                # CHỜ 20-30 PHÚT
                                delay_min = tasks.get("delay_min", 85)
                                delay_max = tasks.get("delay_max", 90)
                                wait_minutes = random.randint(delay_min, delay_max)
                                wait_seconds = wait_minutes * 60
                                
                                # Calculate and save wait_until timestamp
                                wait_until_timestamp = time.time() + wait_seconds
                                tasks["wait_until"] = wait_until_timestamp
                                tasks["last_wait_duration"] = wait_minutes
                                self.device_tasks[device] = tasks
                                self._save_tasks_to_file()
                                
                                logger.info(f"[{device}] 😴 No tasks available. Waiting {wait_minutes} minutes before retry...")
                                time.sleep(wait_seconds)
                                
                                # Clear wait_until after completing wait
                                tasks["wait_until"] = None
                                self.device_tasks[device] = tasks
                                self._save_tasks_to_file()
                                
                                # CHECK TIME-BASED BLOCKING FIRST
                                while self.is_within_blocked_hours():
                                    using_up = True
                                    # Save using_up state back to tasks
                                    tasks["using_up"] = using_up
                                    self.device_tasks[device] = tasks
                                    self._save_tasks_to_file()
                                    
                                    now_utc = datetime.now(timezone.utc)
                                    current_time = now_utc.strftime("%H:%M:%S UTC")
                                    logger.info(f"[{device}] ⏸️  Blocked time ({current_time}). Sleeping 5 minutes...")
                                    time.sleep(300)  # Sleep 5 minutes and recheck
                                self._safe_login(device, adb_process, tasks)
                                
                                no_action_counter = 0
                                continue
                            time.sleep(2 * random.uniform(0.7, 1.4))
                            continue
                    
                    # Reset counter if something executed or we are in explore/cave mode
                    if executed_any or tasks.get("explore") or tasks.get("cave"):
                        no_action_counter = 0
                    
                except Exception as e:
                    logger.error(traceback.format_exc())
                    time.sleep(config.ERROR_RETRY_DELAY)
                    
            del self.device_threads[device]
            
        except Exception as e:
            error_msg = f"Critical error in device task execution for {device}: {e}"
            logger.error(traceback.format_exc())
            
            if device in self.device_threads:
                del self.device_threads[device]
                
    def stop_all(self):
        """Stop all device tasks and threads"""
        try:
            for device in list(self.device_threads.keys()):
                self.device_paused[device] = True
            
            # Wait a moment to let threads notice the pause
            time.sleep(2)
            
            self.device_threads.clear()
            self.adbProcess.disconnect_all_devices()
        except Exception as e:
            logger.error(f"Failed to stop all tasks: {e}")
            raise