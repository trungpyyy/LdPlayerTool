import uiautomator2 as u2

d = u2.connect("emulator-5554")  # Connect to the device

d.long_click(65, 650, 3)  # Simulate a click at coordinates (100, 200)