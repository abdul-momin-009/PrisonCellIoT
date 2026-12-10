import html
import os
import sqlite3

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from streamlit_autorefresh import st_autorefresh

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DATABASE_PATH = os.getenv("DATABASE_PATH", "prison_cell_iot.db")
if not os.path.isabs(DATABASE_PATH):
    DATABASE_PATH = os.path.join(BASE_DIR, DATABASE_PATH)

st.set_page_config(
    page_title="Prison Cell Alarm",
    page_icon="🔐",
    layout="wide",
)

st_autorefresh(interval=1000, key="dashboard_refresh")

st.markdown("""
<style>
:root {
    --paper: #f3f0e7;
    --card: #fffdf7;
    --ink: #233a33;
    --muted: #738078;
    --line: #deded2;
    --green: #285b4c;
    --green-soft: #e5efe8;
    --amber: #bd8038;
    --amber-soft: #f5ead7;
    --red: #a64d3e;
    --red-soft: #f6e7e1;
}

.stApp { background: var(--paper); color: var(--ink); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"] { right: 1rem; }
.block-container { max-width: 1420px; padding-top: 2rem; padding-bottom: 3rem; }
h1, h2, h3, p, label { color: var(--ink); }
h1, h2, h3 { letter-spacing: -0.025em; }
h2 { font-size: 1.35rem !important; margin-top: .25rem; }
[data-testid="stCaptionContainer"] p { color: var(--muted); }
hr { border-color: var(--line); }

.hero {
    background: var(--card);
    border: 1px solid var(--line);
    border-top: 4px solid var(--green);
    border-radius: 18px;
    padding: 26px 30px;
    margin: 4px 0 28px 0;
    box-shadow: 0 8px 24px rgba(35, 58, 51, .045);
}
.hero-kicker { color: var(--amber); font-size: .72rem; font-weight: 750;
    letter-spacing: .13em; text-transform: uppercase; }
.hero-row { display: flex; justify-content: space-between; align-items: center;
    gap: 20px; margin-top: 10px; }
.hero-title { font-size: 2.25rem; font-weight: 750; line-height: 1.1;
    margin: 0; color: var(--ink); }
.hero-subtitle { color: var(--muted); margin: 8px 0 0 0; font-size: 1rem; }
.status-pill { display: inline-flex; align-items: center; gap: 9px; white-space: nowrap;
    border-radius: 999px; padding: 10px 15px; font-size: .78rem; font-weight: 750;
    letter-spacing: .055em; }
.status-pill::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
.status-clear { color: var(--green); background: var(--green-soft); }
.status-alert { color: var(--red); background: var(--red-soft); }
.status-wait { color: #78643d; background: var(--amber-soft); }

[data-testid="stMetric"] {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 15px;
    padding: 19px 21px;
    box-shadow: 0 6px 18px rgba(35, 58, 51, .04);
}
[data-testid="stMetricLabel"] p { color: var(--muted); font-size: .83rem; }
[data-testid="stMetricValue"] { color: var(--green); font-weight: 700; }
[data-testid="stAlert"] { border-radius: 12px; }

.info-card {
    background: var(--card); border: 1px solid var(--line); border-radius: 15px;
    padding: 20px 22px; min-height: 190px;
    box-shadow: 0 6px 18px rgba(35, 58, 51, .04);
}
.info-kicker { color: var(--muted); font-size: .72rem; font-weight: 750;
    letter-spacing: .1em; text-transform: uppercase; margin-bottom: 11px; }
.info-name { color: var(--ink); font-size: 1.13rem; font-weight: 700; margin-bottom: 15px; }
.info-row { display: flex; justify-content: space-between; gap: 12px; padding: 8px 0;
    border-top: 1px solid var(--line); color: var(--muted); font-size: .9rem; }
.info-row strong { color: var(--ink); text-align: right; }
.tag { display: inline-block; border-radius: 999px; padding: 4px 10px;
    font-size: .75rem; font-weight: 750; }
.tag-online { color: var(--green); background: var(--green-soft); }
.tag-offline { color: var(--red); background: var(--red-soft); }
.sensor-banner { border-radius: 12px; padding: 13px 15px; margin-bottom: 12px;
    font-weight: 700; }
.sensor-clear { color: var(--green); background: var(--green-soft); }
.sensor-alert { color: var(--red); background: var(--red-soft); }
.sensor-wait { color: #78643d; background: var(--amber-soft); }
.alert-row { display: flex; align-items: center; gap: 14px; background: var(--card);
    border: 1px solid var(--line); border-radius: 12px; padding: 14px 17px; margin: 8px 0; }
.alert-mark { width: 9px; height: 9px; background: var(--amber); border-radius: 50%; flex: 0 0 9px; }
.alert-copy { flex: 1; color: var(--ink); }
.alert-copy small { display: block; color: var(--muted); margin-top: 3px; }
.alert-time { color: var(--muted); font-size: .83rem; white-space: nowrap; }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }

@media (max-width: 700px) {
    .hero { padding: 21px; }
    .hero-row { align-items: flex-start; flex-direction: column; }
    .hero-title { font-size: 1.8rem; }
    .alert-row { align-items: flex-start; }
    .alert-time { white-space: normal; text-align: right; }
}
</style>
""", unsafe_allow_html=True)


