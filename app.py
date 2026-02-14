import os
import time
import threading
from flask import Flask, render_template, Response, jsonify, request
from ultralytics import YOLO
import cv2
import torch
import requests
from datetime import datetime

# Monkey-patch torch.load to use weights_only=False
_original_load = torch.load
def _patched_load(*args, **kwargs):
    kwargs.setdefault('weights_only', False)
    return _original_load(*args, **kwargs)
torch.load = _patched_load

# Speed tweaks for torch (safe)
torch.backends.cudnn.benchmark = True

app = Flask(__name__)

# =========================
# CAMERA CONFIG
# =========================
IP_CAMERA_URL = os.environ.get("IP_CAMERA_URL", "").strip()

# =========================
# FIREBASE (REST)
# =========================
PRIMARY_FIREBASE_URL = os.environ.get("FIREBASE_URL", "https://waterdtection-default-rtdb.firebaseio.com/")
FIREBASE_HOSTS = [PRIMARY_FIREBASE_URL]
NODE = "Fire_Fighter"
FIREBASE_AUTH = ""  # keep "" if rules are public

# =========================
# LOAD MODEL
# =========================
model = YOLO(r"C:\Users\csp\Desktop\firedetection\best (3).pt")

# GPU if available
DEVICE = 0 if torch.cuda.is_available() else "cpu"

# If GPU, use fp16 (big speed gain)
USE_HALF = torch.cuda.is_available()

# =========================
# GLOBALS
# =========================
fire_detected = False
last_fire_time = None
direction_log = []

# Firebase caching
last_fb_read = 0.0
cached_mode = "M"

# Latest camera frame
latest_frame = None
frame_lock = threading.Lock()

# Latest detections (boxes)
last_boxes = []   # list of (x1,y1,x2,y2,conf,cls)
boxes_lock = threading.Lock()

# Latest JPEG for streaming
latest_jpeg = None
jpeg_lock = threading.Lock()

stop_threads = False


def _camera_source():
    if IP_CAMERA_URL:
        if IP_CAMERA_URL.isdigit():
            return int(IP_CAMERA_URL)
        return IP_CAMERA_URL
    return 0


def _open_camera():
    src = _camera_source()

    # Windows USB webcam
    if isinstance(src, int):
        cap = cv2.VideoCapture(src, cv2.CAP_DSHOW)

        # IMPORTANT: MJPG makes USB webcam fast on Windows
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))

        # Keep it light (you can change to 640x480 if your PC is strong)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)

        # best-effort buffer reduction
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except:
            pass

        return cap

    # IP camera / URL
    cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except:
        pass
    return cap


def _fb_urls(path: str):
    urls = []
    for base in FIREBASE_HOSTS:
        base_clean = base.rstrip("/")
        url = f"{base_clean}/{path}.json"
        if FIREBASE_AUTH:
            url += f"?auth={FIREBASE_AUTH}"
        urls.append(url)
    return urls


def update_firebase(path, data):
    for url in _fb_urls(path):
        try:
            r = requests.patch(url, json=data, timeout=5)
            if r.status_code == 200:
                return True
            print("Firebase PATCH failed:", r.status_code, r.text, "url:", url)
        except Exception as e:
            print(f"Firebase update error at {url}: {e}")
    return False


def set_firebase(path, data):
    for url in _fb_urls(path):
        try:
            r = requests.put(url, json=data, timeout=5)
            if r.status_code == 200:
                return True
            print("Firebase PUT failed:", r.status_code, r.text, "url:", url)
        except Exception as e:
            print(f"Firebase set error at {url}: {e}")
    return False


def get_firebase_data(path=NODE):
    for url in _fb_urls(path):
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                return r.json()
            print("Firebase GET failed:", r.status_code, r.text, "url:", url)
        except Exception as e:
            print(f"Firebase read error at {url}: {e}")
    return None


def add_to_log(message):
    global direction_log
    timestamp = datetime.now().strftime("%H:%M:%S")
    direction_log.insert(0, {"time": timestamp, "direction": message})
    direction_log = direction_log[:12]


def ensure_defaults():
    data = get_firebase_data(NODE)
    if not isinstance(data, dict):
        data = {}
    defaults = {
        "Fire": 0,
        "Spray": 0,
        "Mode": "M",
        "direction": "S",
        "Obstacle": 0,
        "GPS": {"lat": 12.9716, "lng": 77.5946}
    }
    merged = {**defaults, **data}
    set_firebase(NODE, merged)


