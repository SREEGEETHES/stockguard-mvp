# StockGuard: AI Dispatch Counter & Theft Alert

*A one-week build plan using YOLO + your existing CCTV cameras*

## 1. Is it possible? Which product is the best one to build?

Yes, it is possible. The technology (YOLO detection + tracking + line counting) is mature, open source, and runs on one GPU PC. The risk is not the AI. The risk is trying to build too much in one week.

From the ideas in your earlier chat (production counter, warehouse in/out, after-hours alerts, ERP sync, multi-factory SaaS), the best one to build in a week is:

**StockGuard = Dispatch Gate Counter + After-Hours Theft Alert + Daily Reconciliation Report**

Why this one wins:

- **Biggest pain, clearest money value.** Theft mostly happens at the loading bay and gate. Counting cartons that leave and comparing with the dispatch invoice catches it directly.
- **One camera is enough for the MVP.** No need for 16 cameras, ERP integration or multi-tenant cloud on day one.
- **Easy to prove.** Every evening the owner sees: “Invoices say 400 cartons left, camera counted 408.” That single number sells the product.
- **Easy to demo to other factories.** You show a real report from a real plant.

What we deliberately **leave out of the 1-week version**: ERP/Tally sync, multi-camera dashboards, billing/subscriptions, mobile app, production-line counter. These are Version 2.

## 2. What the MVP does (scope)

1. Reads the live RTSP stream from one existing IP camera at the loading bay / dispatch gate.
2. Detects and tracks cartons (or sacks) and people using YOLO.
3. Counts cartons crossing a virtual line in the OUT direction (and IN direction for returns).
4. Lets the admin enter dispatch quantity per truck (gate pass / invoice) in a simple web page.
5. Compares camera count vs. invoice count per truck. Flags mismatch.
6. After-hours rule: any person or carton movement in the loading zone between set hours sends a Telegram alert with a short video clip.
7. Shows everything in an admin web dashboard and sends a daily summary.

## 3. The architecture (visual)

Paste this Mermaid code into https://mermaid.live to get an image (see Section 9 for how).

```mermaid
flowchart LR
  CAM[Existing IP CCTV Camera\nRTSP stream] --> BOX[Edge PC with GPU\nat factory]
  subgraph BOX_SG[Edge PC]
    DET[YOLO detect\ncartons + people] --> TRK[ByteTrack\nunique IDs]
    TRK --> RULES[Rule engine\nline count + after-hours]
    RULES --> CLIP[10 sec clip saver]
  end
  BOX --> API[FastAPI backend]
  API --> DB[(PostgreSQL / SQLite)]
  API --> TG[Telegram or WhatsApp alert]
  API --> WEB[Admin dashboard\nReact / Streamlit]
  GATE[Security guard enters\ntruck + invoice qty] --> WEB
  WEB --> REPORT[Daily reconciliation report]
```

## 4. The end-to-end workflow (visual)

```mermaid
sequenceDiagram
  participant G as Guard / Admin
  participant W as Web Dashboard
  participant E as Edge AI (YOLO)
  participant O as Owner Phone
  G->>W: Create dispatch: Truck KA01AB1234, invoice qty 400
  W->>E: Start counting session for this truck
  E->>E: Detect + track cartons crossing OUT line
  E->>W: Live count 100... 250... 408
  G->>W: Close dispatch
  W->>W: Compare 408 vs 400
  W->>O: Alert: 8 extra cartons, clip attached
  Note over E,O: Separate rule: movement after 9 PM triggers instant Telegram alert
```

## 5. Tech stack (kept minimal for 1 week)

| Layer | Choice | Why |
| --- | --- | --- |
| Detection | Ultralytics YOLO (YOLOv8n/s or newer) | Fast to train, great docs |
| Tracking + counting | Ultralytics built-in tracker (ByteTrack) + ObjectCounter | Already solves line counting |
| Video | OpenCV reading RTSP | Simple |
| Backend | FastAPI + SQLite (upgrade to PostgreSQL later) | Zero setup |
| Dashboard | Streamlit for week 1 (or Next.js if you are comfortable) | Streamlit gives a working admin page in hours |
| Alerts | Telegram Bot API | Free, no approval wait. WhatsApp Business API needs approval, so do it in V2 |
| Hardware | PC with NVIDIA GPU (RTX 3060 or better) or Jetson Orin Nano | Runs 1 to 4 streams |
| Remote access | Tailscale | Update and fix the box without visiting |

## 6. Build order: every stage is in scope

Use Claude or another AI coding assistant for every coding step. All stages below belong to one project and all of them must be built, in this order: finish one, run its check, and move straight on to the next until the whole list is done. There is no calendar and no time limit per stage. Paste a stage’s goal and ask for the full code, then run and fix errors by pasting them back.

```mermaid
flowchart LR
  A[Footage and labels] --> B[Train model] --> C[Counting engine] --> D[Rules, alerts, clips] --> E[Backend and database] --> F[Dashboard] --> G[Install and test on site]
```

**Data.** Record 1 to 2 hours of footage from the real camera angle (day and evening). Extract about 300 frames (`ffmpeg -i video.mp4 -vf fps=1 frames/%04d.jpg`). Label cartons and people in Roboflow (free tier) or CVAT. Classes: `carton`, `person`, `forklift`.

**Train.** Fine-tune a pretrained YOLO model (Google Colab free GPU is fine). Target: carton detection above 95% on your own footage. Export to TensorRT or ONNX later for speed.

**Counting.** Script that opens the RTSP stream, runs detection + tracking, and counts line crossings in two directions. Draw the line where cartons pass the truck door. Test on the recorded video first, then live.

**Alerts.** Add the after-hours rule (time window plus zone). Keep a rolling 5-second buffer so the saved clip contains 5 seconds before and after the event. Send clip + text through Telegram bot.

