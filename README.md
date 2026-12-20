# LifeLink SOS: One-Tap Emergency Care That Saves Crash Victims

**IIT Madras Road Safety Hackathon 2027 (PanIIT + CoERS)**
**Challenge 3: Emergency Care that Saves Crash Victims**

LifeLink SOS adds an **SOS Accident option to the phone power-button menu**. With one tap and a 5-second cancel countdown, the accident alert and live location reach the **police, the ambulance and the nearest hospital at the same time**.

> This is a working **prototype**. The power menu is simulated on a web page, and police/ambulance alerts are simulated on a dashboard. See [Limitations](#limitations-and-honest-notes).

---

## 1. Theme and problem

After a serious crash, the first hour (the "golden hour") decides who survives. Today:

- Bystanders hesitate, or nobody is present (night, highway, rural roads).
- The location is described by voice ("near the petrol bunk"), so ambulances lose time searching.
- Police, ambulance and hospital are called separately and repeat the same questions.
- The hospital learns about the patient only at arrival.
- City-wide camera systems are too costly to cover every road.

## 2. Our solution

A software-only trigger that uses what people already carry, a smartphone:

1. Press the power button, tap **SOS Accident**.
2. A **5-second countdown** starts (large **Cancel** button prevents false alarms).
3. The phone sends the **GPS location**, an optional emergency profile (name, blood group, contact) and the number injured.
4. The server finds the **nearest hospital, police station and ambulance base**, and creates **one shared incident**.
5. The **responder dashboard** shows the alert on a live map; responders update the status (Received, Dispatched, Reached, Hospital Ready, Closed).
6. The phone shows live status. If there is no internet, it offers an **SMS fallback** with a map link.

## 3. How it works

```
Phone page (HTML/JS)  --POST /api/sos-->  Flask server  -->  SQLite
   power menu, 5s countdown,                 validate, merge duplicates,   incidents, places,
   GPS, SMS fallback                         nearest hospital/police/       audit_log
                                             ambulance (Haversine)
                                                  |
                                                  v
                                    Responder dashboard (Leaflet map,
                                    status buttons, Chart.js analytics)
```

Key rules in the code:

| Rule | Value |
|---|---|
| Cancel window | 5 seconds (`COUNTDOWN_SECONDS` in `static/phone.js`) |
| Duplicate merge | alerts within 100 m and 10 minutes become one incident (`DEDUP_KM`, `DEDUP_MINUTES` in `app.py`) |
| Status flow | Received, Dispatched, Reached, Hospital Ready, Closed (or False Alarm early on) |
| Input safety | coordinates validated, text lengths limited, UI uses `textContent` (no HTML injection) |

## 4. Setup and run (Windows + VS Code)

Requirements: **Python 3.10 or newer** (tick "Add Python to PATH" when installing) and an internet connection for the map tiles and CDN libraries.

**Option A: one click**
Double-click `run.bat` (creates the virtual environment, installs libraries, starts the server).

**Option B: manual (VS Code terminal)**
```powershell
cd lifelink-sos
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
If PowerShell blocks activation, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Then open:

| Page | URL |
|---|---|
| Phone screen | http://127.0.0.1:5000/ |
| Responder dashboard | http://127.0.0.1:5000/dashboard |

**Try it:** open both pages side by side, click the power button on the phone, tap SOS Accident, wait 5 seconds, then watch the red pin appear on the dashboard. Use the status buttons to move the alert forward.

**Run the tests**
```powershell
python -m pytest -q
```

## 5. Project structure

```
lifelink-sos/
|-- app.py                 Flask server, pages and REST API
|-- database.py            SQLite tables and demo-data loader
|-- utils.py               Haversine distance, nearest place, validation
|-- analytics.py           Dashboard numbers (Pandas)
|-- requirements.txt       Python libraries
|-- run.bat                One-click start for Windows
|-- data/places_seed.csv   DEMO hospitals, police stations, ambulance bases
|-- templates/             phone.html, dashboard.html
|-- static/                style.css, phone.js, dashboard.js
|-- tests/                 pytest tests (distance logic and API)
|-- docs/                  demo script, architecture, screenshots/
`-- README.md
```

## 6. Data and components

**Tech stack (all free, no paid APIs):** Python, Flask, SQLite, Pandas, HTML/CSS/JavaScript, Bootstrap 5, Leaflet + OpenStreetMap, Chart.js.

**Demo data:** `data/places_seed.csv` holds 12 **demo** places around Coimbatore (6 hospitals, 3 police stations, 3 ambulance bases). Names and coordinates are **approximate and for demonstration only**. Replace them with verified data for any real use.

**Database tables**

| Table | Main fields |
|---|---|
| `places` | id, name, type (hospital/police/ambulance), lat, lon, phone |
| `incidents` | id, created_at, updated_at, lat, lon, accuracy, victim_name, blood_group, contact, injured, status, hospital_id, police_id, ambulance_id, hospital_km, report_count |
| `audit_log` | id, incident_id, at, actor, action, detail |

**API**

| Method and path | Purpose |
|---|---|
| `POST /api/sos` | Create an alert. Body: `lat`, `lon` (required), `accuracy`, `name`, `blood_group`, `contact`, `injured` (`1`, `2-3`, `4+`, `unknown`) |
| `GET /api/incidents` | All incidents plus allowed status changes |
| `GET /api/incidents/<id>` | One incident |
| `POST /api/incidents/<id>/status` | Body: `status` (must be an allowed next step) |
| `GET /api/incidents/<id>/audit` | Audit history of one incident |
| `GET /api/places` | Hospital, police and ambulance directory |
| `GET /api/analytics` | Totals, status counts, alerts per hour, average minutes to reach |
| `POST /api/reset` | Clear incidents (demo helper) |
| `GET /health` | Server check |

## 7. Results

| Check | Result |
|---|---|
| Automated tests (`pytest`) | **17 passed** (distance logic, validation, duplicate merge, status flow, audit log, analytics, reset) |
| End-to-end demo | SOS trigger, countdown, cancel, GPS or demo location, nearest responders, live dashboard, status updates, SMS fallback screen |

Add your own screenshots to `docs/screenshots/` and list them here:

- `docs/screenshots/phone_sos.png` (power menu and countdown)
- `docs/screenshots/dashboard_alert.png` (map with red pin and hospital)
- `docs/screenshots/analytics.png` (charts)

## 8. Demo and pitch links

- Demo video: *add link here*
- Pitch deck: *add link here*
- Idea document (PDF): *add link here*
- Demo script: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)
- Architecture notes: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Limitations and honest notes