def load_data():
    if not os.path.exists(DATABASE_PATH):
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    with sqlite3.connect(DATABASE_PATH) as connection:
        readings = pd.read_sql_query(
            "SELECT * FROM readings ORDER BY id DESC", connection
        )
        devices = pd.read_sql_query(
            "SELECT * FROM devices ORDER BY device_id", connection
        )
        alerts = pd.read_sql_query(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT 30", connection
        )
        logs = pd.read_sql_query(
            """
            SELECT * FROM system_logs
            WHERE operation NOT LIKE 'Google Sheets %'
            ORDER BY id DESC LIMIT 20
            """,
            connection,
        )

    return readings, devices, alerts, logs


def display_time(value):
    timestamp = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(timestamp):
        return "—"
    return timestamp.tz_convert("Asia/Dubai").strftime("%d %b %Y · %H:%M:%S")


readings, devices, alerts, logs = load_data()

if not readings.empty:
    readings["timestamp"] = pd.to_datetime(
        readings["timestamp"], errors="coerce", utc=True
    )

if not devices.empty:
    devices["last_seen"] = pd.to_datetime(
        devices["last_seen"], errors="coerce", utc=True
    )
    current_time = pd.Timestamp.now(tz="UTC")
    devices["display_status"] = devices["last_seen"].apply(
        lambda value: (
            "Online"
            if pd.notna(value) and (current_time - value).total_seconds() <= 90
            else "Offline"
        )
    )

latest_reading = readings.iloc[0] if not readings.empty else None
detected_now = bool(latest_reading["detected"]) if latest_reading is not None else False
live_state = (
    "DETECTION ACTIVE" if detected_now else
    "SYSTEM CLEAR" if latest_reading is not None else
    "WAITING FOR DEVICE"
)
live_class = (
    "status-alert" if detected_now else
    "status-clear" if latest_reading is not None else
    "status-wait"
)

st.markdown(f"""
<section class="hero">
  <div class="hero-kicker">Facility monitoring · Local system</div>
  <div class="hero-row">
    <div>
      <h1 class="hero-title">Prison Cell Alarm</h1>
      <p class="hero-subtitle">IR perimeter sensor and alarm activity</p>
    </div>
    <div class="status-pill {live_class}">{live_state}</div>
  </div>
</section>
""", unsafe_allow_html=True)

st.subheader("At a glance")
metric_1, metric_2, metric_3, metric_4 = st.columns(4)
metric_1.metric("Registered devices", len(devices))
metric_2.metric(
    "Devices online",
    int((devices["display_status"] == "Online").sum()) if not devices.empty else 0,
)
metric_3.metric("Recorded alerts", len(alerts))
metric_4.metric(
    "IR sensor",
    "DETECTED" if detected_now else ("CLEAR" if latest_reading is not None else "WAITING"),
)

