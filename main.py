import logging
import traceback
import os
from datetime import datetime, timedelta
from tkinter import messagebox
import config
import glob

# ---------------- LOGGING SETUP ------------------
def cleanup_old_logs(log_directory, days_to_keep=2):
    """Remove log files older than specified days"""
    try:
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        log_pattern = os.path.join(log_directory, f'{config.LOG_FILENAME_PREFIX}_*.log')
        
        for log_file in glob.glob(log_pattern):
            try:
                # Extract date from filename (format: prefix_YYYYMMDD_HHMMSS.log)
                filename = os.path.basename(log_file)
                date_str = filename.split('_')[1]  # Get YYYYMMDD part
                file_date = datetime.strptime(date_str, '%Y%m%d')
                
                if file_date < cutoff_date:
                    os.remove(log_file)
                    print(f"Deleted old log file: {log_file}")
            except (ValueError, IndexError, OSError) as e:
                print(f"Error processing log file {log_file}: {e}")
    except Exception as e:
        print(f"Error during log cleanup: {e}")

def get_daily_log_filename(log_directory, prefix):
    """Get log filename for current day"""
    today = datetime.now().strftime("%Y%m%d")
    return os.path.join(log_directory, f'{prefix}_{today}.log')

def setup_logging():
    """Setup logging configuration with file and console output"""
    # Check if logging is disabled
    if config.LOG_LEVEL.upper() == "OFF":
        logging.disable(logging.CRITICAL)
        return logging.getLogger(__name__)
    
    # Create logs directory if it doesn't exist
    if not os.path.exists(config.LOG_DIRECTORY):
        os.makedirs(config.LOG_DIRECTORY)
    
    # Clean up old log files (keep logs from last 2 days)
    cleanup_old_logs(config.LOG_DIRECTORY, days_to_keep=2)
    
    # Generate log filename for current day
    log_filename = get_daily_log_filename(config.LOG_DIRECTORY, config.LOG_FILENAME_PREFIX)
    
    # Convert string log level to logging constant
    log_level = getattr(logging, config.LOG_LEVEL.upper(), logging.INFO)
    
    # Clear any existing handlers
    root_logger = logging.getLogger()
    if root_logger.handlers:
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
    
    # Configure logging
    logging.basicConfig(
        level=log_level,
        format=config.LOG_FORMAT,
        handlers=[
            logging.FileHandler(log_filename, encoding='utf-8', mode='a'),
            logging.StreamHandler()
        ]
    )
    
    logger = logging.getLogger(__name__)
    logger.info(f"Log file: {log_filename}")
    return logger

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
        from app import App
        app = App()
        logger.info("Application started successfully")
        app.mainloop()
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        logger.error(traceback.format_exc())
        if config.SHOW_ERROR_DIALOGS:
            messagebox.showerror("Critical Error", f"Application failed to start: {e}")