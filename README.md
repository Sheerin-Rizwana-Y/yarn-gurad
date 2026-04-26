# 🧵 YarnGuard — Real-Time Yarn Break Detection System


---

## 📌 Table of Contents

- [Problem Statement](#-problem-statement)
- [Our Solution](#-our-solution)
- [Project Structure](#-project-structure)
- [System Architecture](#-system-architecture)
- [Hardware Components](#-hardware-components)
- [Circuit Connections](#-circuit-connections)
- [How to Run](#-how-to-run)
- [Dashboard Features](#-dashboard-features)
- [ThingSpeak Cloud Setup](#-thingspeak-cloud-setup)
- [Future Scope](#-future-scope)
- [Presented At](#-presented-at)

---

## 🔴 Problem Statement

India has **5.63 lakh power looms** operating in Tamil Nadu alone — across Coimbatore, Tirupur, and Karur. Every loom experiences **50 to 150 yarn breaks per shift**.

| Current Reality | Impact |
|---|---|
| Workers detect breaks visually by patrolling | 30–40% of breaks go undetected for minutes |
| No sensor or alert system on most looms | Workers cover too many machines at once |
| No digital data collected on break frequency | Mill owners cannot identify which machine fails most |
| Maintenance is always reactive | Losses compound daily with no visibility |
| Night shift fatigue | Detection rate drops further after midnight |

> **Existing solutions like Uster Technologies (Switzerland) cost ₹10–50 Lakhs per machine — completely unaffordable for 95% of Indian SME mills.**

---

## ✅ Our Solution

**YarnGuard** is an ESP32-based embedded IoT prototype that:

- 🔴 Detects yarn breaks in **real time** using FC-51 IR obstacle sensors
- 🔊 Triggers **instant buzzer + LED alerts** at the exact zone of the break
- 📊 Streams live data to **ThingSpeak Cloud** — viewable on any phone, anywhere
- 💻 Displays zone status, break counts, and **₹ production loss** on a Flask dashboard
- 🗄️ Logs every break with **timestamp, zone, downtime, and ₹ loss** for daily/monthly analytics
- ☁️ Works **offline too** — local-first architecture with cloud as enhancement

> **Entire 2-zone prototype built for under ₹1,500.**

---

## 📁 Project Structure

```
YarnGuard/
│
├── 📁 YARN_ESPCODE/
│   └── 📄 yarn_break.ino           ← ESP32 firmware
│                                      • Reads IR + vibration sensors
│                                      • Controls LEDs and buzzer
│                                      • Sends serial data to Flask
│                                      • Pushes to ThingSpeak via WiFi
│
├── 📁 Yarnguard_dashboard/
│   ├── 📁 templates/
│   │   └── 📄 index.html           ← Flask HTML dashboard
│   │                                  • Live zone status cards
│   │                                  • Break log table
│   │                                  • ₹ loss analytics
│   │                                  • ThingSpeak cloud panel
│   │                                  • Tamil / English toggle
│   │
│   ├── 📄 app.py                   ← Flask backend server
│   │                                  • Non-blocking serial reader
│   │                                  • SQLite break event logger
│   │                                  • ThingSpeak API integration
│   │                                  • REST API for dashboard
│   │
│   ├── 📄 test_mango.py            ← Serial port test utility
│   │                                  • Run this first to verify
│   │                                    ESP32 is sending data correctly
│   │                                    before starting full dashboard
│   │
│   ├── 📄 .env                     ← Environment variables
│   │                                  • Serial port, API keys
│   │                                  • ⚠️ Add to .gitignore
│   │
│   └── 📄 yarnguard.db             ← SQLite database (auto-created)
│                                      • All break event records
│                                      • Do not edit manually
│
├── 🖼️  Yarn_prototype.png           ← Breadboard prototype photo
├── 🖼️  Working of Yarn Guard.png    ← System working diagram
└── 📄  README.md                    ← This file
```

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  YarnGuard — Data Flow                  │
└─────────────────────────────────────────────────────────┘

  ┌─────────────────── HARDWARE ───────────────────────┐
  │                                                     │
  │  FC-51 IR Sensor Zone 1 (GPIO 13) ──→ ┐            │
  │  FC-51 IR Sensor Zone 2 (GPIO 14) ──→ │            │
  │  SW-420 Vibration Sensor (GPIO 32) ─→ │  ESP32     │
  │  Red  LED × 2 (GPIO 25, 33)       ←── │  Dev       │
  │  Green LED × 2 (GPIO 18, 19)      ←── │  Module    │
  │  Active Buzzer (GPIO 26)          ←── ┘            │
  └─────────────────────────────────────────────────────┘
              │ USB Serial (115200 baud)
              │ Format: ZONE1:BREAK,ZONE2:OK,B1:2,B2:0,VIB:1
              ▼
  ┌─────────────────── LOCAL ──────────────────────────┐
  │  Yarnguard_dashboard/app.py (Flask)                │
  │  • Reads serial port via non-blocking thread       │
  │  • Logs breaks → yarnguard.db (SQLite)             │
  │  • Calculates ₹ loss per break                     │
  │  • Fetches ThingSpeak data every 20 seconds        │
  │  • Serves dashboard at http://localhost:5000        │
  └─────────────────────────────────────────────────────┘
              │ Browser (updates every 1 second)
              ▼
  ┌─────────────────── DASHBOARD ──────────────────────┐
  │  templates/index.html                              │
  │  • Live zone cards (GREEN / RED pulsing)           │
  │  • Break frequency chart                           │
  │  • Today / Month / All Time analytics              │
  │  • ThingSpeak live panel                           │
  │  • Tamil and English language support              │
  └─────────────────────────────────────────────────────┘
              │ WiFi (every 16 seconds)
              ▼
  ┌─────────────────── CLOUD ──────────────────────────┐
  │  ThingSpeak Channel 3334300                        │
  │  Field 1 → Zone 1 Status  (0=OK, 1=BREAK)         │
  │  Field 2 → Zone 2 Status  (0=OK, 1=BREAK)         │
  │  Field 3 → Zone 1 Break Count                     │
  │  Field 4 → Zone 2 Break Count                     │
  │  Field 5 → Total ₹ Production Loss                │
  │  Field 6 → Vibration (0=No, 1=Yes)                │
  │  Public URL: thingspeak.com/channels/3334300       │
  └─────────────────────────────────────────────────────┘
```

---

## 🔧 Hardware Components

| # | Component | Qty | Cost (₹) | Purpose |
|---|---|---|---|---|
| 1 | ESP32 Dev Module (38-pin) | 1 | ₹400 | Microcontroller + WiFi |
| 2 | FC-51 IR Obstacle Sensor | 2 | ₹80 | Yarn presence detection |
| 3 | SW-420 Vibration Sensor | 1 | ₹50 | Secondary break confirmation |
| 4 | Active Buzzer | 1 | ₹30 | Audio alert on break |
| 5 | Red LED 5mm | 2 | ₹10 | Break indicator per zone |
| 6 | Green LED 5mm | 2 | ₹10 | Running indicator per zone |
| 7 | 220Ω Resistor | 4 | ₹8 | Current limiting for LEDs |
| 8 | 16×2 LCD + I2C Module | 1 | ₹180 | On-device status display |
| 9 | Full-size Breadboard | 1 | ₹80 | Prototype connections |
| 10 | Jumper Wires (M-M + M-F) | 1 pack | ₹60 | All wiring |
| 11 | USB A to Micro-B Cable | 1 | ₹80 | ESP32 to laptop |
| — | **TOTAL** | — | **~₹988** | Full 2-zone prototype |

---

## 🔌 Circuit Connections

| Component | Pin | ESP32 GPIO | Wire Color |
|---|---|---|---|
| IR Sensor Z1 | VCC | 3.3V | Red |
| IR Sensor Z1 | GND | GND | Black |
| IR Sensor Z1 | OUT | **GPIO 13** | Green |
| IR Sensor Z2 | VCC | 3.3V | Red |
| IR Sensor Z2 | GND | GND | Black |
| IR Sensor Z2 | OUT | **GPIO 14** | Yellow |
| Vibration SW-420 | VCC | 3.3V | Red |
| Vibration SW-420 | GND | GND | Black |
| Vibration SW-420 | DO | **GPIO 32** | Orange |
| Red LED Zone 1 | + (long leg) | **GPIO 25** → 220Ω | Blue |
| Red LED Zone 2 | + (long leg) | **GPIO 33** → 220Ω | Blue |
| Green LED Zone 1 | + (long leg) | **GPIO 18** → 220Ω | White |
| Green LED Zone 2 | + (long leg) | **GPIO 19** → 220Ω | White |
| All LEDs | − (short leg) | GND | Black |
| Buzzer | + (positive) | **GPIO 26** | Orange |
| Buzzer | − (negative) | GND | Black |
| LCD I2C | SDA | **GPIO 21** | Purple |
| LCD I2C | SCL | **GPIO 22** | Purple |
| LCD I2C | VCC | **VIN (5V)** ⚠️ | Red |
| LCD I2C | GND | GND | Black |

> ⚠️ **LCD must connect to VIN (5V), NOT 3.3V — or it will not light up**
> ⚠️ **GPIO 34 and 35 are INPUT-ONLY — never use them for LED or buzzer output**

---

## 🚀 How to Run

### Step 1 — Upload Firmware (yarn_break.ino)

**Install Arduino IDE board support:**

`File → Preferences → Additional Board URLs → paste:`
```
https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
```
`Tools → Board → Boards Manager → Search "esp32" → Install`

**Install required library:**

`Tools → Manage Libraries → Search "LiquidCrystal I2C" → Install (by Frank de Brabander)`

**Edit credentials in yarn_break.ino:**
```cpp
const char* ssid     = "YOUR_WIFI_NAME";
const char* password = "YOUR_WIFI_PASSWORD";
const char* tsApiKey = "YOUR_THINGSPEAK_WRITE_API_KEY";
```

**Upload:**
- `Tools → Board → ESP32 Dev Module`
- `Tools → Port → COM3` (check Device Manager for your port)
- Click **Upload**

---

### Step 2 — Set Up Environment

Create `.env` inside `Yarnguard_dashboard/`:
```env
SERIAL_PORT=COM3
TS_CHANNEL_ID=3334300
TS_READ_API=YOUR_THINGSPEAK_READ_API_KEY
```

---

### Step 3 — Test Serial Connection First

```bash
cd Yarnguard_dashboard
python test_mango.py
```

Expected output:
```
ZONE1:OK,ZONE2:OK,B1:0,B2:0,VIB:0
ZONE1:OK,ZONE2:OK,B1:0,B2:0,VIB:0
```

If you see this → proceed to Step 4

---

### Step 4 — Run Flask Dashboard

```bash
pip install flask pyserial requests python-dotenv
cd Yarnguard_dashboard
python app.py
```

Open browser:
```
http://localhost:5000
```

CMD should show:
```
✅ Database ready — yarnguard.db
✅ ESP32 connected on COM3
↓ ZONE1:OK,ZONE2:OK,B1:0,B2:0,VIB:0
☁  ThingSpeak synced
```

---

### Troubleshooting

| Problem | Solution |
|---|---|
| `Serial port not found` | Check Device Manager → update COM port in `.env` |
| `LCD not displaying` | Run I2C scanner sketch — address may be `0x3F` not `0x27` |
| `Dashboard shows NOT CONNECTED` | Confirm `app.py` is running, check COM port |
| `ThingSpeak not updating` | Check WiFi credentials in `yarn_break.ino` |
| `LEDs always RED` | Set `IR_INVERTED = true` in firmware and re-upload |
| `Zones always show OK` | Check IR sensor VCC is on 3.3V not 5V |

---

## 📊 Dashboard Features

| Feature | Description |
|---|---|
| 🔴 Live Zone Cards | Real-time status with pulsing red animation on break |
| 📈 Break Frequency Chart | Bar chart per zone — updates every second |
| ⏱️ Downtime Counter | Minutes lost — auto-calculated per break event |
| 💰 Production Loss ₹ | Rate (₹/min) × downtime — adjustable in settings |
| 📅 Period Filter | Today / This Month / All Time tabs |
| 📋 Live Break Log | Full log — date, time, zone, downtime, ₹ loss |
| ☁️ ThingSpeak Panel | All 6 live cloud fields + link to public chart |
| 🌐 Tamil / English | Complete language toggle — full Tamil UI |
| ⚙️ Settings | Adjust ₹/min rate and downtime per break |
| 🗑️ Reset | Clear all data with one click confirmation |

---

## ☁️ ThingSpeak Cloud Setup

1. Sign up free at [thingspeak.mathworks.com](https://thingspeak.mathworks.com)
2. Create channel with **6 fields:**

| Field | Name |
|---|---|
| Field 1 | Zone1_Status |
| Field 2 | Zone2_Status |
| Field 3 | Zone1_BreakCount |
| Field 4 | Zone2_BreakCount |
| Field 5 | Total_Loss_Rs |
| Field 6 | Vibration |

3. Enable **Make Public** → Save
4. `API Keys` tab → copy **Write API Key** → paste in `yarn_break.ino`
5. Copy **Channel ID** → paste in `.env`

---

## 🔮 Future Scope

- 🤖 **ML Predictive Model** — predict zone failure from vibration time-series
- 📱 **GSM/4G SMS Alert** — notify supervisor without WiFi
- 🔬 **Industrial Sensors** — Pepperl+Fuchs IP67 photoelectric sensors
- 📡 **50+ Zone Scale** — I2C multiplexer, one ESP32 per 8 zones
- ☁️ **Enterprise Cloud** — AWS IoT / Azure IoT Hub
- 📊 **ERP Integration** — auto-update production records
- ☀️ **Solar Power** — standalone for off-grid mills

---

## 🏆 Presented At

> **CAREXPO'26** — Open House Project Expo
> Care College of Engineering, Tamil Nadu
> 📅 11th April 2026
> 🏛️ Department of Artificial Intelligence & Data Science

---

## 📄 License

This project is open source under the [MIT License](LICENSE).

---

<div align="center">

**Built with ❤️ for Tamil Nadu's textile industry**

*"95% of Indian SME mills have zero electronic monitoring. YarnGuard changes that."*

⭐ **Star this repo if you found it useful!**

</div>