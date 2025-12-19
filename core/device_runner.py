from datetime import datetime, timezone
import time
import logging
import traceback
import random
import config
from utils.HouseManager import load_data
from utils.AdbProcess import AdbProcess
from utils.Detect import Detect
from task.train import TroopTrainer
from task.explore import Explore
from task.farm import Farm
from task.requirement import Recruitment
from utils.InstanceUtils import InstanceUtils
from core.game_controller import GameController
logger = logging.getLogger(__name__)


class DeviceRunner:
    """Contains core game logic for running device tasks"""
    
    def __init__(self, controller: GameController):
        """
        Initialize DeviceRunner with reference to GameController
        
        Args:
            controller: GameController instance for accessing state and methods
        """
        self.controller = controller
    
    def is_within_blocked_hours(self):
        """Check if current time is within blocked hours (8:00-15:00 UTC)"""
        now_utc = datetime.now(timezone.utc)
        current_hour = now_utc.hour
        return 8 <= current_hour < 15
    
    def safe_login(self, device, adb_process, tasks):
        """Safely login to game with delays and locking"""
        # Thêm random delay ban đầu trước khi thử login (10-30 giây)
        initial_delay = random.randint(10, 30)
        time.sleep(initial_delay)
        
        # Acquire lock để đảm bảo chỉ 1 device login tại một thời điểm
        with self.controller.login_lock:
            # Kiểm tra thời gian từ lần login cuối
            current_time = time.time()
            time_since_last_login = current_time - self.controller.last_login_time
            
            if time_since_last_login < self.controller.min_login_delay:
                additional_wait = self.controller.min_login_delay - time_since_last_login
                time.sleep(additional_wait)
            
            # Thực hiện login
            adb_process.start_app(device, tasks.get("global"))
            
            # Cập nhật thời gian login cuối
            self.controller.last_login_time = time.time()
            
            # Thêm delay sau khi login
            post_login_delay = random.randint(30, 60)
            time.sleep(post_login_delay)
    
    def safe_start_instance(self, instance_name):
        """Safely start a BlueStacks instance with delays and locking"""
        # Thêm random delay ban đầu trước khi thử start instance (10-30 giây)
        initial_delay = random.randint(10, 30)
        time.sleep(initial_delay)
        
        # Acquire lock để đảm bảo chỉ 1 device start instance tại một thời điểm
        with self.controller.instance_start_lock:
            # Kiểm tra thời gian từ lần start instance cuối
            current_time = time.time()
            time_since_last_start = current_time - self.controller.last_instance_start_time
            
            if time_since_last_start < self.controller.min_instance_start_delay:
                additional_wait = self.controller.min_instance_start_delay - time_since_last_start
                time.sleep(additional_wait)
            
            # Thực hiện start instance
            InstanceUtils.start_instance(instance_name)
            
            # Cập nhật thời gian start instance cuối
            self.controller.last_instance_start_time = time.time()
            
            # Thêm delay sau khi start instance
            post_start_delay = random.randint(20, 40)
            time.sleep(post_start_delay)
    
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
            tasks = self.controller.device_tasks[device]
            using_up = tasks.get("using_up", False)
            instance_info = self.controller._get_instance_info(device)
            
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
                self.controller.device_tasks[device] = tasks
                self.controller._save_tasks_to_file()
            
            if adb_process.connect_device(device) is False:
                logger.info(f"[{device}] 🔄 Starting instance: {instance_info['display_name']}...")
                self.safe_start_instance(instance_info['instance'])
                logger.info(f"[{device}] ⏳ Waiting for instance to boot (100 seconds)...")
                time.sleep(100)
            
            while True:
                try:
                    if self.controller.device_paused.get(device, False):
                        time.sleep(5 * random.uniform(0.7, 1.4))
                        continue
                    
                    executed_any = False
                    houses = load_data().get(device, {}).get("houses", [])
                    
                    # Capture screenshot
                    img = adb_process.capture(device)
                    if img is None:
                        time.sleep(2 * random.uniform(0.7, 1.4))
                        continue
                    
                    tasks = self.controller.device_tasks[device]
                    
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
                                self.controller.device_tasks[device] = tasks
                                self.controller._save_tasks_to_file()

                        army_count = tasks.get("army_count")
                        next_resource = self.controller.get_next_farm_type(device, tasks)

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
                                try:
                                    # LOGOUT: Đóng app
                                    adb_process.close_app(device, tasks.get("global"))
                                    
                                    # CHỜ delay
                                    delay_min = tasks.get("delay_min", 85)
                                    delay_max = tasks.get("delay_max", 90)
                                    wait_minutes = random.randint(delay_min, delay_max)
                                    wait_seconds = wait_minutes * 60
                                    
                                    # Calculate and save wait_until timestamp
                                    wait_until_timestamp = time.time() + wait_seconds
                                    tasks["wait_until"] = wait_until_timestamp
                                    tasks["last_wait_duration"] = wait_minutes
                                    self.controller.device_tasks[device] = tasks
                                    self.controller._save_tasks_to_file()
                                    
                                    instance_closed = False
                                    
                                    if instance_info:
                                        # Close instance initially
                                        logger.info(f"[{device}] 🔒 Closing instance: {instance_info['display_name']}...")
                                        InstanceUtils.close_instance(instance_info['instance'])
                                        instance_closed = True
                                    
                                    logger.info(f"[{device}] 😴 No tasks available. Waiting {wait_minutes} minutes before retry...")
                                    time.sleep(wait_seconds)
                                    
                                    # Clear wait_until after completing wait
                                    tasks["wait_until"] = None
                                    self.controller.device_tasks[device] = tasks
                                    self.controller._save_tasks_to_file()
                                
                                    # Check blocked hours loop
                                    while self.is_within_blocked_hours():
                                        # Close instance on first entry to blocked hours
                                        if not instance_closed and instance_info:
                                            logger.info(f"[{device}] 🛑 Entering blocked hours. Closing app and instance...")
                                            try:
                                                adb_process.close_app(device, tasks.get("global"))
                                            except:
                                                pass  # App might already be closed
                                            time.sleep(5)
                                            InstanceUtils.close_instance(instance_info['instance'])
                                            instance_closed = True
                                        
                                        using_up = True
                                        # Save using_up state back to tasks
                                        tasks["using_up"] = using_up
                                        self.controller.device_tasks[device] = tasks
                                        self.controller._save_tasks_to_file()
                                        
                                        now_utc = datetime.now(timezone.utc)
                                        current_time = now_utc.strftime("%H:%M:%S UTC")
                                        logger.info(f"[{device}] ⏸️  Blocked time ({current_time}). Sleeping 5 minutes...")
                                        time.sleep(300)  # Sleep 5 minutes and recheck
                                    
                                    logger.info(f"[{device}] 🎯 Exited blocked hours loop. Instance closed: {instance_closed}")
                                    
                                    # Restart instance after exiting blocked hours
                                    if instance_closed and instance_info:
                                        logger.info(f"[{device}] ✅ Exiting blocked hours. Starting instance: {instance_info['display_name']}...")
                                        self.safe_start_instance(instance_info['instance'])
                                        logger.info(f"[{device}] ⏳ Waiting for instance to boot (100 seconds)...")
                                        time.sleep(100)
                                        
                                        # Reconnect ADB after instance restart
                                        logger.info(f"[{device}] 🔌 Reconnecting ADB...")
                                        max_retries = 5
                                        for retry in range(max_retries):
                                            try:
                                                adb_process.connect_device(device)
                                                logger.info(f"[{device}] ✅ ADB reconnected successfully")
                                                break
                                            except Exception as e:
                                                if retry < max_retries - 1:
                                                    logger.warning(f"[{device}] ⚠️  ADB connection failed (attempt {retry+1}/{max_retries}), retrying...")
                                                    time.sleep(10)
                                                else:
                                                    logger.error(f"[{device}] ❌ Failed to reconnect ADB after {max_retries} attempts")
                                                    raise
                                        
                                        instance_closed = False  # RESET FLAG after starting
                                    
                                    # Always login after exiting blocked hours or wait period
                                    logger.info(f"[{device}] 🔐 Starting login sequence...")
                                    self.safe_login(device, adb_process, tasks)
                                    logger.info(f"[{device}] ✅ Login sequence completed")
                                    
                                    no_action_counter = 0
                                except Exception as e:
                                    logger.error(f"[{device}] ❌ Error during wait/restart sequence: {e}")
                                    logger.error(traceback.format_exc())
                                    # Try to recover by restarting instance if it's closed
                                    if instance_closed and instance_info:
                                        try:
                                            logger.info(f"[{device}] 🔄 Attempting recovery: restarting instance...")
                                            self.safe_start_instance(instance_info['instance'])
                                            time.sleep(100)
                                            adb_process.connect_device(device)
                                            instance_closed = False
                                        except:
                                            logger.error(f"[{device}] ❌ Recovery failed")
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
            
            del self.controller.device_threads[device]
            
        except Exception as e:
            error_msg = f"Critical error in device task execution for {device}: {e}"
            logger.error(traceback.format_exc())
            
            if device in self.controller.device_threads:
                del self.controller.device_threads[device]

