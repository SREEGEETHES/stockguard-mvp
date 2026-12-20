"""Generate a synthetic labelled dataset (carton=0, person=1) for training the
fallback detector. Run: python tools/make_dataset.py [n_train] [n_val]
"""
import os
import random
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.render_scene import W, H, add_sensor_noise, draw_box, draw_person, render_background

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "synthetic")


def one_scene(seed, split):
    rng = random.Random(seed)
    w, h = 960, 540
    evening = rng.random() < 0.3
    img = render_background(w, h, seed, evening=evening)
    labels = []

    # cartons on the floor, further ones smaller/higher
    n_boxes = rng.randint(1, 6)
    placed = []
    for i in range(n_boxes):
        for _try in range(12):
            bw = int(rng.uniform(0.055, 0.13) * w)
            bh = int(bw * rng.uniform(0.7, 1.15))
            x = rng.randint(int(0.05 * w), int(0.88 * w - bw))
            y = rng.randint(int(0.36 * h), int(0.94 * h - bh))
            if all(abs(x - px) > bw * 0.7 or abs(y - py) > bh * 0.7 for px, py, pw, ph in placed):
                break
        placed.append((x, y, bw, bh))
        bb = draw_box(img, x, y, bw, bh, depth=rng.uniform(0.15, 0.3), seed=seed * 100 + i)
        if bb:
            x1, y1, x2, y2 = bb
            labels.append((0, (x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h))

    # people
    for i in range(rng.randint(0, 2)):
        ph = int(rng.uniform(0.28, 0.5) * h)
        cx = rng.randint(int(0.1 * w), int(0.9 * w))
        feet = rng.randint(int(0.55 * h), int(0.97 * h))
        bb = draw_person(img, cx, feet, ph, phase=rng.uniform(0, 6.28),
                         vest=rng.choice([(240, 120, 30), (40, 200, 240), (30, 220, 60)]), seed=seed)
        if bb:
            x1, y1, x2, y2 = bb
            labels.append((1, (x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h))

    img = add_sensor_noise(img, seed, 3.5)
    if rng.random() < 0.5:
        img = cv2.GaussianBlur(img, (3, 3), 0)
    d = os.path.join(ROOT, "images", split)
    l = os.path.join(ROOT, "labels", split)
    os.makedirs(d, exist_ok=True)
    os.makedirs(l, exist_ok=True)
    name = f"{seed:06d}"
    cv2.imwrite(os.path.join(d, name + ".jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    with open(os.path.join(l, name + ".txt"), "w") as f:
        for cls, cx, cy, bw, bh in labels:
            f.write(f"{cls} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}\n")


def main():
    n_train = int(sys.argv[1]) if len(sys.argv) > 1 else 420
    n_val = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    for i in range(n_train):
        one_scene(100000 + i, "train")
    for i in range(n_val):
        one_scene(200000 + i, "val")
    with open(os.path.join(ROOT, "data.yaml"), "w") as f:
        f.write(f"path: {ROOT}\ntrain: images/train\nval: images/val\nnames:\n  0: carton\n  1: person\n")
    print(f"dataset ready: {n_train} train / {n_val} val at {ROOT}")


if __name__ == "__main__":
    main()
