import sqlite3
import math
import pandas as pd
import streamlit as st
from src.incident_engine import DB_PATH, init_incident_db, resolve_incident

st.set_page_config(page_title="CrowdShield India — Full Incident Archive", layout="wide")
init_incident_db()

if st.button("← Back to Live Command Dashboard"):
    st.query_params.clear()
    st.switch_page("app.py")

st.title("🗂️ CrowdShield India — Post-Incident Log Archive")

default_inc = st.query_params.get("incident_id", "")
default_venue = st.query_params.get("service", "")

f1, f2, f3, f4 = st.columns([2, 2, 2, 1])
search_inc = f1.text_input("Incident ID", value=default_inc, placeholder="e.g. INC-48210")
filter_venue = f2.text_input("Venue / Service", value=default_venue, placeholder="e.g. Tirupati")
filter_sev = f3.selectbox("Severity", ["ALL", "CRITICAL", "WARNING"])
page_size = f4.selectbox("Rows / Page", [15, 30, 50, 100], index=0)

query = "SELECT * FROM incident_logs WHERE 1=1"
params = []

if search_inc:
    query += " AND incident_id LIKE ?"
    params.append(f"%{search_inc}%")
if filter_venue:
    query += " AND service_name LIKE ?"
    params.append(f"%{filter_venue}%")
if filter_sev != "ALL":
    query += " AND severity = ?"
    params.append(filter_sev)

query += " ORDER BY last_seen_at DESC"

with sqlite3.connect(DB_PATH) as conn:
    full_df = pd.read_sql_query(query, conn, params=params)

c1, c2 = st.columns([3, 1])
c1.markdown(f"**Total Archived Incidents:** `{len(full_df)}`")
c2.download_button(
    label="⬇️ Download Filtered CSV",
    data=full_df.to_csv(index=False).encode("utf-8"),
    file_name="crowdshield_incident_archive.csv",
    mime="text/csv",
    use_container_width=True
)

open_incidents = full_df[full_df["resolution_type"] == "OPEN"]["incident_id"].tolist()
if open_incidents:
    with st.expander("✅ Resolve Open Incident (Updates MTTR & Alert Fatigue)"):
        r1, r2, r3 = st.columns([2, 2, 1])
        sel_inc = r1.selectbox("Select Open Incident", open_incidents)
        res_type = r2.selectbox("Resolution Classification", ["ACTIONABLE", "AUTO_RESOLVED", "FALSE_POSITIVE"])
        if r3.button("Mark Resolved", use_container_width=True):
            resolve_incident(sel_inc, res_type)
            st.success(f"{sel_inc} marked as {res_type}")
            st.rerun()

total_pages = max(1, math.ceil(len(full_df) / page_size))
page_num = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
start = (page_num - 1) * page_size
st.dataframe(full_df.iloc[start:start + page_size], use_container_width=True, hide_index=True)
st.caption(f"Showing page {page_num} of {total_pages}")