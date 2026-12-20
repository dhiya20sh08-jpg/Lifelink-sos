"""LifeLink SOS: Flask server.

Run:  python app.py
Phone screen : http://127.0.0.1:5000/
Dashboard    : http://127.0.0.1:5000/dashboard
"""
from contextlib import closing

from flask import Flask, jsonify, render_template, request

from analytics import STATUSES, build_analytics
from database import DEFAULT_DB, clear_incidents, connect, init_db
from utils import haversine, nearest, now_iso, parse_iso, valid_coords
from datetime import datetime

DEDUP_KM = 0.1        # alerts within 100 m ...
DEDUP_MINUTES = 10    # ... and 10 minutes are merged into one incident
INJURED_CHOICES = {"1", "2-3", "4+", "unknown"}
TRANSITIONS = {
    "Received": ["Dispatched", "False Alarm"],
    "Dispatched": ["Reached", "False Alarm"],
    "Reached": ["Hospital Ready", "Closed"],
    "Hospital Ready": ["Closed"],
    "Closed": [],
    "False Alarm": [],
}


def clean(value, max_len):
    return str(value).strip()[:max_len] if value else ""


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or DEFAULT_DB
    init_db(app.config["DB_PATH"])

    def db():
        return connect(app.config["DB_PATH"])

    def place_dict(conn, place_id):
        if not place_id:
            return None
        row = conn.execute(
            "SELECT id, name, type, lat, lon, phone FROM places WHERE id = ?", (place_id,)
        ).fetchone()
        return dict(row) if row else None

    def incident_dict(conn, row):
        d = dict(row)
        d["hospital"] = place_dict(conn, d.pop("hospital_id"))
        d["police"] = place_dict(conn, d.pop("police_id"))
        d["ambulance"] = place_dict(conn, d.pop("ambulance_id"))
        d["map_link"] = (
            f"https://www.openstreetmap.org/?mlat={d['lat']}&mlon={d['lon']}"
            f"#map=17/{d['lat']}/{d['lon']}"
        )
        return d

    def log(conn, incident_id, actor, action, detail=""):
        conn.execute(
            "INSERT INTO audit_log (incident_id, at, actor, action, detail) VALUES (?,?,?,?,?)",
            (incident_id, now_iso(), actor, action, detail),
        )

    # ---------- pages ----------
    @app.get("/")
    def phone_page():
        return render_template("phone.html")

    @app.get("/dashboard")
    def dashboard_page():
        return render_template("dashboard.html")

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    # ---------- API ----------
    @app.get("/api/places")
    def places():
        with closing(db()) as conn:
            rows = conn.execute("SELECT id, name, type, lat, lon, phone FROM places").fetchall()
            return jsonify([dict(r) for r in rows])

    @app.post("/api/sos")
    def sos():
        data = request.get_json(silent=True) or {}
        try:
            lat, lon = float(data.get("lat")), float(data.get("lon"))
        except (TypeError, ValueError):
            return jsonify(error="lat and lon are required numbers"), 400
        if not valid_coords(lat, lon):
            return jsonify(error="lat/lon out of range"), 400
        try:
            accuracy = float(data["accuracy"]) if data.get("accuracy") is not None else None
        except (TypeError, ValueError):
            accuracy = None
        injured = data.get("injured") if data.get("injured") in INJURED_CHOICES else "unknown"
        name = clean(data.get("name"), 60)
        blood = clean(data.get("blood_group"), 5)
        contact = clean(data.get("contact"), 20)
        now = datetime.now()

        with closing(db()) as conn:
            # Merge duplicate alerts for the same crash
            active = conn.execute(
                "SELECT * FROM incidents WHERE status NOT IN ('Closed','False Alarm')"
            ).fetchall()
            for r in active:
                age = (now - parse_iso(r["created_at"])).total_seconds()
                if age <= DEDUP_MINUTES * 60 and haversine(lat, lon, r["lat"], r["lon"]) <= DEDUP_KM:
                    conn.execute(
                        "UPDATE incidents SET report_count = report_count + 1, updated_at = ? WHERE id = ?",
                        (now_iso(), r["id"]),
                    )
                    log(conn, r["id"], "phone", "duplicate_merged", f"lat={lat}, lon={lon}")
                    conn.commit()
                    row = conn.execute("SELECT * FROM incidents WHERE id = ?", (r["id"],)).fetchone()
                    return jsonify(merged=True, incident=incident_dict(conn, row)), 200

            def pick(kind):
                rows = conn.execute("SELECT * FROM places WHERE type = ?", (kind,)).fetchall()
                return nearest(lat, lon, rows)

            hospital, hospital_km = pick("hospital")
            police, _ = pick("police")
            ambulance, _ = pick("ambulance")
            stamp = now_iso()
            cur = conn.execute(
                """INSERT INTO incidents
                   (created_at, updated_at, lat, lon, accuracy, victim_name, blood_group, contact,
                    injured, status, hospital_id, police_id, ambulance_id, hospital_km)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (stamp, stamp, lat, lon, accuracy, name, blood, contact, injured, "Received",
                 hospital["id"] if hospital else None,
                 police["id"] if police else None,
                 ambulance["id"] if ambulance else None,
                 round(hospital_km, 2) if hospital_km is not None else None),
            )
            incident_id = cur.lastrowid
            log(conn, incident_id, "phone", "created", f"lat={lat}, lon={lon}, injured={injured}")
            conn.commit()
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            return jsonify(merged=False, incident=incident_dict(conn, row)), 201

    @app.get("/api/incidents")
    def incidents():
        with closing(db()) as conn:
            rows = conn.execute("SELECT * FROM incidents ORDER BY id DESC").fetchall()
            return jsonify(incidents=[incident_dict(conn, r) for r in rows], transitions=TRANSITIONS)

    @app.get("/api/incidents/<int:incident_id>")
    def incident_detail(incident_id):
        with closing(db()) as conn:
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            if not row:
                return jsonify(error="incident not found"), 404
            return jsonify(incident_dict(conn, row))

    @app.post("/api/incidents/<int:incident_id>/status")
    def update_status(incident_id):
        data = request.get_json(silent=True) or {}
        new_status = data.get("status")
        if new_status not in STATUSES:
            return jsonify(error="unknown status"), 400
        with closing(db()) as conn:
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            if not row:
                return jsonify(error="incident not found"), 404
            if new_status not in TRANSITIONS[row["status"]]:
                return jsonify(error=f"cannot change {row['status']} to {new_status}"), 400
            conn.execute(
                "UPDATE incidents SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now_iso(), incident_id),
            )
            log(conn, incident_id, "dashboard", f"status:{new_status}", f"from {row['status']}")
            conn.commit()
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            return jsonify(incident_dict(conn, row))

    @app.get("/api/incidents/<int:incident_id>/audit")
    def audit(incident_id):
        with closing(db()) as conn:
            rows = conn.execute(
                "SELECT at, actor, action, detail FROM audit_log WHERE incident_id = ? ORDER BY id",
                (incident_id,),
            ).fetchall()
            return jsonify([dict(r) for r in rows])

    @app.get("/api/analytics")
    def analytics():
        with closing(db()) as conn:
            return jsonify(build_analytics(conn))

    @app.post("/api/reset")
    def reset():
        """Clear all incidents (demo helper). Hospital directory is kept."""
        with closing(db()) as conn:
            clear_incidents(conn)
            conn.commit()
        return jsonify(status="cleared")

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
