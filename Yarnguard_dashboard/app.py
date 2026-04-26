"""
YarnGuard app.py — MongoDB Edition
=====================================
CHANGES FROM SQLITE VERSION:
1. MongoDB Atlas cloud DB (no local SQLite needed)
2. Demo mode: 1 real second = shows as 1 minute on frontend
   cost = rate_per_min × downtime_display_mins (e.g. 2s real → "2.5 min" shown → ₹2.5)
3. Serial still reads ESP32 on COM3 — Arduino code NOT changed
4. ThingSpeak still syncs every 20s
5. Break log stores real timestamps with date+time

INSTALL:
  pip install flask pyserial pymongo requests

USAGE:
  python app.py
  Open: http://localhost:5000
"""

from flask import Flask, render_template, jsonify, request
import serial
import threading
import time
import requests
from datetime import datetime, date
from queue import Queue, Empty
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

app = Flask(__name__)

# ═══════════════════════════════════════════════
# CONFIG
# ═══════════════════════════════════════════════
SERIAL_PORT   = "COM3"
BAUD_RATE     = 115200

# ── MongoDB Atlas ─────────────────────────────
# Replace with your actual connection string
MONGO_URI = "mongodb+srv://admin:xxxxxxxxxx.geirkop.mongodb.net/?appName=xxxxx"
DB_NAME   = "yarnguard"

# ── ThingSpeak ────────────────────────────────
TS_CHANNEL_ID = "xxxxx"
TS_READ_API   = "xxxxxxxxxx"
TS_BASE_URL   = "https://api.thingspeak.com"

# ── Demo Mode ─────────────────────────────────
# When True: 1 real second of downtime → displayed as 1 minute
# Cost = rate_per_min × displayed_minutes
# e.g. 2.5 sec real → "2.5 min" shown → ₹2.5 × 2.5 = ₹6.25 shown
DEMO_MODE        = True
DEMO_MULTIPLIER  = 60    # 1 sec → 60 display seconds = 1 display minute

DEFAULT_RATE_PER_MIN = 2.5   # ₹ per display-minute

# ═══════════════════════════════════════════════
# MONGODB SETUP
# ═══════════════════════════════════════════════
mongo_ok = False
try:
    client   = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    mdb      = client[DB_NAME]
    breaks   = mdb["breaks"]
    settings = mdb["settings"]
    mongo_ok = True
    print("✅ MongoDB Atlas connected")
except Exception as e:
    print(f"⚠ MongoDB connection failed: {e}")
    print("   Running in memory-only mode — data won't persist")
    # Fallback in-memory lists
    _mem_breaks   = []
    _mem_settings = {"rate": str(DEFAULT_RATE_PER_MIN), "downtime": "1"}

# ── Settings helpers ──────────────────────────
def get_setting(key, default="2.5"):
    if mongo_ok:
        doc = settings.find_one({"key": key})
        return doc["value"] if doc else default
    return _mem_settings.get(key, default)

def set_setting(key, val):
    if mongo_ok:
        settings.update_one({"key": key}, {"$set": {"value": str(val)}}, upsert=True)
    else:
        _mem_settings[key] = str(val)

def ensure_defaults():
    set_setting("rate",     get_setting("rate",     str(DEFAULT_RATE_PER_MIN)))
    set_setting("downtime", get_setting("downtime", "1"))

# ── Break logging ─────────────────────────────
def log_break(zone):
    """
    Stores break with real downtime in SECONDS.
    Display layer converts to minutes for judges.
    """
    dt_secs  = float(get_setting("downtime", "1"))      # real seconds
    rate_min = float(get_setting("rate", str(DEFAULT_RATE_PER_MIN)))  # ₹ per display-minute

    # Demo: display_minutes = dt_secs × 60 / 60 = dt_secs as minutes
    # i.e. 2.5 real seconds → 2.5 display-minutes
    display_mins = dt_secs if DEMO_MODE else dt_secs / 60.0
    loss_rs      = round(rate_min * display_mins, 2)

    now = datetime.now()
    doc = {
        "zone":          zone,
        "real_time":     now.strftime("%H:%M:%S"),
        "date":          now.strftime("%Y-%m-%d"),
        "datetime_iso":  now.isoformat(),
        "downtime_secs": dt_secs,        # stored in real seconds
        "display_mins":  round(display_mins, 2),   # what frontend shows
        "loss_rs":       loss_rs
    }
    if mongo_ok:
        breaks.insert_one(doc)
    else:
        _mem_breaks.append(doc)
    print(f"📝 Break Zone {zone} | {now.strftime('%H:%M:%S')} | "
          f"display: {display_mins:.1f} min | ₹{loss_rs}")