**Backend.** FastAPI with tables: `dispatches` (truck no, invoice qty, start, end), `counts` (timestamp, direction, track id), `alerts` (type, time, clip path). Endpoint to start and close a dispatch session.

**Dashboard.** Pages described in Section 8. Daily report as a PDF or Telegram message at 9 PM.

**Install and test on site.** Follow Section 7. Run a controlled test: have staff move a known number of cartons, such as 50, and compare. Fix the worst failure case only. Do not add new features.

**Reality check:** a working demo is realistic once all the stages above are done. A 98% accurate, dust-proof, night-proof system usually needs 2 to 4 more weeks of tuning on real data. Treat the first release as “pilot running,” not “finished product.”

## 7. How to install it in the factory

### Hardware you need

- 1 existing IP camera with RTSP support (check the camera brand’s RTSP URL format; most Hikvision, Dahua, CP Plus support it)
- 1 edge PC with NVIDIA GPU (or Jetson Orin Nano), UPS backup, LAN cable
- Network switch (if cameras and PC are not on the same network)
- Optional: a better-placed overhead camera at the loading door (about Rs 3,000 to 6,000) if the existing angle is poor

### Step-by-step installation

1. **Pick the spot.** The camera must see the truck door or the gate line where cartons cross. Best is top-down or a high front angle so a worker’s body does not hide cartons.
2. **Check lighting.** The loading area needs steady light at night. Add one LED floodlight if the footage is dark.
3. **Get the RTSP URL.** Example format: `rtsp://username:password@192.168.1.64:554/Streaming/Channels/101`. Test it in VLC first.
4. **Connect the edge PC** to the same LAN as the camera/NVR. Give it a fixed IP.
5. **Install software.** Python, CUDA drivers, then `pip install ultralytics opencv-python fastapi streamlit`. Better: package everything in Docker so reinstalling takes minutes.
6. **Draw the counting line and zones** on a camera snapshot (the dashboard has a Zone Setup page for this).
7. **Set shift and after-hours timings** and enter Telegram chat IDs of owner and security head.
8. **Calibration test.** Move 50 known cartons. Check the count. Adjust the line position, confidence threshold, and tracker settings until the error is small.
9. **Install Tailscale** for remote support.
10. **Train the guards.** One 15-minute session: enter the truck number and invoice quantity before loading, press Close when the truck leaves.

### How the factory looks after installation (visual)

```mermaid
flowchart TB
  subgraph FACTORY[Detergent Factory]
    L[Packing line] --> W[Finished goods warehouse]
    W --> D[Loading bay with CCTV camera + counting line]
    D --> T[Dispatch truck]
  end
  D -. RTSP video .-> E[Edge AI box in security room]
  E -. internet .-> C[Owner phone + admin dashboard]
```

### Image prompt for AI image generators

Paste this into Midjourney, DALL-E, Ideogram, Gemini or Claude-compatible image tools:

> Realistic wide-angle photo of a modern Indian detergent factory loading bay at dusk. Workers in safety vests loading stacked corrugated carton boxes of detergent powder onto a parked truck. A ceiling-mounted CCTV camera overlooks the dock. Over the image, a glowing semi-transparent blue AI overlay: a bright green virtual tripwire line across the truck doorway, bounding boxes around each carton labeled “carton 0.96”, tracking ID numbers floating above, and a person highlighted in a yellow box. A small floating heads-up counter in the top-right corner reads “OUT: 387 / Invoice: 400”. In the background, a compact edge AI box with green LED lights on a shelf in the security room. Cinematic lighting, high detail, clean industrial look, 16:9.

Second prompt for the admin screen mockup:

> Clean modern web dashboard UI mockup for a factory theft-prevention system called StockGuard, light theme, blue and white. Left sidebar with Dashboard, Live Camera, Dispatches, Alerts, Reports, Settings. Main area: four stat cards (Cartons Dispatched Today, Invoice Qty, Mismatch, Alerts), a live camera feed with a green counting line and bounding boxes, a table of trucks with a red “Mismatch +8” badge, and a list of alerts with video thumbnails. Flat design, high fidelity UI screenshot, 16:9.

## 8. The admin page: what the owner and admin can see

Wireframe (also usable as a design brief for your AI coding assistant):

```
+------------------------------------------------------------------+
| StockGuard                          Factory: ABC Detergents  [Admin]|
+----------+-------------------------------------------------------+
| Dashboard|  TODAY                                                |
| Live Cam |  [Dispatched: 1,240] [Invoice: 1,232] [Mismatch: +8]  |
| Dispatch |  [Alerts today: 2]    [Camera status: ONLINE]         |
| Alerts   |-------------------------------------------------------|
| Reports  |  LIVE CAMERA (loading bay)        | RECENT ALERTS      |
| Settings |  [video with line + boxes]        | 9:42 PM person in  |
|          |  OUT count: 387  IN count: 3      |  loading bay  [clip]|
|          |                                   | 2:15 PM mismatch   |
|          |                                   |  truck KA01.. +8   |
+----------+-------------------------------------------------------+
```

**Pages and what each shows:**

- **Dashboard.** Today’s cartons counted out, invoice total, mismatch, alerts, camera online/offline, and a 7-day trend chart of mismatches.
- **Live Camera.** Live view with the counting line and boxes drawn on top, current IN/OUT counters.
- **Dispatches.** A table: truck number, invoice qty, camera count, difference, status (Matched, Short, Excess), time. Button to start/close a dispatch (used by the guard). Click a row to see the video clips of that loading.
- **Alerts.** List of after-hours and mismatch alerts with time, type, video clip, and a “Mark reviewed / false alarm” button. False-alarm marks become training data to improve the model.
- **Reports.** Daily and weekly reconciliation: produced vs. dispatched vs. stock (optional entry for production), downloadable as PDF or Excel.
- **Settings (Zone Setup).** Draw or move the counting line and restricted zone on a camera snapshot, set after-hours timings, manage Telegram recipients, set user roles (Owner, Admin, Guard).

