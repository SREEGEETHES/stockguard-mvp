import os
import cv2
import yaml
from ultralytics import YOLO
import sys
sys.path.append('tools')
from render_scene import render_background, draw_box, draw_person, W, H

os.makedirs('dataset/images/train', exist_ok=True)
os.makedirs('dataset/labels/train', exist_ok=True)

# Generate 50 frames
for i in range(50):
    img = render_background(W, H, seed=i)
    labels = []
    # carton
    bx, by, bw, bh = int(W*0.3), int(H*0.7), 120, 100
    bbox = draw_box(img, bx, by, bw, bh, seed=i)
    if bbox:
        x1, y1, x2, y2 = bbox
        cx, cy, nw, nh = (x1+x2)/2/W, (y1+y2)/2/H, (x2-x1)/W, (y2-y1)/H
        labels.append(f"0 {cx} {cy} {nw} {nh}")
    
    # person
    px, py = int(W*0.7), int(H*0.6)
    pbox = draw_person(img, px, py, height=200, seed=i)
    if pbox:
        x1, y1, x2, y2 = pbox
        cx, cy, nw, nh = (x1+x2)/2/W, (y1+y2)/2/H, (x2-x1)/W, (y2-y1)/H
        labels.append(f"1 {cx} {cy} {nw} {nh}")
        
    cv2.imwrite(f'dataset/images/train/{i}.jpg', img)
    with open(f'dataset/labels/train/{i}.txt', 'w') as f:
        f.write('\n'.join(labels))

data = {
    'path': os.path.abspath('dataset'),
    'train': 'images/train',
    'val': 'images/train',
    'names': {0: 'carton', 1: 'person'}
}
with open('dataset/data.yaml', 'w') as f:
    yaml.dump(data, f)

model = YOLO('yolov8n.yaml') # new from scratch
model.train(data='dataset/data.yaml', epochs=3, imgsz=640, device='cpu')
model.export(format='pt')