# ── Stats ─────────────────────────────────────
def get_stats(period="today"):
    today = date.today().strftime("%Y-%m-%d")
    month = date.today().strftime("%Y-%m")

    if mongo_ok:
        if period == "today":
            rows = list(breaks.find({"date": today},     {"_id":0}))
        elif period == "month":
            rows = list(breaks.find({"date": {"$regex": f"^{month}"}}, {"_id":0}))
        else:
            rows = list(breaks.find({}, {"_id":0}))
    else:
        rows = _mem_breaks
        if period == "today":
            rows = [r for r in rows if r["date"] == today]
        elif period == "month":
            rows = [r for r in rows if r["date"].startswith(month)]

    total      = len(rows)
    z1         = sum(1 for r in rows if r["zone"] == 1)
    z2         = sum(1 for r in rows if r["zone"] == 2)
    total_mins = round(sum(r.get("display_mins", 0) for r in rows), 2)
    total_loss = round(sum(r.get("loss_rs", 0) for r in rows), 2)
    worst      = 1 if z1 >= z2 else 2

    return {
        "total":    total,
        "z1":       z1,
        "z2":       z2,
        "downtime": total_mins,   # already display-minutes
        "loss":     total_loss,
        "worst":    worst
    }

def get_log(limit=80):
    if mongo_ok:
        rows = list(breaks.find({}, {"_id":0}).sort("datetime_iso", -1).limit(limit))
    else:
        rows = list(reversed(_mem_breaks[-limit:]))

    return [{
        "zone":     r["zone"],
        "time":     r.get("real_time", ""),
        "date":     r.get("date", ""),
        "datetime": r.get("datetime_iso", ""),
        "downtime": r.get("display_mins", 0),
        "loss":     r.get("loss_rs", 0)
    } for r in rows]

# ── Sample data injector ───────────────────────
def inject_sample_data():
    """Injects sample breaks so judges see populated dashboard immediately"""
    if mongo_ok:
        if breaks.count_documents({}) > 0:
            return   # already has data
    elif len(_mem_breaks) > 0:
        return

    from datetime import timedelta
    import random
    rate = float(get_setting("rate", str(DEFAULT_RATE_PER_MIN)))
    base = datetime.now()
    samples = [
        (1, -90), (2, -75), (1, -60), (1, -45), (2, -30),
        (1, -20), (2, -10), (1, -5),
        (1, -1440-80), (2, -1440-50), (1, -1440-20),  # yesterday
        (2, -2880-60), (1, -2880-30),                  # 2 days ago
    ]
    for zone, mins_ago in samples:
        dt       = base + timedelta(minutes=mins_ago)
        dt_secs  = round(random.uniform(1.5, 4.0), 1)
        disp_m   = dt_secs if DEMO_MODE else dt_secs / 60.0
        loss_rs  = round(rate * disp_m, 2)
        doc = {
            "zone":         zone,
            "real_time":    dt.strftime("%H:%M:%S"),
            "date":         dt.strftime("%Y-%m-%d"),
            "datetime_iso": dt.isoformat(),
            "downtime_secs": dt_secs,
            "display_mins":  round(disp_m, 2),
            "loss_rs":       loss_rs
        }
        if mongo_ok:
            breaks.insert_one(doc)
        else:
            _mem_breaks.append(doc)
    print(f"✅ {len(samples)} sample breaks injected for demo")

# ═══════════════════════════════════════════════
# LIVE STATE
# ═══════════════════════════════════════════════
state = {
    "z1": "OK", "z2": "OK",
    "b1": 0,    "b2": 0,
    "vib": 0,
    "connected": False,
    "uptime": 0,
    "last_break_zone": 0,
    "last_break_time": "",
    "ts_connected": False
}
prev_z1 = "OK"
prev_z2 = "OK"
serial_queue = Queue()

# ═══════════════════════════════════════════════
# SERIAL READER — non-blocking
# ═══════════════════════════════════════════════
def serial_reader():
    while True:
        try:
            ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
            state["connected"] = True
            print(f"✅ ESP32 on {SERIAL_PORT}")
            while True:
                if ser.in_waiting:
                    try:
                        line = ser.readline().decode("utf-8", errors="ignore").strip()
                        if line:
                            serial_queue.put(line)
                    except Exception:
                        pass
                time.sleep(0.05)
        except Exception:
            state["connected"] = False
            time.sleep(3)

def serial_processor():
    global prev_z1, prev_z2
    t0 = time.time()
    while True:
        try:
            raw = serial_queue.get(timeout=1)
            state["uptime"] = int(time.time() - t0)
            print(f"↓ {raw}")
            parts = _parse(raw)

            if raw.startswith("BREAK,"):
                zone = int(parts.get("ZONE", "0"))
                if zone in [1, 2]:
                    log_break(zone)
                    state["last_break_zone"] = zone
                    state["last_break_time"] = datetime.now().strftime("%H:%M:%S")
                    state["b1"] = int(parts.get("B1", state["b1"]))
                    state["b2"] = int(parts.get("B2", state["b2"]))

            elif raw.startswith("RESTORE,"):
                zone = int(parts.get("ZONE", "0"))
                if zone == 1: state["z1"] = "OK"
                if zone == 2: state["z2"] = "OK"

            elif raw.startswith("ZONE1:"):
                new_z1 = parts.get("ZONE1", "OK")
                new_z2 = parts.get("ZONE2", "OK")
                if new_z1 == "BREAK" and prev_z1 == "OK":
                    log_break(1)
                    state["last_break_zone"] = 1
                    state["last_break_time"] = datetime.now().strftime("%H:%M:%S")
                if new_z2 == "BREAK" and prev_z2 == "OK":
                    log_break(2)
                    state["last_break_zone"] = 2
                    state["last_break_time"] = datetime.now().strftime("%H:%M:%S")
                prev_z1 = new_z1; prev_z2 = new_z2
                state["z1"]  = new_z1
                state["z2"]  = new_z2
                state["b1"]  = int(parts.get("B1", state["b1"]))
                state["b2"]  = int(parts.get("B2", state["b2"]))
                state["vib"] = int(parts.get("VIB", 0))

            elif raw.startswith("STARTUP"):
                state["connected"] = True

        except Empty:
            pass
        except Exception as e:
            print(f"Processor error: {e}")

