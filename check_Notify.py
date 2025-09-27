import subprocess

def has_notification(device_id: str, package: str) -> bool:
    # Chạy adb dumpsys notification
    result = subprocess.run(
        ["adb", "-s", device_id, "shell", "dumpsys", "notification"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    # Kiểm tra trong output có NotificationRecord của package không
    for line in result.stdout.splitlines():
        if "NotificationRecord" in line and f"pkg={package}" in line:
            return True
    return False

# Ví dụ sử dụng
if __name__ == "__main__":
    device_id = "emulator-5554"
    package = "com.rok.gp.vn"
    if has_notification(device_id, package):
        print(f"{package} has active notifications.")
    else:
        print(f"{package} has no active notifications.")
