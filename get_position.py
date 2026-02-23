import cv2
import uiautomator2 as u2
import matplotlib.pyplot as plt
import numpy as np

# Connect device and capture screenshot
d = u2.connect("127.0.0.1:5565")
origin_img = d.screenshot(format='opencv')

# Convert BGR to RGB for matplotlib
origin_img_rgb = cv2.cvtColor(origin_img, cv2.COLOR_BGR2RGB)
display_img = origin_img_rgb.copy()

# Store click positions
click_positions = []

# Create figure and axis
fig, ax = plt.subplots(figsize=(12, 8))
img_plot = ax.imshow(display_img)
ax.set_title('Click on image to get position - Close window when done', fontsize=14)
ax.axis('on')

def on_click(event):
    """Callback function to handle mouse clicks"""
    if event.inaxes != ax:
        return
    
    x, y = int(event.xdata), int(event.ydata)
    
    # Store position
    click_positions.append((x, y))
    
    # Draw circle at click position
    circle = plt.Circle((x, y), 15, color='lime', fill=True, alpha=0.7)
    ax.add_patch(circle)
    
    # Add text showing coordinates
    ax.text(x + 20, y - 20, f'({x}, {y})', 
            color='lime', fontsize=10, weight='bold',
            bbox=dict(boxstyle='round', facecolor='black', alpha=0.7))
    
    # Print to console
    print(f"Clicked at: ({x}, {y})")
    
    # Update display
    fig.canvas.draw()

# Connect the click event
cid = fig.canvas.mpl_connect('button_press_event', on_click)

print("Click on the image to get positions.")
print("Close the window when done.")
print("-" * 50)

plt.tight_layout()
plt.show()

# Print final positions
print("\n" + "=" * 50)
print("FINAL RESULTS")
print("=" * 50)
if click_positions:
    print(f"\nTotal clicks: {len(click_positions)}")
    print("\nAll clicked positions:")
    for i, pos in enumerate(click_positions, 1):
        print(f"  {i}. ({pos[0]}, {pos[1]})")
    
    print("\nPython list format:")
    print(f"  {click_positions}")
    
    # If 2 points clicked, show pinch example
    if len(click_positions) >= 2:
        print("\nExample pinch usage:")
        print(f"  # Pinch between points 1 and 2")
        print(f"  unity_view.pinch_in(percent=50, steps=5)")
else:
    print("\nNo positions captured.")