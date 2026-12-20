"""SQLite setup for LifeLink SOS: tables, connection helper, demo data seeding."""
import csv
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(BASE_DIR, "lifelink.db")
SEED_CSV = os.path.join(BASE_DIR, "data", "places_seed.csv")

SCHEMA = """
CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('hospital','police','ambulance')),
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    phone TEXT
);
CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    accuracy REAL,
    victim_name TEXT,
    blood_group TEXT,
    contact TEXT,
    injured TEXT DEFAULT 'unknown',
    status TEXT NOT NULL DEFAULT 'Received',
    hospital_id INTEGER,
    police_id INTEGER,
    ambulance_id INTEGER,
    hospital_km REAL,
    report_count INTEGER NOT NULL DEFAULT 1,
    source TEXT DEFAULT 'app'
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id INTEGER NOT NULL,
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT
);
"""


def connect(path=DEFAULT_DB):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def seed_places(conn):
    """Load demo hospitals, police stations and ambulance bases if the table is empty."""
    if conn.execute("SELECT COUNT(*) FROM places").fetchone()[0] > 0:
        return
    with open(SEED_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            conn.execute(
                "INSERT INTO places (name, type, lat, lon, phone) VALUES (?,?,?,?,?)",
                (row["name"], row["type"], float(row["lat"]), float(row["lon"]), row["phone"]),
            )


def init_db(path=DEFAULT_DB):
    conn = connect(path)
    conn.executescript(SCHEMA)
    seed_places(conn)
    conn.commit()
    conn.close()


def clear_incidents(conn):
    conn.execute("DELETE FROM incidents")
    conn.execute("DELETE FROM audit_log")
    conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('incidents','audit_log')")
