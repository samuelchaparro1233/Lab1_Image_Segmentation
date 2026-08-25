import os
import numpy as np
import cv2

def create_pcb_image(width=400, height=300):
    """Generates a synthetic PCB image with green substrate, copper traces, and components."""
    # Substrate green background
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = [34, 110, 42]  # Dark green PCB
    
    # Draw copper traces (gold/copper color)
    copper_color = (40, 160, 220)  # BGR
    cv2.line(img, (20, 50), (380, 50), copper_color, 4)
    cv2.line(img, (50, 20), (50, 280), copper_color, 4)
    cv2.line(img, (150, 100), (300, 100), copper_color, 3)
    cv2.line(img, (300, 100), (300, 250), copper_color, 3)
    cv2.line(img, (100, 200), (250, 200), copper_color, 4)

    # Solder pads (bright silver/gold)
    for x in range(40, 380, 30):
        cv2.circle(img, (x, 50), 6, (180, 210, 230), -1)
        cv2.circle(img, (50, x if x < 280 else 250), 6, (180, 210, 230), -1)

    # IC Chip (Black body with silver pins)
    cv2.rectangle(img, (120, 120), (240, 180), (30, 30, 30), -1)
    # Pins
    for px in range(130, 230, 15):
        cv2.rectangle(img, (px, 110), (px+6, 120), (200, 200, 200), -1)
        cv2.rectangle(img, (px, 180), (px+6, 190), (200, 200, 200), -1)
    
    # Capacitors / Resistors (blue and yellow)
    cv2.rectangle(img, (270, 140), (330, 170), (180, 80, 20), -1)
    cv2.rectangle(img, (80, 220), (130, 250), (20, 180, 220), -1)

    # Add subtle Gaussian noise for realistic texture
    noise = np.random.normal(0, 5, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img

def create_metal_gear_image(width=400, height=300):
    """Generates a synthetic metallic gear with defect on a dark industrial background."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = [40, 40, 45]  # Dark background
    
    cx, cy = width // 2, height // 2
    outer_r = 100
    inner_r = 40
    num_teeth = 12

    # Draw gear body (metallic gray)
    gear_mask = np.zeros((height, width), dtype=np.uint8)
    cv2.circle(gear_mask, (cx, cy), outer_r - 10, 255, -1)

    # Gear teeth
    for i in range(num_teeth):
        angle = i * (2 * np.pi / num_teeth)
        tx = int(cx + (outer_r + 5) * np.cos(angle))
        ty = int(cy + (outer_r + 5) * np.sin(angle))
        cv2.circle(gear_mask, (tx, ty), 16, 255, -1)

    # Central hole
    cv2.circle(gear_mask, (cx, cy), inner_r, 0, -1)

    # Apply gear mask to image with metallic gradient
    Y, X = np.ogrid[:height, :width]
    dist = np.sqrt((X - cx)**2 + (Y - cy)**2)
    metallic_shade = (180 + 40 * np.sin(dist / 10)).astype(np.uint8)

    for c in range(3):
        img[:, :, c] = np.where(gear_mask > 0, metallic_shade, img[:, :, c])

    # Surface defect / Scratch (bright red/orange defect mark)
    cv2.line(img, (cx - 30, cy - 30), (cx + 10, cy + 20), (30, 30, 220), 3)

    # Noise
    noise = np.random.normal(0, 4, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img

def create_industrial_sorting_image(width=400, height=300):
    """Generates an industrial conveyor belt with distinct objects."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = [70, 70, 70]  # Conveyor belt steel gray

    # Belt lines
    for y in range(0, height, 25):
        cv2.line(img, (0, y), (width, y), (55, 55, 55), 2)

    # Object 1: Red cylindrical part
    cv2.circle(img, (90, 100), 35, (30, 30, 220), -1)
    cv2.circle(img, (90, 100), 15, (50, 50, 250), -1)

    # Object 2: Blue square block
    cv2.rectangle(img, (180, 140), (250, 210), (220, 120, 20), -1)

    # Object 3: Yellow triangular component
    pts = np.array([[310, 80], [270, 160], [350, 160]], np.int32)
    cv2.fillPoly(img, [pts], (20, 220, 220))

    # Object 4: Green metallic washer
    cv2.circle(img, (140, 230), 30, (40, 200, 80), -1)
    cv2.circle(img, (140, 230), 12, (70, 70, 70), -1)

    # Object 5: Small purple pin
    cv2.circle(img, (330, 230), 20, (200, 40, 180), -1)

    # Noise
    noise = np.random.normal(0, 3, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img

def create_wafer_surface_image(width=400, height=300):
    """Generates a semiconductor wafer surface grid."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    
    # Base silicon substrate (bluish gray)
    img[:, :] = [140, 110, 80]

    # Grid pattern (die layout)
    grid_size = 50
    for x in range(0, width, grid_size):
        cv2.line(img, (x, 0), (x, height), (200, 170, 130), 2)
    for y in range(0, height, grid_size):
        cv2.line(img, (0, y), (width, y), (200, 170, 130), 2)

    # Micro-features inside dies
    for x in range(0, width, grid_size):
        for y in range(0, height, grid_size):
            if (x // grid_size + y // grid_size) % 2 == 0:
                cv2.rectangle(img, (x+10, y+10), (x+40, y+40), (80, 50, 160), -1)
            else:
                cv2.circle(img, (x+25, y+25), 14, (50, 160, 90), -1)

    # Defect region (oxide contaminant spot)
    cv2.ellipse(img, (260, 130), (45, 25), 30, 0, 360, (220, 220, 240), -1)

    # Noise
    noise = np.random.normal(0, 5, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img

def main():
    out_dir = os.path.join(os.path.dirname(__file__), "images")
    os.makedirs(out_dir, exist_ok=True)

    generators = {
        "pcb_inspection.png": create_pcb_image,
        "metal_gear.png": create_metal_gear_image,
        "industrial_sorting.png": create_industrial_sorting_image,
        "wafer_surface.png": create_wafer_surface_image,
    }

    print("Generating benchmark dataset for mechatronics visual inspection...")
    for filename, func in generators.items():
        filepath = os.path.join(out_dir, filename)
        img = func()
        cv2.imwrite(filepath, img)
        print(f"Saved: {filepath} ({img.shape[1]}x{img.shape[0]} px)")

if __name__ == "__main__":
    main()