**Roles:** Guard sees only the Dispatch page. Admin sees everything. Owner gets summary reports and alerts on phone.

## 9. How to convert the diagram code into images

All diagrams above are written in Mermaid. Three easy ways:

1. **Mermaid Live Editor (easiest).** Open https://mermaid.live, delete the sample, paste the code (without the three backticks), then click **Actions > PNG** or **SVG** to download.
2. **Command line.** Save the code in `diagram.mmd`, then run `npx @mermaid-js/mermaid-cli -i diagram.mmd -o diagram.png`.
3. **In Notion, GitHub, or Obsidian.** They render Mermaid blocks automatically; take a screenshot.

For the **photo-style factory image**, use the prompts in Section 7 in an AI image generator. Diagrams cannot show a realistic factory, so use the prompt for that.

## 10. Starter code skeleton (give this to your AI coding assistant)

```python
from ultralytics import YOLO, solutions
import cv2

model_path = "stockguard_cartons.pt"        # your trained model
rtsp = "rtsp://user:pass@192.168.1.64:554/Streaming/Channels/101"
cap = cv2.VideoCapture(rtsp)
w, h, fps = (int(cap.get(x)) for x in (cv2.CAP_PROP_FRAME_WIDTH,
             cv2.CAP_PROP_FRAME_HEIGHT, cv2.CAP_PROP_FPS))

line = [(100, 400), (w - 100, 400)]         # counting line
counter = solutions.ObjectCounter(show=False, region=line,
                                  model=model_path, classes=[0])

while cap.isOpened():
    ok, frame = cap.read()
    if not ok:
        break
    result = counter(frame)
    out_count = result.classwise_count.get("carton", {}).get("OUT", 0)
    # TODO: send out_count to FastAPI, check after-hours rule, save clip
```

Check the current Ultralytics object counting guide, since the API names change between versions.

## 11. Prompts to use with AI during the week

- “Write a FastAPI app with SQLite tables dispatches, counts, alerts, and endpoints to start and close a dispatch session. Include Pydantic models.”
- “Write a Streamlit admin dashboard with pages: Dashboard, Dispatches, Alerts, Settings. Read from this FastAPI backend.”
- “Add a rolling 10-second video buffer to this OpenCV loop and save an MP4 clip when an alert fires, then send it through a Telegram bot.”
- “Dockerize this project with a GPU-enabled Dockerfile and docker-compose.”

## 12. Risks and how to handle them

| Risk | Fix |
| --- | --- |
| Cartons stacked or hidden by workers, so the count is wrong | Overhead camera angle, count at a narrow door, add a second camera in V2 |
| Night or dust lowers accuracy | Collect night frames, add lighting, retrain |
| Staff push back (“we are being watched”) | Brief the team, focus on stock accuracy, follow privacy and labor rules, post notice signs |
| Guard forgets to enter the invoice | Make the form two fields only; alert if cartons move with no open dispatch |
| Camera or network goes down | Camera-offline alert; edge box keeps counting locally |

## 13. After week 1: Version 2 and business

1. Add production line counter and warehouse in/out cameras.
2. Tally or Zoho integration.
3. WhatsApp alerts via Business API.
4. Multi-factory cloud dashboard and subscriptions.
5. Pricing idea from your earlier plan: Rs 45,000 to 85,000 one-time setup plus Rs 5,000 to 15,000 per month. Validate this with 3 to 5 factory owners before fixing prices.
6. Competitors exist (Mikshi AI, Wobot, Staqu). Your edge is a very specific product for small factories, quick setup, and a proven case study from your own plant.

## 14. Your next 3 actions today

1. Check that your factory camera gives an RTSP stream (test in VLC).
2. Record 1 to 2 hours of loading bay footage.
3. Tell your AI assistant: “Start the StockGuard build” and follow Section 6.

# PART 2: Demo-first plan and agent build spec

*Everything in Part 1 still applies, but this part overrides the scope: build only what the demo needs.*

## 15. Reality check: what the demo must show

Part 1 describes more than a demo needs, so we cut it down to the smallest thing that still looks and behaves like a real product in a demo.

**The 4 things the demo must show (nothing else matters):**

1. **Live counting on video.** The loading bay video plays in the browser with boxes, tracking IDs and a green counting line. The OUT counter goes up as cartons cross the line.
2. **Dispatch vs camera.** A guard types a truck number and invoice quantity, loading happens, the guard clicks Close, and the system shows Matched, Short or Excess with the exact difference.
3. **After-hours theft alert.** A person appears in the loading zone at night and a Telegram message with a 10-second video clip reaches your phone within seconds.
4. **One clean admin dashboard** with 4 pages: Dashboard, Dispatches, Alerts, Settings.

**Cut from the 1-week version (Version 2):** login and roles, PDF/Excel reports, drawing the line with the mouse, Docker, Tailscale, charts, multiple cameras, WhatsApp, Tally/ERP sync, TensorRT, mobile layout.

**Safe-demo trick:** run the demo on a recorded video of your real loading bay (looping) instead of a live camera. A live RTSP camera is a stretch goal. The Settings page has a Demo clock so you can pretend it is 10 PM and trigger the after-hours alert on command.

### What you do yourself

