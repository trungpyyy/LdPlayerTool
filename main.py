import logging
import traceback
import os
from datetime import datetime
from tkinter import messagebox
import config

# ---------------- LOGGING SETUP ------------------
def setup_logging():
    """Setup logging configuration with file and console output"""
    # Create logs directory if it doesn't exist
    if config.LOG_LEVEL.upper() == "OFF":
        logging.disable(logging.CRITICAL)
        return logging.getLogger(__name__)
    if not os.path.exists(config.LOG_DIRECTORY):
        os.makedirs(config.LOG_DIRECTORY)
    
    # Configure logging
    log_filename = f'{config.LOG_DIRECTORY}/{config.LOG_FILENAME_PREFIX}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
    
    # Convert string log level to logging constant
    log_level = getattr(logging, config.LOG_LEVEL.upper(), logging.INFO)
    
    logging.basicConfig(
        level=log_level,
        format=config.LOG_FORMAT,
        handlers=[
            logging.FileHandler(log_filename, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

# ---- Main Application Entry Point ----
if __name__ == "__main__":
    try:
        # Validate configuration first
        config_errors = config.validate_config()
        if config_errors:
            error_msg = "Configuration errors found:\n" + "\n".join(f"• {error}" for error in config_errors)
            logger.info(error_msg)
            if config.SHOW_ERROR_DIALOGS:
                messagebox.showerror("Configuration Error", error_msg)
            exit(1)
        
        logger.info("Starting Rise of Kingdoms Tool...")
        logger.info("Configuration loaded successfully")
        
        # Import and create the app
        from app import AdbApp
        app = AdbApp(adb_path=config.ADB_PATH)
        logger.info("Application started successfully")
        app.mainloop()
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        logger.error(traceback.format_exc())
        if config.SHOW_ERROR_DIALOGS:
            messagebox.showerror("Critical Error", f"Application failed to start: {e}")