- A normal app **cannot add an item to the system power menu**. That needs the phone maker or the Android/iOS platform. Many phones already have a built-in emergency SOS shortcut, so a real rollout would **connect to those triggers** and partner with manufacturers.
- Police and ambulance alerts are **simulated** on the dashboard. A real launch needs agreements with emergency services (for example the 108 service) and a real SMS or push gateway (see `SMS_NUMBER` in `static/phone.js`).
- The dashboard has **no login** because it is a demo. A real system needs authentication, HTTPS, rate limiting and secure storage of personal data.
- Location and health details are personal data. Collect only what is needed, share only for emergency response, and follow applicable privacy law.
- Distances are straight-line (Haversine), not road distance or live traffic.
- Map tiles and CDN libraries need an internet connection.

## Future work

- Android app with quick-settings tile and shortcut trigger; automatic crash detection from the phone's accelerometer.
- Real SMS and push alerts; integration with ambulance control rooms.
- Road-distance routing and ETA; Tamil voice prompts.
- Black-spot heat map from stored incidents.

## Team

- **Dhiyanesh T K**, V.S.B. College of Engineering Technical Campus, Coimbatore
- *Add other team members here*

---
**தமிழ் சுருக்கம்:** விபத்து நேரத்தில் ஒரே தட்டலில் இருப்பிடத்துடன் காவல்துறை, ஆம்புலன்ஸ், அருகிலுள்ள மருத்துவமனைக்கு ஒரே நேரத்தில் எச்சரிக்கை அனுப்பும் முன்மாதிரி அமைப்பு இது.