| Human task | Needed before | Done when |
| --- | --- | --- |
| Record 20 to 30 minutes of loading bay video from the CCTV angle (a phone at the same angle also works), plus one evening clip | Model training | Files saved in the videos folder |
| Create Telegram bot, Roboflow and Google Colab accounts | Training and alerts | Bot token and chat id noted down |
| Label 150 to 200 frames (carton, person) and export in YOLO format | Training | Dataset downloaded |
| Train the model in Colab with the agent’s notebook and copy cartons.pt into the models folder | Counting engine (M1) | Model finds cartons on a test clip (mAP50 around 0.85 or better is a good guide) |
| Count the cartons in a 2-minute test clip by hand | Counting check (M2) | One number given to the agent |
| Compare each page with the UI spec | Dashboard check (M5) | List of differences sent to the agent |
| Test Telegram on your phone | Clips and Telegram check (M6) | Clip arrives within 15 seconds |
| Rehearse the demo twice and record a backup screen recording | The demo | Demo script (Section 27) runs clean twice |

**Priority rule:** if something cannot be finished, drop the lowest-value item and keep this order of importance: counting, then dispatch compare, then Telegram alert, then dashboard polish.

## 16. Checklist: what you must have ready (human tasks)

- **Computer:** Windows 10/11 or Ubuntu 22.04. NVIDIA GPU with 4 GB or more VRAM is recommended (RTX 3050 or better). Without a GPU the demo still runs on CPU with the nano model at about 5 to 8 frames per second, which is fine for a looping demo video.
- **Footage:** loading bay video from the real camera angle, day and evening. This is the most important input. Bad footage means a bad demo.
- **Accounts:** Telegram, Roboflow (free), Google account for Colab.
- **Telegram bot:** in Telegram search for BotFather, send /newbot, follow the steps, copy the bot token. Then open a chat with your new bot and send any message. Open https://api.telegram.org/bot&#60;YOUR\_TOKEN>/getUpdates in a browser and copy the number after chat id. You need the token and the chat id.
- **Permission:** get the factory owner’s OK to use the footage, and tell staff the camera system is being tested.

## 17. How to hand this to an agent

Export this doc as Markdown (or copy everything from the heading AGENT BUILD SPEC to the end) and give it to Claude Code, Cursor, Codex or any coding agent. Start with this instruction:

> Read the whole spec first. Build ALL milestones, M0 to M7, in order, in one continuous run. After each milestone run its acceptance checks, fix any failure, and go straight on to the next milestone. Do not stop between milestones. Ask me a question only if you are blocked by something only I can provide (footage, trained model, Telegram token): then use a placeholder or mock, note it in the README, and keep going. At the end give me a report of every check and anything still missing.

---

# AGENT BUILD SPEC: StockGuard MVP

*Everything from here to the end of the document is the prompt for the coding agent.*

## 18. Mission and non-goals

**Mission.** Build StockGuard, a local web application that: reads a video source (a looping .mp4 file in demo mode, or an RTSP stream), detects and tracks cartons and people with a YOLO model, counts cartons crossing a virtual line, compares the count against dispatch records typed by a guard, raises after-hours and unplanned-movement alerts with a 10-second video clip sent to Telegram, and shows everything in a web admin dashboard. It runs on one machine, starts with one command, and works offline except for Telegram.

**Non-goals (do NOT build these):** login or user roles, PDF or Excel export, charts, mouse-drawn zones, Docker, multi-camera, WhatsApp, ERP integration, mobile layout, cloud hosting, TensorRT. Do not add features that are not in this spec.

## 19. Environment and installation (install and verify each step)

1. **NVIDIA driver.** Windows: latest Studio or Game Ready driver. Ubuntu: `sudo ubuntu-drivers autoinstall`, then reboot. Verify with `nvidia-smi`. No GPU is acceptable: use CPU and note it in the README.
2. **Python 3.11** and a virtual environment: `python -m venv .venv`, then activate it.
3. **PyTorch with CUDA** (the pip wheel includes CUDA, no separate CUDA toolkit needed): check the current command at pytorch.org, for example `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121`. CPU-only machines use the default `pip install torch torchvision`.
4. **Python packages:** `pip install ultralytics opencv-python fastapi "uvicorn[standard]" sqlalchemy pydantic pyyaml requests numpy python-multipart`. After the first successful run, pin exact versions in requirements.txt.
5. **ffmpeg** on PATH (Windows: `winget install Gyan.FFmpeg`, Ubuntu: `sudo apt install ffmpeg`). It is used to make browser-playable H.264 clips and to extract frames.
6. **VLC** (to test RTSP URLs) and **Git**.
7. **Verify:** `python -c "import torch;print(torch.cuda.is_available())"` and `python -c "from ultralytics import YOLO;print('ok')"` and `ffmpeg -version`.

No Node.js and no frontend build step. The UI is plain HTML, CSS and JavaScript served by FastAPI.

## 20. Project structure and config

```
stockguard/
  config.yaml
  requirements.txt
  README.md
  run.py                 # starts everything: python run.py
  models/cartons.pt      # trained model (human provides)
  videos/demo_loading_bay.mp4
  data/stockguard.db     # created automatically
  data/clips/            # mp4 clips and jpg thumbnails
  tools/extract_frames.py
  tools/train_colab.ipynb
  tests/test_counter.py
  app/main.py            # FastAPI app, static files, API routes
  app/engine.py          # background thread: video loop, detection, publishes frames
  app/counter.py         # line crossing logic
  app/rules.py           # after-hours and unplanned-movement rules
  app/clips.py           # ring buffer and clip writer
  app/telegram.py        # send message and video
  app/clock.py           # now() with demo clock override
  app/db.py              # SQLAlchemy models and helpers
  app/static/index.html
  app/static/app.js
  app/static/styles.css
```

**config.yaml (defaults):**