def _parse(raw):
    result = {}
    for token in raw.split(","):
        if ":" in token:
            k, v = token.split(":", 1)
            result[k.strip()] = v.strip()
    return result

# ═══════════════════════════════════════════════
# THINGSPEAK
# ═══════════════════════════════════════════════
ts_cache = {"field1":0,"field2":0,"field3":0,"field4":0,"field5":0,"field6":0,"updated":""}

def fetch_thingspeak():
    while True:
        try:
            url = f"{TS_BASE_URL}/channels/{TS_CHANNEL_ID}/feeds/last.json?api_key={TS_READ_API}"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                d = r.json()
                for f in ["field1","field2","field3","field4","field5","field6"]:
                    ts_cache[f] = float(d.get(f) or 0)
                ts_cache["updated"] = d.get("created_at","")
                state["ts_connected"] = True
        except Exception:
            state["ts_connected"] = False
        time.sleep(20)

# ═══════════════════════════════════════════════
# FLASK ROUTES
# ═══════════════════════════════════════════════
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/state")
def api_state():
    rate_min = float(get_setting("rate", str(DEFAULT_RATE_PER_MIN)))
    dt_secs  = float(get_setting("downtime", "1"))
    disp_m   = dt_secs if DEMO_MODE else dt_secs / 60.0

    return jsonify({
        "live":       state,
        "today":      get_stats("today"),
        "month":      get_stats("month"),
        "total":      get_stats("all"),
        "rate_min":   rate_min,          # ₹ per display-minute
        "dt_display": round(disp_m, 2),  # displayed minutes
        "thingspeak": ts_cache,
        "ts_url":     f"https://thingspeak.com/channels/{TS_CHANNEL_ID}",
        "demo_mode":  DEMO_MODE,
        "mongo_ok":   mongo_ok,
        "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })

@app.route("/api/log")
def api_log():
    return jsonify(get_log())

@app.route("/api/settings", methods=["POST"])
def api_settings():
    d = request.json
    if "rate" in d:
        set_setting("rate", float(d["rate"]))
    if "downtime" in d:
        # Frontend sends display-minutes; store as seconds
        disp_m = float(d["downtime"])
        real_s = disp_m if DEMO_MODE else disp_m * 60.0
        set_setting("downtime", real_s)
    return jsonify({"ok": True})

@app.route("/api/reset", methods=["POST"])
def api_reset():
    if mongo_ok:
        breaks.delete_many({})
    else:
        _mem_breaks.clear()
    state["b1"] = 0; state["b2"] = 0
    state["last_break_zone"] = 0; state["last_break_time"] = ""
    print("🗑 All break data reset")
    return jsonify({"ok": True})

# ── Manual break trigger for demo/testing ─────
@app.route("/api/manual_break/<int:zone>", methods=["POST"])
def manual_break(zone):
    """Allows triggering a break from dashboard for demo"""
    if zone in [1, 2]:
        log_break(zone)
        state[f"z{zone}"] = "BREAK"
        state["last_break_zone"] = zone
        state["last_break_time"] = datetime.now().strftime("%H:%M:%S")
        state[f"b{zone}"] += 1
    return jsonify({"ok": True})

@app.route("/api/manual_restore/<int:zone>", methods=["POST"])
def manual_restore(zone):
    if zone in [1, 2]:
        state[f"z{zone}"] = "OK"
    return jsonify({"ok": True})

# ═══════════════════════════════════════════════
# START
# ═══════════════════════════════════════════════
if __name__ == "__main__":
    ensure_defaults()
    inject_sample_data()
    threading.Thread(target=serial_reader,    daemon=True).start()
    threading.Thread(target=serial_processor, daemon=True).start()
    threading.Thread(target=fetch_thingspeak, daemon=True).start()
    print("=" * 55)
    print("🚀 YarnGuard  →  http://localhost:5000")
    print(f"📡 Serial   : {SERIAL_PORT} @ {BAUD_RATE}")
    print(f"☁  Mongo    : {'Connected' if mongo_ok else 'Memory mode'}")
    print(f"🎭 Demo Mode: {'ON — 1 sec = 1 min display' if DEMO_MODE else 'OFF'}")
    print("=" * 55)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)

    