st.divider()

device_col, sensor_col = st.columns([1, 1], gap="large")

with device_col:
    st.subheader("Device")
    if devices.empty:
        st.info("Waiting for the ESP32 to register.")
    else:
        device = devices.iloc[0]
        device_name = html.escape(str(device.get("device_name") or "ESP32 alarm"))
        device_id = html.escape(str(device.get("device_id") or "—"))
        device_status = str(device.get("display_status", "Offline"))
        status_tag = "tag-online" if device_status == "Online" else "tag-offline"
        last_seen = display_time(device.get("last_seen"))
        rssi = device.get("rssi")
        signal = f"{int(rssi)} dBm" if pd.notna(rssi) else "—"
        st.markdown(f"""
        <div class="info-card">
          <div class="info-kicker">Registered unit</div>
          <div class="info-name">{device_name}</div>
          <div class="info-row"><span>Connection</span><strong><span class="tag {status_tag}">{device_status}</span></strong></div>
          <div class="info-row"><span>Last contact</span><strong>{last_seen}</strong></div>
          <div class="info-row"><span>Wi-Fi signal</span><strong>{signal}</strong></div>
          <div class="info-row"><span>Device ID</span><strong>{device_id}</strong></div>
        </div>
        """, unsafe_allow_html=True)

with sensor_col:
    st.subheader("Sensor")
    if latest_reading is None:
        st.info("Waiting for the first sensor reading.")
    else:
        sensor_class = "sensor-alert" if detected_now else "sensor-clear"
        sensor_message = (
            "Object detected in the monitored area"
            if detected_now else "No object currently detected"
        )
        sensor_name = html.escape(str(latest_reading.get("sensor", "IR sensor")))
        sensor_state = html.escape(str(latest_reading.get("sensor_state", "—")))
        event_name = html.escape(str(latest_reading.get("event", "—")))
        device_id = html.escape(str(latest_reading.get("device_id", "—")))
        buzzer = "On" if bool(latest_reading.get("buzzer_active", False)) else "Off"
        st.markdown(f"""
        <div class="info-card">
          <div class="sensor-banner {sensor_class}">{sensor_message}</div>
          <div class="info-row"><span>Sensor</span><strong>{sensor_name}</strong></div>
          <div class="info-row"><span>Sensor state</span><strong>{sensor_state}</strong></div>
          <div class="info-row"><span>Buzzer</span><strong>{buzzer}</strong></div>
          <div class="info-row"><span>Last event</span><strong>{event_name}</strong></div>
          <div class="info-row"><span>Device ID</span><strong>{device_id}</strong></div>
        </div>
        """, unsafe_allow_html=True)

st.divider()
st.subheader("Sensor activity")

total_readings = len(readings)
detections = int(readings["detected"].sum()) if total_readings else 0
detection_rate = (detections / total_readings * 100) if total_readings else 0
activity_1, activity_2, activity_3 = st.columns(3)
activity_1.metric("Sensor readings", total_readings)
activity_2.metric("Detection readings", detections)
activity_3.metric("Detection rate", f"{detection_rate:.1f}%")

st.divider()
st.subheader("Recent alerts")

if alerts.empty:
    st.info("No alerts have been recorded.")
else:
    for _, alert in alerts.head(8).iterrows():
        alert_title = html.escape(str(alert.get("event_type", "Alert")))
        alert_detail = html.escape(str(alert.get("description", "")))
        alert_time = html.escape(display_time(alert.get("timestamp")))
        st.markdown(f"""
        <div class="alert-row">
          <span class="alert-mark"></span>
          <div class="alert-copy"><strong>{alert_title}</strong><small>{alert_detail}</small></div>
          <div class="alert-time">{alert_time}</div>
        </div>
        """, unsafe_allow_html=True)

with st.expander("Backend and notification log"):
    if logs.empty:
        st.info("No system log entries yet.")
    else:
        st.dataframe(
            logs[["timestamp", "operation", "result", "details"]],
            use_container_width=True,
            hide_index=True,
        )

st.caption("ESP32 · Flask · SQLite")
