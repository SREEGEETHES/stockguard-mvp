"""Procedural loading-bay renderer.

Used for two real jobs:
  1. tools/make_dataset.py  -> synthetic labelled frames for training a carton/person detector
  2. tools/generate_real_test_video.py -> the 60 s demo video that the real YOLO engine processes

Everything is drawn with OpenCV on real pixel arrays; there is no mock inference anywhere.
"""
import math
import random

import cv2
import numpy as np

W, H = 1280, 720
FPS = 25


def _noise(w, h, scale=1.0, seed=None):
    rng = np.random.default_rng(seed)
    small = rng.normal(0, 1, (max(2, int(h / scale)), max(2, int(w / scale))))
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)


def concrete_texture(w, h, shade=150, seed=0):
    base = np.full((h, w, 3), shade, np.float32)
    n = _noise(w, h, 6.0, seed) * 9.0
    n += _noise(w, h, 2.0, seed + 1) * 4.0
    base += n[..., None]
    # faint expansion joints
    img = np.clip(base, 0, 255).astype(np.uint8)
    for x in range(0, w, max(120, w // 5)):
        cv2.line(img, (x, 0), (x, h), (shade - 14, shade - 12, shade - 10), 1)
    return img


def cardboard_texture(w, h, tint=(196, 168, 132), seed=0):
    """Brown corrugated cardboard with tape and a shipping label."""
    base = np.zeros((h, w, 3), np.float32)
    base[:] = tint
    n = _noise(w, h, 3.0, seed) * 10.0 + _noise(w, h, 1.0, seed + 2) * 4.0
    base += n[..., None]
    img = np.clip(base, 0, 255).astype(np.uint8)
    # corrugation lines
    for y in range(3, h, 7):
        cv2.line(img, (0, y), (w, y), tuple(int(c * 0.93) for c in tint), 1)
    # packing tape across the middle
    if w > 40 and h > 40:
        tw = max(8, int(w * 0.14))
        tx = w // 2 - tw // 2
        tape = tuple(min(255, int(c * 1.12) + 10) for c in tint)
        cv2.rectangle(img, (tx, 0), (tx + tw, h), tape, -1)
        cv2.line(img, (tx, 0), (tx, h), tuple(int(c * 0.9) for c in tape), 1)
        cv2.line(img, (tx + tw, 0), (tx + tw, h), tuple(int(c * 0.9) for c in tape), 1)
        # shipping label
        lw, lh = int(w * 0.32), int(h * 0.26)
        lx, ly = int(w * 0.08), int(h * 0.62)
        cv2.rectangle(img, (lx, ly), (lx + lw, ly + lh), (238, 238, 234), -1)
        cv2.rectangle(img, (lx, ly), (lx + lw, ly + lh), (90, 90, 90), 1)
        for i in range(4):
            yy = ly + 3 + i * max(2, lh // 6)
            cv2.line(img, (lx + 3, yy), (lx + lw - 4, yy), (60, 60, 60), 1)
        # barcode
        bx = lx + 3
        for i in range(12):
            bw = 1 + (i % 3 == 0)
            cv2.line(img, (bx, ly + lh - 6), (bx, ly + lh - 2), (20, 20, 20), bw)
            bx += bw + 2
    # edge shading
    cv2.rectangle(img, (0, 0), (w - 1, h - 1), (90, 75, 58), 1)
    return img


def _shade(img, factor):
    return np.clip(img.astype(np.float32) * factor, 0, 255).astype(np.uint8)


def draw_box(frame, x, y, w, h, depth=0.22, tint=None, seed=0):
    """Draw a perspective cuboid carton. Returns the axis-aligned bbox (x1,y1,x2,y2)."""
    if w < 12 or h < 10:
        return None
    tint = tint or (random.randint(178, 212), random.randint(150, 180), random.randint(112, 142))
    dx = int(w * depth)
    dy = int(h * depth)
    tex = cardboard_texture(max(8, w), max(8, h), tint, seed)

    # shadow on the floor
    sh = np.zeros_like(frame)
    cv2.ellipse(sh, (x + w // 2 + dx // 2, y + h + dy // 2), (w // 2 + dx, max(4, h // 8)),
                0, 0, 360, (30, 30, 30), -1)
    frame[:] = cv2.addWeighted(frame, 1.0, sh, 0.28, 0)

    # top face
    top = np.float32([[x, y], [x + w, y], [x + w + dx, y - dy], [x + dx, y - dy]])
    dst = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    M_top = cv2.getPerspectiveTransform(dst, top)
    warped = cv2.warpPerspective(_shade(tex, 1.12), M_top, (frame.shape[1], frame.shape[0]))
    mask = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, top.astype(np.int32), 255)
    frame[mask > 0] = warped[mask > 0]

    # side face
    side = np.float32([[x + w, y], [x + w + dx, y - dy], [x + w + dx, y + h - dy], [x + w, y + h]])
    M_side = cv2.getPerspectiveTransform(dst, side)
    warped = cv2.warpPerspective(_shade(tex, 0.72), M_side, (frame.shape[1], frame.shape[0]))
    mask = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, side.astype(np.int32), 255)
    frame[mask > 0] = warped[mask > 0]

    # front face
    front = np.float32([[x, y], [x + w - 1, y], [x + w - 1, y + h - 1], [x, y + h - 1]])
    M_front = cv2.getPerspectiveTransform(dst, front)
    warped = cv2.warpPerspective(tex, M_front, (frame.shape[1], frame.shape[0]))
    mask = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, front.astype(np.int32), 255)
    frame[mask > 0] = warped[mask > 0]

    x1, y1 = x, y - dy
    x2, y2 = x + w + dx, y + h
    return (max(0, x1), max(0, y1), min(frame.shape[1] - 1, x2), min(frame.shape[0] - 1, y2))


def draw_person(frame, cx, feet_y, height, phase=0.0, vest=(240, 120, 30), seed=0):
    """Draw a walking worker with a hi-vis vest. Returns bbox."""
    hh = height
    head_r = max(5, int(hh * 0.075))
    head_y = int(feet_y - hh + head_r)
    hip_y = int(feet_y - hh * 0.47)
    shoulder_y = int(feet_y - hh * 0.78)
    body_w = int(hh * 0.20)
    skin = (150, 175, 205)
    pants = (70, 78, 92)
    shirt = (95, 105, 120)

    # legs with swing
    swing = math.sin(phase) * hh * 0.09
    cv2.line(frame, (cx - body_w // 3, hip_y), (int(cx - body_w // 2 + swing), feet_y), pants,
             max(4, int(hh * 0.075)))
    cv2.line(frame, (cx + body_w // 3, hip_y), (int(cx + body_w // 2 - swing), feet_y), pants,
             max(4, int(hh * 0.075)))
    # arms
    arm_swing = int(math.sin(phase + math.pi) * hh * 0.06)
    cv2.line(frame, (cx - body_w // 2, shoulder_y), (int(cx - body_w * 0.75), hip_y + arm_swing),
             shirt, max(3, int(hh * 0.05)))
    cv2.line(frame, (cx + body_w // 2, shoulder_y), (int(cx + body_w * 0.75), hip_y - arm_swing),
             shirt, max(3, int(hh * 0.05)))
    # torso
    cv2.rectangle(frame, (cx - body_w // 2, shoulder_y), (cx + body_w // 2, hip_y), shirt, -1)
    # vest
    vx1, vx2 = cx - body_w // 2 + 2, cx + body_w // 2 - 2
    vy1, vy2 = shoulder_y + int(hh * 0.02), hip_y - int(hh * 0.05)
    cv2.rectangle(frame, (vx1, vy1), (vx2, vy2), vest, -1)
    for fy in (0.3, 0.62):
        yy = int(vy1 + (vy2 - vy1) * fy)
        cv2.line(frame, (vx1, yy), (vx2, yy), (235, 235, 225), max(2, int(hh * 0.02)))
    # head + hard hat
    cv2.circle(frame, (cx, head_y), head_r, skin, -1)
    cv2.ellipse(frame, (cx, head_y - head_r // 3), (int(head_r * 1.15), int(head_r * 0.8)),
                0, 0, 360, (40, 60, 120), -1)
    # face shadow
    cv2.circle(frame, (cx + head_r // 3, head_y), max(1, head_r // 2), (135, 160, 190), -1)
    x1 = cx - body_w
    y1 = head_y - head_r
    x2 = cx + body_w
    y2 = feet_y
    return (max(0, x1), max(0, y1), min(frame.shape[1] - 1, x2), min(frame.shape[0] - 1, y2))


def render_background(w=W, h=H, seed=1, evening=False):
    rng = random.Random(seed)
    shade = 118 if evening else 156
    img = concrete_texture(w, h, shade, seed)
    # back wall
    horizon = int(h * 0.27)
    wall_shade = 104 if evening else 138
    wall = concrete_texture(w, horizon + 20, wall_shade, seed + 5)
    img[0:horizon, :] = wall[0:horizon, :]
    cv2.line(img, (0, horizon), (w, horizon), (70, 70, 70), 3)
    # wall panels
    for x in range(0, w, 180):
        cv2.line(img, (x, 0), (x, horizon), (shade - 40, shade - 40, shade - 40), 1)
    # loading door on the right
    dx1, dx2 = int(w * 0.72), int(w * 0.97)
    dy1 = int(h * 0.02)
    cv2.rectangle(img, (dx1, dy1), (dx2, horizon), (44, 48, 56), -1)
    cv2.rectangle(img, (dx1 + 12, dy1 + 12), (dx2 - 12, horizon - 6), (28, 32, 40), -1)
    for y in range(dy1 + 20, horizon - 10, 18):
        cv2.line(img, (dx1 + 12, y), (dx2 - 12, y), (55, 60, 70), 2)
    # truck bed hint through the door
    cv2.rectangle(img, (dx1 + 18, int(h * 0.16)), (dx2 - 18, horizon - 12), (60, 62, 66), -1)
    # floor perspective lines
    for i in range(-6, 14):
        x_top = int(w * 0.5 + i * 40)
        x_bot = int(w * 0.5 + i * 150)
        cv2.line(img, (x_top, horizon), (x_bot, h), (shade - 22, shade - 20, shade - 18), 1)
    # yellow safety line on the floor (visual, not the counting line)
    cv2.line(img, (60, int(h * 0.86)), (w - 60, int(h * 0.86)), (30, 150, 190), 4)
    # pallets at the left
    for i in range(2):
        px = 40 + i * 150
        py = int(h * 0.30)
        cv2.rectangle(img, (px, py), (px + 120, py + 70), (110, 96, 74), -1)
        cv2.rectangle(img, (px, py), (px + 120, py + 70), (80, 68, 50), 2)
        for k in range(3):
            cv2.line(img, (px, py + 18 + k * 18), (px + 120, py + 18 + k * 18), (88, 76, 58), 3)
    # vignette / lighting
    if evening:
        overlay = np.zeros_like(img)
        cv2.circle(overlay, (int(w * 0.45), int(h * 0.25)), int(w * 0.6), (60, 58, 52), -1)
        img = cv2.addWeighted(img, 0.72, overlay, 0.28, 0)
    yy, xx = np.mgrid[0:h, 0:w]
    vig = 1.0 - 0.35 * (((xx - w / 2) ** 2 / (w / 2) ** 2 + (yy - h / 2) ** 2 / (h / 2) ** 2) ** 1.2)
    img = np.clip(img.astype(np.float32) * vig[..., None], 0, 255).astype(np.uint8)
    return img


def add_sensor_noise(img, seed=0, amount=4.0):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amount, img.shape[:2])[..., None]
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8)