```yaml
source: videos/demo_loading_bay.mp4   # or rtsp://user:pass@192.168.1.64:554/Streaming/Channels/101
loop_video: true
model_path: models/cartons.pt
class_names: {carton: 0, person: 1}   # must match the training labels
confidence: 0.40
image_size: 640
frame_skip: 1                          # raise to 2 on slow machines
counting_line: {x1: 120, y1: 420, x2: 1160, y2: 420}   # source-frame pixels
out_side: positive                     # which side of the line means OUT
restricted_zone: [[100,200],[1180,200],[1180,700],[100,700]]
after_hours: {start: '21:00', end: '06:00'}
person_dwell_seconds: 3
alert_cooldown_seconds: 120
clip: {pre_seconds: 5, post_seconds: 5}
mismatch_tolerance: 0
telegram: {bot_token: '', chat_id: ''}
demo_clock: {enabled: false, time: '22:30'}
factory_name: 'ABC Detergents - Unit 1'
```

Settings changed in the UI are saved to the database `settings` table and override config.yaml values. config.yaml only seeds the first run.

## 21. Database (SQLite)

Create tables automatically at startup.

- **dispatches:** id, truck\_no (text), invoice\_qty (int), status (open or closed), started\_at, closed\_at, counted\_out (int), counted\_in (int), net\_count (int), diff (int), result (matched, short, excess, or null while open).
- **count\_events:** id, ts, direction (OUT or IN), track\_id, dispatch\_id (nullable).
- **alerts:** id, ts, type (after\_hours, unplanned\_movement, mismatch, camera\_offline), severity (high or medium), message, clip\_file (nullable), thumb\_file (nullable), dispatch\_id (nullable), reviewed (bool), review\_label (real, false\_alarm, or null).
- **settings:** key (primary), value (JSON text).

**Rules:** only one dispatch may be open at a time (return HTTP 409 otherwise). On close: counted\_out and counted\_in are the crossings recorded since start. net\_count = out minus in. diff = net\_count minus invoice\_qty. result = matched if the absolute diff is within mismatch\_tolerance, excess if diff is positive, short if negative. If the result is not matched, also create a mismatch alert (medium severity) with message like: Truck KA01AB1234: camera counted 408, invoice 400 (excess +8).

## 22. Counting engine (app/counter.py and app/engine.py)

**Engine thread.** Start at app startup. Open the source with OpenCV. For a video file, pace frames to the video’s real fps and loop at the end. For RTSP, if reading fails, mark camera offline, create one camera\_offline alert (cooldown 10 minutes), and retry every 2 seconds with backoff. Per frame: run `model.track(frame, persist=True, tracker='bytetrack.yaml', conf=confidence, imgsz=image_size, verbose=False)`. Honour frame\_skip by reusing the last detections on skipped frames. Draw overlays, encode a JPEG (width 960, quality 70), and store it as the latest frame for the MJPEG stream. Never block this thread on network, disk or database calls: alerts and clip writing run in separate worker threads or queues.

**Line crossing logic.** For each tracked carton, take the centroid of its box. Let A and B be the line endpoints and P the centroid. side = sign of the cross product (B minus A) x (P minus A). Keep the previous side per track id. A crossing happens when the side changes from the previous frame, the projection of P onto AB lies between the two endpoints (so cartons passing beside the line do not count), and the track has existed for at least 3 frames. Direction: if the new side matches out\_side then OUT else IN. A track id may be counted at most once per 5 seconds (prevents jitter double counts). Reset per-track state when a track disappears for 2 seconds.

**Attribution.** Each crossing is saved as a count\_event. If a dispatch is open, it counts toward that dispatch. If no dispatch is open and the direction is OUT, it is unplanned movement (see Section 23).

**Overlay drawing (OpenCV).** Counting line: green (0,200,80), 3 px, with small text OUT SIDE at the OUT side. Carton boxes: blue (37,99,235), 2 px, label like carton #17 0.93. Person boxes: orange (245,158,11), 2 px. A carton that just crossed flashes its box green for 0.5 seconds. Restricted zone: translucent red outline only while after-hours is active. Top-left text on a dark translucent rectangle: OUT n   IN n, font 0.9, white. Bottom-left: the timestamp from the app clock.

**Unit test (tests/test\_counter.py).** Feed synthetic centroid paths and assert: a path crossing left to right counts once, a path that jitters on the line counts once, a path passing beside the segment does not count, a reverse path counts as the opposite direction.

## 23. Alert engine, clips, Telegram and demo clock

**App clock (app/clock.py).** Every time-based rule uses `now()` from this module, never `datetime.now()` directly. If demo\_clock.enabled is true, now() returns today’s date with the time set to demo\_clock.time and moving forward in real time from that moment. The UI header shows an amber chip Demo clock 22:30 while it is active.

**After-hours window.** Active when now() is between after\_hours.start and after\_hours.end, handling windows that cross midnight (21:00 to 06:00).

**Rule 1: after-hours presence.** While the window is active, if a person detection (confidence 0.5 or more) has its box centre inside restricted\_zone continuously for person\_dwell\_seconds, raise an after\_hours alert (high). Message: Person detected in loading zone at 22:31:07. Cooldown: alert\_cooldown\_seconds before another alert of the same type.

**Rule 2: unplanned movement.** If a carton crosses in the OUT direction while no dispatch is open, raise an unplanned\_movement alert (high), message like: Carton left the loading bay with no open dispatch. Cooldown 60 seconds so a stack of cartons produces one alert. This applies day and night.

**Rule 3: mismatch.** Created when a dispatch is closed with a non-matched result (Section 21).

**Clips (app/clips.py).** Keep a ring buffer of the last pre\_seconds of raw frames at 960 px width. When an alert triggers, record the thumbnail (jpg of the triggering frame with overlays) and keep collecting post\_seconds more frames, then write an mp4 with OpenCV (mp4v), then re-encode with `ffmpeg -y -i in.mp4 -vcodec libx264 -pix_fmt yuv420p -movflags +faststart out.mp4` so browsers can play it, and delete the temp file. Save under data/clips/ with a file name like 20261221\_223107\_after\_hours.mp4. Update the alert row with clip\_file and thumb\_file when ready. Clip building happens in a worker thread. The main video loop must never stall.

