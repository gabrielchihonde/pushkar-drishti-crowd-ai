import os
import time
from datetime import datetime
import pandas as pd


class CrowdMetricsLogger:
    def __init__(self, log_dir="logs"):
        os.makedirs(log_dir, exist_ok=True)
        self.last_logged_ts = 0.0
        self.records = []

    def log_if_due(self, venue, engine, count, capacity_pct, risk_level, action):
        """Logs at most 1 row per second for the live 50-second session chart."""
        now = time.time()
        if now - self.last_logged_ts >= 1.0:
            self.last_logged_ts = now
            self.records.append({
                "Timestamp": datetime.now().strftime("%H:%M:%S"),
                "Venue": venue,
                "Active_Engine": engine.split()[0],
                "Headcount": count,
                "Capacity_Pct": capacity_pct,
                "Risk_Level": risk_level,
                "Action_Triggered": action
            })
            return True
        return False

    def get_dataframe(self):
        if not self.records:
            return pd.DataFrame(columns=[
                "Timestamp", "Venue", "Active_Engine",
                "Headcount", "Capacity_Pct", "Risk_Level", "Action_Triggered"
            ])
        return pd.DataFrame(self.records)

    def get_csv_bytes(self):
        return self.get_dataframe().to_csv(index=False).encode("utf-8")

    def clear(self):
        self.records = []
        self.last_logged_ts = 0.0