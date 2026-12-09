import os
import sqlite3
import hashlib
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

DB_PATH = "logs/crowdai_incidents.db"


def init_incident_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS incident_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL,
                error_signature TEXT NOT NULL,
                service_name TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                occurrence_count INTEGER DEFAULT 1,
                affected_users INTEGER DEFAULT 0,
                resolution_type TEXT DEFAULT 'OPEN',
                actual_start_time TIMESTAMP NOT NULL,
                detected_at TIMESTAMP NOT NULL,
                resolved_at TIMESTAMP,
                last_seen_at TIMESTAMP NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_trail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL,
                actor TEXT NOT NULL,
                action_type TEXT NOT NULL,
                details TEXT,
                created_at TIMESTAMP NOT NULL
            )
        """)


def log_incident(service_name: str, severity: str, message: str, affected_users: int = 0, actual_start_time: datetime = None):
    """Ingests a log, aggregates duplicates within 5 mins, writes to SQLite, and refreshes Hot Tier."""
    init_incident_db()
    now = datetime.now()
    actual_start = actual_start_time or now
    signature = hashlib.sha256(f"{service_name}:{severity}:{message}".encode()).hexdigest()[:16]
    five_mins_ago = (now - timedelta(minutes=5)).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, incident_id, occurrence_count, affected_users FROM incident_logs
            WHERE error_signature = ? AND resolved_at IS NULL AND last_seen_at > ?
            ORDER BY id DESC LIMIT 1
        """, (signature, five_mins_ago))
        row = cur.fetchone()

        if row:
            log_id, inc_id, count, prev_users = row
            cur.execute("""
                UPDATE incident_logs
                SET occurrence_count = ?, affected_users = ?, last_seen_at = ?
                WHERE id = ?
            """, (count + 1, max(prev_users, affected_users), now.isoformat(), log_id))
        else:
            inc_id = f"INC-{int(now.timestamp()) % 100000}"
            cur.execute("""
                INSERT INTO incident_logs 
                (incident_id, error_signature, service_name, severity, message, affected_users, actual_start_time, detected_at, last_seen_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (inc_id, signature, service_name, severity, message, affected_users, actual_start.isoformat(), now.isoformat(), now.isoformat()))

            cur.execute("""
                INSERT INTO audit_trail (incident_id, actor, action_type, details, created_at)
                VALUES (?, 'CrowdShield SOP Engine', 'ALERT_TRIGGERED', ?, ?)
            """, (inc_id, f"[{severity}] {service_name}: {message}", now.isoformat()))

    refresh_hot_tier()


def refresh_hot_tier():
    """Updates st.session_state with strictly the 5 most recent aggregated incidents."""
    init_incident_db()
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query("SELECT * FROM incident_logs ORDER BY last_seen_at DESC LIMIT 5", conn)
    st.session_state["hot_top5_logs"] = df.to_dict(orient="records")


def resolve_incident(incident_id: str, resolution_type: str = "ACTIONABLE", actor: str = "Operator"):
    """Marks an incident as resolved/false positive so MTTR and Alert Fatigue update automatically."""
    init_incident_db()
    now = datetime.now().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            UPDATE incident_logs
            SET resolved_at = ?, resolution_type = ?
            WHERE incident_id = ? AND resolved_at IS NULL
        """, (now, resolution_type, incident_id))
        conn.execute("""
            INSERT INTO audit_trail (incident_id, actor, action_type, details, created_at)
            VALUES (?, ?, 'RESOLVED', ?, ?)
        """, (incident_id, actor, f"Marked as {resolution_type}", now))
    refresh_hot_tier()


def get_dashboard_metrics():
    """Computes MTTD, MTTR, Alert Fatigue %, and fetches recent Audit Trail entries."""
    init_incident_db()
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query("SELECT * FROM incident_logs", conn)
        audit_df = pd.read_sql_query("SELECT * FROM audit_trail ORDER BY created_at DESC LIMIT 8", conn)

    if df.empty:
        return {"mttd_sec": 0, "mttr_min": 0.0, "fatigue_pct": 0.0}, []

    df["actual_start_time"] = pd.to_datetime(df["actual_start_time"])
    df["detected_at"] = pd.to_datetime(df["detected_at"])
    df["resolved_at"] = pd.to_datetime(df["resolved_at"])

    mttd_sec = int((df["detected_at"] - df["actual_start_time"]).dt.total_seconds().mean())

    resolved = df.dropna(subset=["resolved_at"])
    mttr_min = round((resolved["resolved_at"] - resolved["detected_at"]).dt.total_seconds().mean() / 60, 1) if not resolved.empty else 0.0

    noisy = df[df["resolution_type"].isin(["AUTO_RESOLVED", "FALSE_POSITIVE"])]
    fatigue_pct = round((len(noisy) / len(df)) * 100, 1)

    return {"mttd_sec": mttd_sec, "mttr_min": mttr_min, "fatigue_pct": fatigue_pct}, audit_df.to_dict(orient="records")


def evaluate_incident(count, max_capacity, venue_name):
    """
    Evaluates venue capacity utilization (%) and triggers 3-tier
    Indian Emergency Response & Crowd Diversion SOPs.
    """
    pct = (count / max(1, max_capacity)) * 100.0

    if pct < 60.0:
        return {
            "level": "GREEN",
            "pct": round(pct, 1),
            "badge": "🟢 GREEN — NORMAL FLOW",
            "police_status": "Standby (Routine Local Patrol)",
            "route_action": "All entry/exit gates open. Standard pedestrian flow.",
            "short_action": "Routine Monitoring"
        }
    elif pct < 80.0:
        log_incident(
            service_name=venue_name,
            severity="WARNING",
            message="High Congestion Warning (60–79% capacity) — Dial 112 & Marshals Notified",
            affected_users=count
        )
        return {
            "level": "YELLOW",
            "pct": round(pct, 1),
            "badge": "🟡 YELLOW — HIGH CONGESTION WARNING",
            "police_status": "Alert Sent: Local Police Control Room (Dial 112) & Marshals Notified",
            "route_action": "Open Auxiliary Gates B & C. Throttle incoming queue barricades.",
            "short_action": "Opened Aux Gates + Dial 112 Alert"
        }
    else:
        log_incident(
            service_name=venue_name,
            severity="CRITICAL",
            message="CRITICAL STAMPEDE RISK (>=80% capacity) — Main Entry Closed & NDRF/Police Dispatched",
            affected_users=count
        )
        return {
            "level": "RED",
            "pct": round(pct, 1),
            "badge": "🔴 RED — CRITICAL STAMPEDE RISK (>=80% CAPACITY)",
            "police_status": f"🚨 EMERGENCY DISPATCH: Nearest Police Station, NDRF & Ambulance Alerted for {venue_name}!",
            "route_action": "⛔ CLOSE MAIN ENTRY. Divert crowd to Emergency Corridor East & Holding Zone 2.",
            "short_action": "Main Entry Closed + NDRF/Police Dispatched"
        }