**Telegram (app/telegram.py).** Send a text message first with an emoji, the alert type, time and message. When the clip is ready send it with the sendVideo method (multipart upload, caption same as the message). Retry up to 2 times on failure, log errors, never crash the app. If token or chat id is empty, skip silently and show a yellow notice in Settings. Daily summary at 21:00 is NOT in scope.

## 24. API (FastAPI, JSON, all under /api)

| Method and path | Purpose |
| --- | --- |
| GET /api/status | camera (online or offline), fps, source type (video or rtsp), now (ISO time), demo\_clock\_active, after\_hours\_active, open\_dispatch (object or null), out\_total\_today, in\_total\_today, unreviewed\_alerts |
| GET /api/stream | MJPEG stream (multipart/x-mixed-replace) of the latest overlay frame |
| GET /api/snapshot | latest overlay frame as one JPEG (used by Settings) |
| GET /api/summary/today | dispatched\_today, invoice\_today, mismatch\_today (net camera minus invoice for closed dispatches), alerts\_today |
| GET /api/dispatches?limit=50 | list, newest first |
| POST /api/dispatches | body {truck\_no, invoice\_qty}, starts a dispatch, 409 if one is open, validates qty 1 to 100000, truck\_no uppercase with spaces removed |
| POST /api/dispatches/{id}/close | closes and returns the final result |
| GET /api/alerts?filter=all | unreviewed |
| POST /api/alerts/{id}/review | body {label: real or false\_alarm} |
| GET /clips/{file} | serves mp4 and jpg files from data/clips |
| GET /api/settings and PUT /api/settings | read and update the settings listed in Section 25 |
| POST /api/telegram/test | sends a test message, returns ok or the error text |

The UI polls /api/status every 1000 ms and refreshes tables every 3000 ms. Do not use websockets. FastAPI automatic docs at /docs must work (the human uses them to test the API). Serve index.html at / and the static files under /static.

## 25. UI specification (pixel by pixel)

**General.** Desktop only, designed for a 1440 x 900 screen, minimum supported width 1280. Single page application with hash routing: #/dashboard (default), #/dispatches, #/alerts, #/settings. No external fonts, CDNs or libraries, so it works offline. Font stack: Inter, ‘Segoe UI’, Arial, sans-serif. Base text 14px with 20px line height. All numbers use font-variant-numeric: tabular-nums.

**Colour tokens.** Page background #F8FAFC. Card background #FFFFFF with 1px border #E2E8F0, radius 12px, shadow 0 1px 2px rgba(15,23,42,0.04). Text #0F172A. Muted text #64748B. Primary #2563EB (hover #1D4ED8). Success #16A34A. Danger #DC2626. Warning #D97706. Sidebar #0F172A.

**Layout at 1440 x 900.** Sidebar 240px wide, full height. Right of it a header 64px tall, then the content area with 24px padding (content width 1152px). Vertical gap between rows of cards is 16px.

**Sidebar.** Background #0F172A. Top block 64px tall with bottom border 1px #1E293B: a 32 x 32px rounded (8px) square #2563EB at left padding 20px holding a white shield icon (inline SVG, 18px), then the text StockGuard 18px weight 600 white, 12px right of the icon. Navigation list starts 16px below the top block. Each item is 44px tall, margin 0 12px 4px 12px, padding 0 12px, radius 8px, an inline SVG icon 20px, 12px gap, label 14px weight 500 colour #CBD5E1. Hover background #1E293B. Active item: background #1E293B, white text, icon #60A5FA. Items in order: Dashboard, Dispatches, Alerts, Settings. The Alerts item shows at the far right a pill (min width 20px, height 20px, radius 10px, background #DC2626, white 12px weight 600) with the unreviewed alert count, hidden when zero. At the bottom of the sidebar a 72px block with padding 16px and top border 1px #1E293B: an 8px dot (green #22C55E when camera online, red #EF4444 when offline) followed by Camera online or Camera offline in 13px #94A3B8, and below it 12px #64748B text Demo video mode or Live RTSP mode.

**Header.** Height 64px, background white, bottom border 1px #E2E8F0, padding 0 24px, flex with space between. Left: page title 20px weight 600. Right, in a row with 16px gaps: (1) shift pill, 28px tall, radius 14px, padding 0 12px, 12px weight 600: Shift hours with background #DCFCE7 and text #166534, or After-hours monitoring ON with background #FEF3C7 and text #92400E; (2) amber chip Demo clock, same size, background #FEF3C7, shown only when the demo clock is active; (3) the factory name in 13px #475569; (4) the clock HH:MM:SS 14px weight 500, updated every second from the server time; (5) an avatar circle 32px, background #E2E8F0, text AD 12px weight 600 #334155.

### Dashboard page

**Row 1: four stat cards.** Each 276 x 112px, padding 20px, gap 16px. Label 13px weight 500 #64748B at the top. Value 32px weight 700 below it (8px gap). Small caption 12px #64748B at the bottom. Cards: (1) Cartons dispatched today, caption OUT minus IN on closed dispatches; (2) Invoice quantity today, caption from closed dispatches; (3) Mismatch today, the value shows +8 or -3 or 0, coloured red when not zero and green when zero, caption Camera minus invoice; (4) Alerts today, value coloured #D97706 when above zero, caption n unreviewed.