# ============================================================
# 1) CAMERA THREAD: ALWAYS KEEP LATEST FRAME (NO LAG)
# Uses grab() flushing so old frames are dropped
# ============================================================
def camera_capture_loop():
    global latest_frame, stop_threads

    cap = None
    while not stop_threads:
        if cap is None or not cap.isOpened():
            cap = _open_camera()
            time.sleep(0.2)

        # FLUSH old frames: grab multiple times quickly
        # This is the biggest lag-fix on Windows webcams
        for _ in range(4):
            cap.grab()

        ok, frame = cap.retrieve()
        if not ok or frame is None:
            try:
                cap.release()
            except:
                pass
            cap = None
            time.sleep(0.2)
            continue

        with frame_lock:
            latest_frame = frame

        # tiny sleep to avoid 100% CPU
        time.sleep(0.001)

    if cap is not None:
        try:
            cap.release()
        except:
            pass


# ============================================================
# 2) YOLO THREAD: RUNS SLOWLY BUT DOES NOT AFFECT STREAM
# Stores only last_boxes (fast to draw)
# ============================================================
def yolo_loop():
    global fire_detected, last_fire_time
    global last_fb_read, cached_mode
    global last_boxes, stop_threads

    # fixed inference rate (increase if GPU)
    INFER_INTERVAL = 0.15  # ~6-7 fps detection on CPU, smooth stream still
    last_infer = 0.0

    while not stop_threads:
        now = time.time()

        # read firebase at 2 Hz
        if now - last_fb_read > 0.5:
            fb = get_firebase_data(NODE) or {}
            cached_mode = fb.get("Mode", "M")
            last_fb_read = now

        if now - last_infer < INFER_INTERVAL:
            time.sleep(0.01)
            continue
        last_infer = now

        with frame_lock:
            frame = None if latest_frame is None else latest_frame.copy()

        if frame is None:
            time.sleep(0.02)
            continue

        mode = cached_mode

        # run YOLO on smaller size (major speed)
        results = model.predict(
            frame,
            conf=0.85,
            iou=0.45,
            imgsz=320,
            device=DEVICE,
            half=USE_HALF,
            verbose=False
        )

        r0 = results[0]
        boxes_obj = r0.boxes

        curr = []
        if boxes_obj is not None and len(boxes_obj) > 0:
            xyxy = boxes_obj.xyxy.detach().cpu().numpy()
            conf = boxes_obj.conf.detach().cpu().numpy()
            cls = boxes_obj.cls.detach().cpu().numpy().astype(int)
            for (x1, y1, x2, y2), c, cl in zip(xyxy, conf, cls):
                curr.append((int(x1), int(y1), int(x2), int(y2), float(c), int(cl)))

        with boxes_lock:
            last_boxes = curr

        current_fire = len(curr) > 0

        # SAME state logic (only updates on change)
        if current_fire != fire_detected:
            fire_detected = current_fire
            if fire_detected:
                last_fire_time = datetime.now()
                update_firebase(NODE, {"Fire": 1})
                add_to_log("Fire detected")

                if mode == "A":
                    update_firebase(NODE, {"Spray": 1})
                    add_to_log("Auto: Spray ON")
            else:
                update_firebase(NODE, {"Fire": 0})
                add_to_log("Fire cleared")
                if mode == "A":
                    update_firebase(NODE, {"Spray": 0})
                    add_to_log("Auto: Spray OFF")

        time.sleep(0.001)


# ============================================================
# 3) ENCODE THREAD: DRAW BOXES FAST + ENCODE JPEG
# Stream reads only latest_jpeg (very smooth)
# ============================================================
def encode_loop():
    global latest_jpeg, stop_threads

    # target stream fps (smooth)
    TARGET_FPS = 24
    frame_delay = 1.0 / TARGET_FPS

    names = getattr(model, "names", None)

    while not stop_threads:
        start = time.time()

        with frame_lock:
            frame = None if latest_frame is None else latest_frame.copy()

        if frame is None:
            time.sleep(0.02)
            continue

        # draw last boxes quickly (much faster than results[0].plot())
        with boxes_lock:
            boxes = list(last_boxes)

        for (x1, y1, x2, y2, conf, cl) in boxes:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
            label = f"{cl}:{conf:.2f}"
            if isinstance(names, dict) and cl in names:
                label = f"{names[cl]} {conf:.2f}"
            cv2.putText(frame, label, (x1, max(20, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        # encode
        ret, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 60])
        if ret:
            with jpeg_lock:
                latest_jpeg = buf.tobytes()

        # maintain fps
        spent = time.time() - start
        sleep_t = frame_delay - spent
        if sleep_t > 0:
            time.sleep(sleep_t)
        else:
            time.sleep(0.001)


def generate_frames():
    while True:
        with jpeg_lock:
            jpg = latest_jpeg

        if jpg is None:
            time.sleep(0.02)
            continue

        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n"
               b"Cache-Control: no-cache\r\n\r\n" + jpg + b"\r\n")


