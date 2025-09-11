import subprocess, hashlib

def get_hwid():
    try:
        # Lấy BIOS UUID (ổn định hơn so với IP)
        cmd = "wmic csproduct get uuid"
        uuid = subprocess.check_output(cmd, shell=True).decode().split("\n")[1].strip()
        return hashlib.sha256(uuid.encode()).hexdigest()
    except Exception:
        return None

hwid = get_hwid()
print("HWID:", hwid)
