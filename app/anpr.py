import cv2
import re
import numpy as np
from rapidocr_onnxruntime import RapidOCR

_ocr = None

def get_ocr_engine():
    global _ocr
    if _ocr is None:
        _ocr = RapidOCR()
    return _ocr

def extract_plate(frame, bbox):
    # bbox: [x1, y1, x2, y2]
    x1, y1, x2, y2 = map(int, bbox)
    # Ensure within frame bounds
    h, w = frame.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    
    crop = frame[y1:y2, x1:x2]
    if crop.size == 0:
        return None
        
    ocr = get_ocr_engine()
    result, _ = ocr(crop)
    if result:
        # result is list of [box, text, confidence]
        # concatenate all text
        text = "".join([res[1] for res in result])
        return normalize_plate(text)
    return None

def normalize_plate(text):
    # Remove non-alphanumeric
    clean = re.sub(r'[^A-Z0-9]', '', text.upper())
    # Basic Indian plate validation: e.g., KA01AB1234 -> 2 letters, 2 digits, 1-2 letters, 4 digits
    # Just returning the cleaned alphanumeric if it's reasonably long
    if len(clean) >= 6:
        return clean
    return None