# =========================
# ROUTES (same as yours)
# =========================
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    return Response(generate_frames(),
                    mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/state")
def api_state():
    data = get_firebase_data(NODE) or {}
    data["_server_time"] = datetime.now().strftime("%H:%M:%S")
    return jsonify(data)


@app.route("/api/fire_status")
def fire_status():
    return jsonify({
        "fire_detected": fire_detected,
        "last_detection": last_fire_time.strftime("%Y-%m-%d %H:%M:%S") if last_fire_time else None
    })


@app.route("/data")
def get_data():
    try:
        firebase_data = get_firebase_data(NODE) or {}
        response_data = {
            "fire": firebase_data.get("Fire", 0) == 1,
            "spray": firebase_data.get("Spray", 0) == 1,
            "mode": firebase_data.get("Mode", "M"),
            "direction": firebase_data.get("direction", "S"),
            "obstacle": firebase_data.get("Obstacle", 0) == 1,
            "lat": None,
            "lng": None
        }

        gps_data = firebase_data.get("GPS")
        if isinstance(gps_data, dict):
            response_data["lat"] = gps_data.get("lat")
            response_data["lng"] = gps_data.get("lng")

        return jsonify(response_data)
    except Exception as e:
        print(f"Error fetching data: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/spray/<state>")
def spray_control(state):
    if state in ["on", "off"]:
        spray_value = 1 if state == "on" else 0
        success = update_firebase(NODE, {"Spray": spray_value})
        if success:
            add_to_log(f"Spray {state.upper()}")
            return jsonify({"success": True, "spray": spray_value})
        else:
            return jsonify({"success": False, "error": "Firebase update failed"}), 500
    return jsonify({"success": False, "error": "Invalid state. Use 'on' or 'off'"}), 400


@app.route("/mode/<mode>")
def mode_control(mode):
    if mode in ["M", "A"]:
        success = update_firebase(NODE, {"Mode": mode})
        if success:
            mode_name = "Manual" if mode == "M" else "Automatic"
            add_to_log(f"Mode: {mode_name}")
            return jsonify({"success": True, "mode": mode})
        else:
            return jsonify({"success": False, "error": "Firebase update failed"}), 500
    return jsonify({"success": False, "error": "Invalid mode. Use 'M' or 'A'"}), 400


@app.route("/move/<direction>")
def move_control(direction):
    direction_map = {
        "forward": "F", "backward": "B", "left": "L",
        "right": "R", "stop": "S"
    }

    if direction in direction_map:
        dir_code = direction_map[direction]
        success = update_firebase(NODE, {"direction": dir_code})
        if success:
            add_to_log(f"Movement: {direction.upper()}")
            return jsonify({"success": True, "direction": dir_code})
        else:
            return jsonify({"success": False, "error": "Firebase update failed"}), 500
    return jsonify({"success": False, "error": "Invalid direction"}), 400


@app.route("/api/gps", methods=["POST"])
def set_gps():
    body = request.get_json(force=True, silent=True) or {}
    lat = body.get("lat")
    lng = body.get("lng")
    if lat is None or lng is None:
        return jsonify({"success": False, "error": "lat/lng required"}), 400

    update_firebase(NODE, {"GPS": {"lat": float(lat), "lng": float(lng)}})
    add_to_log(f"GPS updated: {lat},{lng}")
    return jsonify({"success": True})


if __name__ == "__main__":
    print("Using Firebase hosts:", FIREBASE_HOSTS)
    ensure_defaults()

    # Start threads
    threading.Thread(target=camera_capture_loop, daemon=True).start()
    threading.Thread(target=yolo_loop, daemon=True).start()
    threading.Thread(target=encode_loop, daemon=True).start()

    print("Starting Fire Detection Dashboard...")
    print("Open http://localhost:5000")

    # IMPORTANT: debug=False for smooth streaming (debug causes extra overhead)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True, use_reloader=False)