**Row 2: live camera and recent alerts.** Left card 740px wide. Header row 48px tall, padding 0 16px, bottom border 1px #E2E8F0: title Live camera - Loading bay 1 (15px weight 600); right side a 8px red dot with a 1.5s pulse animation, the word LIVE (12px weight 600 #DC2626), and the fps like 12 fps (12px #64748B). Under it the video area 740 x 416px (16:9), black background, the MJPEG image with object-fit contain. When the camera is offline show a #111827 background with centred text Camera offline - retrying (14px #9CA3AF). Under the video a counter bar 64px tall, three equal segments separated by 1px #E2E8F0 dividers, each padded 12px 16px: segment 1 label OUT (12px #64748B) and value (28px weight 700 #0F172A); segment 2 label IN and value; segment 3 shows Open dispatch (label) and below it either the truck number and invoice quantity (14px weight 600) or No open dispatch in muted text, in amber when cartons moved with no dispatch. Total card height 48 + 416 + 64 = 528px.

Right card 396px wide and 528px tall (16px gap between the two cards). Header 48px: title Recent alerts and a link View all (13px weight 500 #2563EB) at right. The body lists up to 6 alerts, each row 80px tall, padding 12px 16px, bottom border 1px #F1F5F9. Left an icon circle 36px (red tint #FEE2E2 with red icon for after\_hours and unplanned\_movement, amber tint #FEF3C7 for mismatch and camera\_offline). Beside it, 12px gap, the title (14px weight 600, for example After-hours presence), the time and relative time (12px #64748B, for example 10:42 PM, 3 min ago), and a text button Play clip (13px weight 500 #2563EB) if a clip exists. Unreviewed rows have a 3px left border in red. Empty state: centred text No alerts yet, shield icon 40px #CBD5E1.

**Row 3: Today’s dispatches table.** Full width 1152px card. Header 48px with title Today’s dispatches. Table header row 40px, background #F8FAFC, 12px weight 600 uppercase letter spacing 0.04em #64748B. Rows 52px, bottom border 1px #F1F5F9, 14px text. Columns and widths: Time 140, Truck 220, Invoice qty 160, Camera count 160, Difference 160, Status 312. Show the 5 latest. Status uses badges (below).

**Status badges.** Height 24px, radius 12px, padding 0 10px, 12px weight 600. Matched: background #DCFCE7, text #166534. Short: #FEF3C7 and #92400E. Excess: #FEE2E2 and #991B1B. Open: #DBEAFE and #1E40AF with a 6px pulsing dot before the text. Difference text is green when 0, red when not zero, with an explicit sign (+8, -3).

### Dispatches page

Top row 40px tall: at the left the text n dispatches today (14px #64748B), at the right a primary button + New dispatch (height 40px, width 150px, background #2563EB, white 14px weight 600, radius 8px). Below, a full-width table card. Columns: Time 140, Truck 200, Invoice qty 140, Camera count 160, Difference 140, Status 160, Actions 212 (total 1152). Actions: for an open row a secondary button Close dispatch (height 32px, border 1px #CBD5E1, radius 8px, 13px weight 500); for a closed row the text link View clips if alerts with clips exist for it. The live camera count of the open row updates every second.

**New dispatch modal.** Overlay rgba(15,23,42,0.5). Panel 480px wide, centred, radius 16px, padding 24px, white. Title Start dispatch (18px weight 600). Two fields, each with a 13px weight 500 label and a 44px tall input (border 1px #CBD5E1, radius 8px, padding 0 12px, focus ring 2px #93C5FD with border #2563EB): Truck number (placeholder KA01AB1234, auto uppercase) and Invoice quantity (number, placeholder 400). Footer right aligned, 24px above: Cancel (secondary 40px) and Start loading (primary 40px), 12px gap. Validation messages are 12px #DC2626 under the field.

**Close dispatch modal.** Same size. Title Close dispatch for KA01AB1234. A summary block with background #F8FAFC, radius 12px, padding 16px, three lines: Invoice 400, Camera counted 408, and a result line in 20px weight 700 coloured by result, for example Excess +8. Buttons: Cancel and Close dispatch.

### Alerts page

Filter tabs row: pills 36px tall, radius 18px, padding 0 16px, 14px weight 500, gap 8px. Inactive: white with 1px #E2E8F0 border and #475569 text. Active: background #0F172A with white text. Tabs: All, Unreviewed, After-hours, Mismatch, Unplanned. Below, alert cards full width, 108px tall, padding 12px, gap 12px between cards, white with border. Left a 160 x 90px thumbnail (radius 8px, object-fit cover, jpg) with a white 28px play icon overlay in a dark circle, clicking it opens the clip modal. Centre: type badge, message (14px weight 600), time (12px #64748B). Right: two buttons stacked or side by side, Real (secondary, 32px) and False alarm (secondary, 32px); after review the card shows a small label Reviewed - real or Reviewed - false alarm and the buttons disappear. **Clip modal:** 800px wide, HTML5 video element with controls and autoplay, 16:9, a Close X at top right.

### Settings page

Two columns of cards, each 568px wide with 16px gap. Left column cards: (1) **After-hours window** with two time inputs Start and End; (2) **Counting line** with the snapshot image 520 x 292px drawn with the line from config, and four number inputs x1, y1, x2, y2 (in source pixels, updating the preview live on input), plus a button Swap direction; (3) **Detection** with a Confidence slider from 0.20 to 0.80 step 0.05 and the current value shown. Right column cards: (4) **Telegram** with Bot token (password style input), Chat ID, and a Send test message button with a green or red result line; (5) **Demo clock** with a toggle Simulate time and a time input (default 22:30), helper text: Use this to demo the after-hours alert during the day; (6) **Reconciliation** with Mismatch tolerance (number, default 0). One Save settings button, primary, fixed at the bottom right of the content area. Show a toast on success.

**Toasts.** Top right, 16px from the edges, 320px wide, radius 8px, padding 12px 16px, 4s timeout. Success background #166534 text white, error background #991B1B text white.

**Empty, loading and error states.** Every table has an empty state with a muted one-line message. API failures show a red toast with the error text. The UI must never show a blank page on error.

## 26. Milestones and acceptance checks (build all, in order, without stopping)

| Milestone | Build | Acceptance check |
| --- | --- | --- |
| M0 Setup | Project structure, venv, installs, README start section, hello-world FastAPI page, tools/extract\_frames.py | `python run.py` opens http://localhost:8000, and CUDA or CPU status is printed at start |
| M1 Detect and track | engine.py with model, tracking, overlay, /api/stream | Browser shows the demo video with boxes and ids at 8 fps or more |
| M2 Counting | counter.py, count\_events, line overlay, OUT and IN counters, unit tests | Unit tests pass. On a 2-minute test clip the OUT count is within 5% of the human count (the human provides it) |
| M3 Database and dispatch | db.py, dispatch endpoints, mismatch alert on close | Using /docs: start, wait, close gives the right diff and result, second start gives 409 |
| M4 Rules | rules.py, unplanned movement, after-hours, app clock | With the demo clock set to 22:30 a person in the zone creates an alert row within dwell time plus 1 second |
| M5 Dashboard UI | All 4 pages exactly per Section 25 | Human walks through each page and compares it with the spec, list any differences |
| M6 Clips and Telegram | clips.py, telegram.py, test button | A real clip (10 s, plays in browser) reaches the human’s phone within 15 seconds of the trigger |
| M7 Hardening | Reconnect logic, error handling, README, run.py one command, final cleanup | App runs 30 minutes with no crash and no memory growth above 500 MB, and a fresh machine follows the README successfully |

## 27. Demo script (5 minutes)

1. Open the Dashboard. Say: this is our loading bay camera, the AI is watching cartons and people. Point at the boxes and ids.
2. Go to Dispatches, click New dispatch, enter KA01AB1234 and 400, click Start loading.
3. Return to Dashboard and watch OUT climb as cartons pass the green line.
4. Close the dispatch. The modal shows camera 408 against invoice 400, Excess +8. Click Close. A mismatch alert appears.
5. Open Alerts, play the clip of the mismatch loading.
6. Go to Settings, switch on Simulate time and set 22:30, Save. The header turns to After-hours monitoring ON.
7. A person walks in the restricted zone of the video. Within seconds hold up your phone: the Telegram message with the clip has arrived.
8. Close with the story: this is the reconciliation report an owner sees every night, and it caught 8 extra cartons in one truck.

If live conditions fail, play the backup screen recording made before the demo.

## 28. Rules for the agent

- Follow this spec literally. If something is missing, ask one short question, otherwise choose the simplest option and write the decision into README.md.
- Build all milestones M0 to M7 in order in one run. After each, run its acceptance check, fix failures, and continue; never stop after a milestone. Where a check needs the human (M2 manual count, M5 page review, M6 phone), test with the best substitute you can (unit tests, screenshots, the Telegram test button), mark it needs human check in the final report, and keep going.
- Never block the video loop with network, disk or database work.
- Never hard-code secrets. Telegram token and chat id live in settings only.
- Log to console with timestamps. Every exception in a worker thread is logged and swallowed, the app keeps running.
- Keep code simple and commented, no clever abstractions. Total code under about 1,500 lines excluding the UI.
- Do not add libraries beyond Section 19 without asking.
- At the end of M7 produce a README with install steps, how to start, how to swap the video for an RTSP URL, how to retrain the model, and known limitations.
- Be honest in reports: if accuracy is below target, say so with numbers rather than hiding it.


---

## 29. OVERNIGHT AUTONOMOUS EXECUTION OVERRIDE (DO NOT STOP)

You are running unattended overnight on an Ubuntu cloud VM. Follow these overrides strictly:

1. **NO FAKE CODE STUBS OR HARDCODED API RESPONSES:**
   - Do NOT fake the YOLO engine, database queries, or frontend endpoints with hardcoded JSON arrays.
   - Because the human is asleep and has not yet uploaded `models/cartons.pt` or `videos/demo_loading_bay.mp4`, **you must create real working substitutes on disk during M0**:
     - Download official `yolov8n.pt` via Ultralytics so real neural network inference runs on every frame. (If custom carton weights are absent, map COCO classes or run a quick script to verify detection, and keep `config.yaml` ready for `models/cartons.pt`).
     - Write a Python OpenCV generator script (`tools/generate_real_test_video.py`) that renders a realistic 60-second, 1280x720 25fps MP4 (`videos/demo_loading_bay.mp4`) showing a loading bay floor, a virtual gate line, moving textured cartons crossing the line, and a person walking into the restricted zone—so the real YOLO + ByteTrack + OpenCV ring-buffer pipeline processes genuine video frames, draws real bounding boxes, writes real H.264 `.mp4` alert clips via `ffmpeg`, and inserts real rows into `data/stockguard.db`.

2. **CONTINUOUS SELF-IMPROVEMENT & QA LOOP (NEVER REST):**
   - Once Milestones M0 through M7 are complete and verified, **do NOT exit or sit idle**.
   - Start the FastAPI server (`python run.py`) in the background, hit every `/api/*` endpoint with real HTTP requests (`curl` / `pytest`), verify `/api/stream` outputs valid MJPEG frames, verify `/api/snapshot` returns a real JPEG, verify `ffmpeg` generates playable `.mp4` clips in `data/clips/`, and verify every single pixel requirement and CSS token in Section 25 is implemented cleanly in `app/static/`.
   - Act as a skeptical human user and QA auditor: test edge cases (closing non-existent dispatches, 409 conflicts on double-start, midnight wrap-around on `after_hours` from `21:00` to `06:00`, demo clock ticking forward, corrupted frames, missing Telegram credentials).
   - Fix every bug, tighten error handling, eliminate race conditions between the video thread and SQLite, and log every completed cycle in `PROGRESS.md`.

**ENVIRONMENT NOTE:** Never run `sudo`. Install all Python packages inside a local `.venv`. `ffmpeg` is already installed in `~/.local/bin`.
