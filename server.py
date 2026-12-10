
import os
import sqlite3
import hmac
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from flask import Flask, request, jsonify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)

API_KEY = os.getenv("API_KEY", "")
DEVICE_ID = os.getenv("DEVICE_ID", "PRISON_CELL_ESP32_01")
DATABASE_PATH = os.getenv("DATABASE_PATH", "prison_cell_iot.db")
if not os.path.isabs(DATABASE_PATH):
    DATABASE_PATH = os.path.join(BASE_DIR, DATABASE_PATH)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

if not API_KEY:
    raise RuntimeError("API_KEY is missing from .env")

def now():
    return datetime.now(timezone.utc).isoformat()

def db():
    connection = sqlite3.connect(DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection

def initialise_database():
    with db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            device_id TEXT NOT NULL,
            sensor TEXT NOT NULL,
            sensor_state TEXT NOT NULL,
            detected INTEGER NOT NULL,
            buzzer_active INTEGER NOT NULL,
            rssi INTEGER,
            event TEXT
        );

        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            device_name TEXT,
            status TEXT,
            last_seen TEXT,
            sensor TEXT,
            location TEXT,
            rssi INTEGER
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT UNIQUE,
            timestamp TEXT NOT NULL,
            device_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            description TEXT,
            status TEXT
        );

        CREATE TABLE IF NOT EXISTS system_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            device_id TEXT,
            operation TEXT,
            result TEXT,
            details TEXT
        );
        """)

def log_event(operation, result, details, device_id=DEVICE_ID):
    with db() as connection:
        connection.execute("""
            INSERT INTO system_logs
            (timestamp, device_id, operation, result, details)
            VALUES (?, ?, ?, ?, ?)
        """, (now(), device_id, operation, result, str(details)))

def send_telegram(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False, "Telegram credentials not configured"

    url = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    )

    try:
        response = requests.post(
            url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message
            },
            timeout=10
        )
        if response.status_code != 200:
            return False, f"Telegram returned HTTP {response.status_code}"

        result = response.json()
        if not result.get("ok"):
            return False, "Telegram rejected the message"

        return True, "Telegram notification sent"

    except requests.RequestException as error:
        # Avoid logging the request URL: Telegram bot URLs contain the token.
        return False, f"Telegram request failed ({type(error).__name__})"
    except ValueError:
        return False, "Telegram returned an unreadable response"

def get_previous_detection(device_id):
    with db() as connection:
        row = connection.execute("""
            SELECT detected FROM readings
            WHERE device_id = ?
            ORDER BY id DESC LIMIT 1
        """, (device_id,)).fetchone()

    return bool(row["detected"]) if row else False

def process_telemetry(data):
    device_id = str(data.get("device_id", DEVICE_ID))
    timestamp = now()

    detected = bool(data.get("detected", False))
    buzzer_active = bool(data.get("buzzer_active", False))
    sensor_state = str(data.get("sensor_state", "UNKNOWN"))
    rssi = data.get("rssi")
    event = str(data.get("event", "heartbeat"))

    previous = get_previous_detection(device_id)
    new_detection = detected and not previous
    cleared = not detected and previous

    with db() as connection:
        connection.execute("""
            INSERT INTO readings (
                timestamp, device_id, sensor, sensor_state,
                detected, buzzer_active, rssi, event
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            timestamp,
            device_id,
            "Flying-Fish IR",
            sensor_state,
            int(detected),
            int(buzzer_active),
            rssi,
            event
        ))

        connection.execute("""
            INSERT INTO devices (
                device_id, device_name, status, last_seen,
                sensor, location, rssi
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                status = excluded.status,
                last_seen = excluded.last_seen,
                rssi = excluded.rssi
        """, (
            device_id,
            "Prison Cell Alarm ESP32",
            "Online",
            timestamp,
            "Flying-Fish IR",
            "Prison cell entrance",
            rssi
        ))

    if new_detection:
        event_id = str(uuid.uuid4())
        description = "Object detected by the IR sensor"

        with db() as connection:
            connection.execute("""
                INSERT INTO alerts (
                    event_id, timestamp, device_id,
                    event_type, description, status
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                event_id, timestamp, device_id,
                "Detection", description, "Recorded"
            ))

        telegram_ok, telegram_message = send_telegram(
            "PRISON CELL ALARM\n\n"
            "Object detected by the IR sensor.\n"
            f"Device: {device_id}\n"
            f"Time: {timestamp}"
        )
        log_event("Telegram notification",
                  "success" if telegram_ok else "failed",
                  telegram_message, device_id)

    if cleared:
        log_event(
            "Sensor area cleared",
            "success",
            "IR sensor returned to clear state",
            device_id
        )

    return {
        "success": True,
        "new_detection": new_detection,
        "cleared": cleared,
        "timestamp": timestamp
    }

@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "online",
        "service": "Prison Cell Alarm API",
        "timestamp": now()
    })

@app.route("/api/telemetry", methods=["POST"])
def telemetry():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"success": False, "error": "Invalid JSON"}), 400

    supplied_key = str(data.get("api_key", ""))

    if not hmac.compare_digest(supplied_key, API_KEY):
        return jsonify({"success": False, "error": "Unauthorised"}), 401

    if data.get("device_id") != DEVICE_ID:
        return jsonify({"success": False, "error": "Unknown device"}), 403

    if "detected" not in data:
        return jsonify({"success": False, "error": "Missing detected field"}), 400

    result = process_telemetry(data)
    return jsonify(result)

if __name__ == "__main__":
    initialise_database()

    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_PORT", "5000"))

    print("Prison Cell Alarm backend starting...")
    print(f"Listening on {host}:{port}")
    print(f"SQLite database: {DATABASE_PATH}")
    print(f"Telegram configured: {bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)}")

    app.run(host=host, port=port, debug=False)

