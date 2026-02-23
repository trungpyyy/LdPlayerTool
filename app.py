import tkinter as tk
from tkinter import ttk, messagebox
import logging
import traceback
import config
from core.game_controller import GameController

# Get logger
logger = logging.getLogger(__name__)


class App(tk.Tk):
    def __init__(self):
        try:
            super().__init__()
            self.title(config.WINDOW_TITLE)
            self.geometry(f"{config.WINDOW_WIDTH}x{config.WINDOW_HEIGHT}")
            self.resizable(False, False)
            self.protocol("WM_DELETE_WINDOW", self.on_close)

            # Try to set icon, but don't crash if it fails
            try:
                self.iconbitmap("./data/images/icons/favicon.ico")
            except Exception as e:
                logger.warning(f"Could not load icon: {e}")

            self.configure(bg=config.WINDOW_BACKGROUND)

            # Initialize game controller (business logic)
            self.game_controller = GameController()

            # Initialize UI components
            self._init_ui()

            logger.info("App initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize App: {e}")
            logger.error(traceback.format_exc())
            messagebox.showerror(
                "Initialization Error", f"Failed to start application: {e}"
            )
            raise

    def _init_ui(self):
        """Initialize UI components with error handling"""
        try:
            # Device selection
            self.device_label = tk.Label(self, text="Select Device:")
            self.device_label.pack(pady=5)

            self.device_combo = ttk.Combobox(self, state="readonly", width=40)
            self.device_combo.pack(pady=5)
            self.device_combo.bind("<<ComboboxSelected>>", self.on_device_selected)

            self.refresh_button = tk.Button(
                self, text="🔄 Refresh Devices", command=self.refresh_devices
            )
            self.refresh_button.pack(pady=5)

            self.status_label = tk.Label(self, text="", fg="green")
            self.status_label.pack()

            # Task checkboxes
            self.tasks = {
                "farm": tk.BooleanVar(),
                "farm_alliance": tk.BooleanVar(),
                "explore": tk.BooleanVar(),
                "train": tk.BooleanVar(),
                "cave": tk.BooleanVar(),
                "food": tk.BooleanVar(),
                "wood": tk.BooleanVar(),
                "stone": tk.BooleanVar(),
                "gold": tk.BooleanVar(),
                "recruitment": tk.BooleanVar(),
                "army_count": tk.IntVar(value=1),
                "global": tk.BooleanVar(),
                "delay_min": tk.IntVar(value=85),  # NEW: Min delay in minutes
                "delay_max": tk.IntVar(value=90),  # NEW: Max delay in minutes
            }

            self.checkbox_global = tk.Checkbutton(
                self,
                text="Bản quốc tế",
                variable=self.tasks["global"],
                command=self.on_task_changed,
            )
            self.checkbox_global.pack(anchor="w", padx=20)

            # Individual task checkboxes
            self.checkbox_recruitment = tk.Checkbutton(
                self,
                text="Tuyển dụng",
                variable=self.tasks["recruitment"],
                command=self.on_task_changed,
            )
            self.checkbox_farm = tk.Checkbutton(
                self,
                text="Thu hoạch",
                variable=self.tasks["farm"],
                command=self.on_task_changed,
            )
            self.checkbox_farm_alliance = tk.Checkbutton(
                self,
                text="Thu hoạch (Liên minh)",
                variable=self.tasks["farm_alliance"],
                command=self.on_task_changed,
            )
            self.checkbox_explore = tk.Checkbutton(
                self,
                text="Dò mây",
                variable=self.tasks["explore"],
                command=self.on_task_changed,
            )
            self.checkbox_cave = tk.Checkbutton(
                self,
                text="Dò hang",
                variable=self.tasks["cave"],
                command=self.on_task_changed,
            )
            self.checkbox_train = tk.Checkbutton(
                self,
                text="Huấn luyện lính",
                variable=self.tasks["train"],
                command=self.on_task_changed,
            )

            # Pack main checkboxes
            self.checkbox_recruitment.pack(anchor="w", padx=20)
            self.checkbox_farm.pack(anchor="w", padx=20)
            self.checkbox_farm_alliance.pack(anchor="w", padx=20)

            # Resources frame
            resources_frame = tk.Frame(self)
            resources_frame.pack(anchor="w", padx=20)

            # Create resource checkboxes
            self.checkbox_food = tk.Checkbutton(
                resources_frame,
                text="Food",
                variable=self.tasks["food"],
                command=self.on_task_changed,
            )
            self.checkbox_wood = tk.Checkbutton(
                resources_frame,
                text="Wood",
                variable=self.tasks["wood"],
                command=self.on_task_changed,
            )
            self.checkbox_stone = tk.Checkbutton(
                resources_frame,
                text="Stone",
                variable=self.tasks["stone"],
                command=self.on_task_changed,
            )
            self.checkbox_gold = tk.Checkbutton(
                resources_frame,
                text="Gold",
                variable=self.tasks["gold"],
                command=self.on_task_changed,
            )

            # Army count spinbox
            self.spin = tk.Spinbox(
                from_=1,
                to=5,
                font=("Arial", 14),
                textvariable=self.tasks["army_count"],
                width=5,
            )
            self.spin.bind("<Return>", self.on_task_changed)
            self.spin.pack(padx=20, pady=5)

            # NEW: Delay configuration frame
            delay_frame = tk.Frame(self)
            delay_frame.pack(padx=20, pady=10)

            tk.Label(
                delay_frame,
                text="⏱️ Thời gian chờ khi hết việc (phút):",
                font=("Arial", 10, "bold"),
            ).pack(anchor="w")

            delay_inputs_frame = tk.Frame(delay_frame)
            delay_inputs_frame.pack(anchor="w", pady=5)

            tk.Label(delay_inputs_frame, text="Từ:", font=("Arial", 9)).pack(
                side="left", padx=(0, 5)
            )
            self.delay_min_spin = tk.Spinbox(
                delay_inputs_frame,
                from_=1,
                to=180,
                font=("Arial", 12),
                textvariable=self.tasks["delay_min"],
                width=5,
            )
            self.delay_min_spin.bind("<Return>", self.on_task_changed)
            self.delay_min_spin.pack(side="left", padx=5)

            tk.Label(delay_inputs_frame, text="đến:", font=("Arial", 9)).pack(
                side="left", padx=(10, 5)
            )
            self.delay_max_spin = tk.Spinbox(
                delay_inputs_frame,
                from_=1,
                to=180,
                font=("Arial", 12),
                textvariable=self.tasks["delay_max"],
                width=5,
            )
            self.delay_max_spin.bind("<Return>", self.on_task_changed)
            self.delay_max_spin.pack(side="left", padx=5)

            tk.Label(delay_inputs_frame, text="phút", font=("Arial", 9)).pack(
                side="left", padx=5
            )

            # Pack resource checkboxes
            self.checkbox_food.pack(side="left", padx=20)
            self.checkbox_wood.pack(side="left", padx=5)
            self.checkbox_stone.pack(side="left", padx=5)
            self.checkbox_gold.pack(side="left", padx=5)

            # Pack remaining checkboxes
            self.checkbox_explore.pack(anchor="w", padx=20)
            self.checkbox_cave.pack(anchor="w", padx=20)
            self.checkbox_train.pack(anchor="w", padx=20)

            # Control buttons
            # Default to 'Start' until a device is selected and resumed
            self.pause_button = tk.Button(
                self, text="▶️ Bắt đầu", command=self.toggle_pause
            )
            self.pause_button.pack(pady=10)

            self.home_manager_button = tk.Button(
                self, text="🏠 Quản lý nhà", command=self.open_house_manager
            )
            self.home_manager_button.pack(pady=10)

        except Exception as e:
            logger.error(f"Failed to initialize UI: {e}")
            logger.error(traceback.format_exc())
            raise

    def log_message(self, message, level="INFO"):
        """Add message to log display and logging system"""
        try:
            # Add to file logging
            if level == "ERROR":
                logger.error(message)
            elif level == "WARNING":
                logger.warning(message)
            else:
                logger.info(message)

        except Exception as e:
            logger.error(f"Error in log_message: {e}")

    def open_house_manager(self):
        """Open house manager with error handling"""
        try:
            display_name = self.device_combo.get()
            if not display_name:
                self.log_message("No device selected for house management", "WARNING")
                messagebox.showwarning("Warning", "Please select a device first")
                return

            # Convert display name to device ID
            device_id = self.device_id_map.get(display_name)
            if not device_id:
                self.log_message(
                    f"Could not find device ID for: {display_name}", "ERROR"
                )
                return

            self.log_message(
                f"Opening house manager for device: {display_name} ({device_id})"
            )

            # Temporarily set current device for house manager
            old_device = self.game_controller.current_device
            self.game_controller.current_device = device_id

            self.game_controller.open_house_manager()

            # Restore original device
            self.game_controller.current_device = old_device

        except Exception as e:
            error_msg = f"Failed to open house manager: {e}"
            self.log_message(error_msg, "ERROR")
            logger.error(traceback.format_exc())
            messagebox.showerror("Error", error_msg)

    def refresh_devices(self):
        """Refresh connected devices with error handling"""
        try:
            self.log_message("Refreshing device list...")
            result = self.game_controller.refresh_devices()

            if result["success"]:
                devices_data = result["devices"]
                if devices_data:
                    # Extract display names for combobox and map to device IDs
                    # devices_data = [{"id": "127.0.0.1:5555", "display_name": "1"}, ...]
                    self.device_id_map = {
                        d["display_name"]: d["id"] for d in devices_data
                    }
                    display_names = [d["display_name"] for d in devices_data]

                    # Preserve current selection if still available
                    previous_display = self.device_combo.get()
                    previous_device_id = self.device_id_map.get(previous_display)

                    self.device_combo["values"] = display_names

                    if previous_display and previous_display in display_names:
                        # Keep existing selection; do not trigger task reload
                        self.device_combo.set(previous_display)
                        selection_changed = False
                        # Reload saved tasks for current device into UI
                        saved = self.game_controller.get_tasks_for_device(
                            previous_device_id
                        )
                        if saved:
                            for task, var in self.tasks.items():
                                var.set(saved.get(task, var.get()))
                            # Also update pause button state
                            is_paused = self.game_controller.is_device_paused(
                                previous_device_id
                            )
                            if is_paused:
                                self.pause_button.config(text="▶️ Bắt đầu")
                            else:
                                self.pause_button.config(text="⏸ Tạm dừng")
                    else:
                        # Select first device only if nothing selected or previous no longer available
                        self.device_combo.current(0)
                        selection_changed = True

                    self.status_label.config(
                        text=f"✔ Found {len(display_names)} device(s).", fg="green"
                    )
                    self.log_message(
                        f"Found {len(display_names)} device(s): {', '.join(display_names)}"
                    )

                    # Only update controller/UI when the selection actually changed
                    if selection_changed:
                        self.on_device_selected()
                else:
                    self.device_combo["values"] = []
                    self.device_combo.set("")
                    self.device_id_map = {}
                    self.status_label.config(text="⚠️ No valid devices found.", fg="red")
                    self.log_message("No valid devices found", "WARNING")
            else:
                self.device_combo["values"] = []
                self.device_combo.set("")
                self.device_id_map = {}
                self.status_label.config(text="❌ Error refreshing devices", fg="red")
                if result.get("show_error", True):
                    messagebox.showerror("Error", result["message"])

        except Exception as e:
            error_msg = f"Failed to refresh devices: {e}"
            self.log_message(error_msg, "ERROR")
            logger.error(traceback.format_exc())
            self.status_label.config(text="❌ Error refreshing devices", fg="red")
            messagebox.showerror("Error", error_msg)

    def toggle_pause(self):
        """Toggle pause state with error handling"""
        try:
            display_name = self.device_combo.get()
            if not display_name:
                self.log_message("No device selected for pause toggle", "WARNING")
                return

            # Convert display name to device ID
            if not hasattr(self, "device_id_map"):
                self.device_id_map = {}

            device_id = self.device_id_map.get(display_name)
            if not device_id:
                self.log_message(
                    f"Could not find device ID for: {display_name}", "ERROR"
                )
                return

            # Temporarily set current device for toggle
            old_device = self.game_controller.current_device
            self.game_controller.current_device = device_id

            is_paused = self.game_controller.toggle_pause()

            # Restore original device (though it should be the same)
            self.game_controller.current_device = old_device

            if is_paused:
                self.pause_button.config(text="▶️ Bắt đầu")
                self.log_message(
                    f"Paused tasks for device: {display_name} ({device_id})"
                )
            else:
                self.pause_button.config(text="⏸ Tạm dừng")
                self.log_message(
                    f"Resumed tasks for device: {display_name} ({device_id})"
                )
                self.on_task_changed()

        except Exception as e:
            error_msg = f"Failed to toggle pause: {e}"
            self.log_message(error_msg, "ERROR")
            logger.error(traceback.format_exc())

    def on_device_selected(self, event=None):
        """Handle device selection with error handling"""
        try:
            display_name = self.device_combo.get()
            if not display_name:
                return

            # Convert display name to actual device ID
            if not hasattr(self, "device_id_map"):
                self.device_id_map = {}

            device_id = self.device_id_map.get(display_name)
            if not device_id:
                self.log_message(
                    f"Could not find device ID for: {display_name}", "ERROR"
                )
                return

            self.log_message(f"Device selected: {display_name} ({device_id})")

            # Save current tasks and load tasks for selected device
            current_tasks = {task: var.get() for task, var in self.tasks.items()}
            loaded_tasks = self.game_controller.select_device(device_id, current_tasks)

            # Update UI with loaded tasks
            for task, var in self.tasks.items():
                var.set(loaded_tasks.get(task, var.get()))

            # Update pause button
            is_paused = self.game_controller.is_device_paused(device_id)
            if is_paused:
                self.pause_button.config(text="▶️ Bắt đầu")
            else:
                self.pause_button.config(text="⏸ Tạm dừng")

        except Exception as e:
            error_msg = f"Failed to handle device selection: {e}"
            self.log_message(error_msg, "ERROR")
            logger.error(traceback.format_exc())

    def on_task_changed(self, event=None):
        """Handle task changes with error handling"""
        try:
            display_name = self.device_combo.get()
            if not display_name:
                return

            # Convert display name to device ID
            if not hasattr(self, "device_id_map"):
                self.device_id_map = {}

            device_id = self.device_id_map.get(display_name)
            if not device_id:
                self.log_message(
                    f"Could not find device ID for: {display_name}", "ERROR"
                )
                return

            # Validate delay values
            delay_min = self.tasks["delay_min"].get()
            delay_max = self.tasks["delay_max"].get()

            if delay_min > delay_max:
                messagebox.showwarning(
                    "Cảnh báo",
                    "Thời gian tối thiểu không được lớn hơn thời gian tối đa!",
                )
                self.tasks["delay_min"].set(delay_max)
                return

            # Get current task states
            current_tasks = {task: var.get() for task, var in self.tasks.items()}

            # Update game controller with new tasks
            self.game_controller.update_device_tasks(device_id, current_tasks)

            # Log task changes
            active_tasks = [
                task
                for task, var in self.tasks.items()
                if isinstance(var.get(), bool) and var.get()
            ]
            if active_tasks:
                self.log_message(
                    f"Tasks activated for {display_name} ({device_id}): {', '.join(active_tasks)}"
                )
            else:
                self.log_message(f"No active tasks for {display_name} ({device_id})")

        except Exception as e:
            error_msg = f"Failed to handle task change: {e}"
            self.log_message(error_msg, "ERROR")
            logger.error(traceback.format_exc())

    def open_house_manager(self):
        """Open house manager with error handling"""
        try:
            display_name = self.device_combo.get()
            if not display_name:
                self.log_message("No device selected for house management", "WARNING")
                messagebox.showwarning("Warning", "Please select a device first")
                return

            # Convert display name to device ID
            if not hasattr(self, "device_id_map"):
                self.device_id_map = {}

            device_id = self.device_id_map.get(display_name)
            if not device_id:
                self.log_message(
                    f"Could not find device ID for: {display_name}", "ERROR"
                )
                return

            self.log_message(
                f"Opening house manager for device: {display_name} ({device_id})"
            )

            # Temporarily set current device for house manager
            old_device = self.game_controller.current_device
            self.game_controller.current_device = device_id

            self.game_controller.open_house_manager()

            # Restore original device
            self.game_controller.current_device = old_device

        except Exception as e:
            error_msg = f"Failed to open house manager: {e}"
            self.log_message(error_msg, "ERROR")
            logger.error(traceback.format_exc())
            messagebox.showerror("Error", error_msg)

    def on_close(self):
        """Handle window close event (clicking X button)"""
        try:
            self.log_message("Application is closing...")

            self.destroy()
        except Exception as e:
            logger.error(f"Error on close: {e}")
            logger.error(traceback.format_exc())
            self.destroy()


if __name__ == "__main__":
    # This would be handled by main.py
    pass
