import os
import cv2
import math
from render_scene import render_background, draw_box, draw_person, add_sensor_noise, W, H, FPS

def main():
    os.makedirs("videos", exist_ok=True)
    out_path = "videos/demo_loading_bay.mp4"
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(out_path, fourcc, FPS, (W, H))

    frames_total = FPS * 15
    
    # We will make cartons move from left to right (OUT direction) across a line.
    # We will make a person appear between 30 and 40 seconds in the restricted zone.
    # Restricted zone config default: [[100,200],[1180,200],[1180,700],[100,700]]
    # Let's say counting line is x1: 120, y1: 420, x2: 1160, y2: 420.
    # Cartons cross from y > 420 to y < 420 (bottom to top, OUT).
    
    for i in range(frames_total):
        sec = i / FPS
        evening = False # or True if we want
        img = render_background(W, H, seed=42, evening=evening)
        
        # carton logic
        # spawn a new carton every 3 seconds, let it move from bottom to top door
        num_cartons = int(sec / 3) + 1
        for c in range(num_cartons):
            c_start_sec = c * 3
            if sec >= c_start_sec:
                progress = (sec - c_start_sec) / 5.0 # 5 seconds to cross
                if progress < 1.0:
                    x = int(W * 0.4 + (c % 3) * 100)
                    y = int(H * 0.9 - progress * H * 0.7)
                    w, h = 120, 100
                    draw_box(img, x, y, w, h, depth=0.2, seed=c)
        
        # person logic
        if 30 <= sec <= 40:
            progress = (sec - 30) / 10.0
            cx = int(W * 0.8 - progress * W * 0.6)
            feet_y = int(H * 0.6)
            draw_person(img, cx, feet_y, height=200, phase=progress*20*math.pi, seed=42)

        img = add_sensor_noise(img, seed=i)
        out.write(img)

    out.release()
    print("Video generated:", out_path)

if __name__ == "__main__":
    main()
