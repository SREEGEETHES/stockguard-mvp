import cv2
from ultralytics import YOLO
import sys

cap = cv2.VideoCapture("videos/demo_loading_bay.mp4")
model = YOLO("yolov8n.pt")
ok, frame = cap.read()
if ok:
    res = model(frame)
    for box in res[0].boxes:
        print("Detected cls:", int(box.cls.item()), res[0].names[int(box.cls.item())])
