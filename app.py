import tempfile
import cv2
import streamlit as st
from src.vision_engine import HybridCrowdEngine
from src.incident_engine import evaluate_incident, refresh_hot_tier, get_dashboard_metrics
from src.logger import CrowdMetricsLogger
from src.video_utils import resolve_video_source

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="CrowdShield India | AI Stampede Prevention",
    page_icon="🛡️",
    layout="wide"
)

# --- INITIALIZE SESSION STATE ---
if "logger" not in st.session_state:
    st.session_state.logger = CrowdMetricsLogger()

if "hot_top5_logs" not in st.session_state:
    refresh_hot_tier()


@st.cache_resource
def get_vision_engine():
    return HybridCrowdEngine(weights_dir="models", upper_thresh=30, lower_thresh=25)


engine = get_vision_engine()

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ CrowdShield Control Panel")
st.sidebar.success(f"Compute Engine: **{engine.device.upper()}**")

event_name = st.sidebar.text_input("Venue / Event Name", "Tirupati / Stadium Gate 4")
max_capacity = st.sidebar.number_input(
    "Max Venue Capacity (e.g., 5 for Webcam, 80,000 for Stadium)",
    min_value=1, max_value=1000000, value=5, step=1
)

st.sidebar.markdown("---")
st.sidebar.subheader("🧠 Adaptive Hysteresis Thresholds")
upper_thresh = st.sidebar.slider("Switch to CSRNet (> People)", 15, 100, 30)
lower_thresh = st.sidebar.slider("Revert to YOLOv8 (< People)", 5, 50, 25)
engine.set_thresholds(upper_thresh, lower_thresh)

st.sidebar.markdown("---")
if st.sidebar.button("🗑️ Clear Session Chart Logs"):
    st.session_state.logger.clear()
    st.sidebar.info("Session chart logs cleared.")

# --- MAIN HEADER ---
st.title("🛡️ CrowdShield India: Real-Time Crowd & Stampede Prevention")
st.caption("Hybrid Computer Vision (**YOLOv8n + CSRNet**) with Automated Emergency Dispatch & Route Diversion")

tab_live, tab_sim = st.tabs([
    "📹 Live Webcam & Incident Command (Live Demo)",
    "🌐 Crowd Video / URL Simulator"
])

# ==============================================================================
# TAB 1: LIVE WEBCAM DEMO + INCIDENT RESPONSE + ROLLING GRAPH + 2-TIER LOGS
# ==============================================================================
with tab_live:
    st.info(
        "💡 **Presentation Tip:** Keep *Max Venue Capacity* at `5`. Stand in front of your webcam with 1–4 classmates "
        "to demonstrate Green (<60%) → Yellow (60–79%) → Red (>=80%) Police Dispatch & Route Diversion live!"
    )

    run_cam = st.toggle("🟢 Activate Live Webcam Surveillance", value=False)

    col_feed, col_sop = st.columns([1.35, 1])
    with col_feed:
        video_box = st.empty()
    with col_sop:
        st.subheader("🚨 Simulated Incident Response Center")
        k1, k2, k3 = st.columns(3)
        m_count = k1.empty()
        m_pct = k2.empty()
        m_ai = k3.empty()

        status_banner = st.empty()
        police_box = st.empty()
        route_box = st.empty()

    st.markdown("---")
    graph_col, log_col = st.columns([1.35, 1])
    with graph_col:
        st.subheader("📈 Real-Time Crowd Surge Trend (Last 50 Seconds)")
        chart_box = st.empty()
    with log_col:
        h_left, h_right = st.columns([2.2, 1])
        h_left.subheader("🚨 Top 5 Active Incidents")
        if h_right.button("View All & Export →", use_container_width=True):
            st.switch_page("pages/all_logs.py")
        table_box = st.empty()
        download_box = st.empty()

    if run_cam:
        engine.reset_state()
        cap = cv2.VideoCapture(0)
        frame_counter = 0

        while run_cam and cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                st.error("⚠️ Unable to read from webcam. Check camera permissions.")
                break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            count, annotated_img, active_ai = engine.analyze_frame(rgb)
            sop = evaluate_incident(count, max_capacity, event_name)

            logged = st.session_state.logger.log_if_due(
                venue=event_name,
                engine=active_ai,
                count=count,
                capacity_pct=sop["pct"],
                risk_level=sop["level"],
                action=sop["short_action"]
            )

            video_box.image(annotated_img, channels="RGB", use_container_width=True)
            m_count.metric("Live Headcount", f"{count:,}")
            m_pct.metric("Venue Load", f"{sop['pct']:.1f}%")
            m_ai.metric("Active AI", active_ai.split()[0])

            if sop["level"] == "GREEN":
                status_banner.success(sop["badge"])
            elif sop["level"] == "YELLOW":
                status_banner.warning(sop["badge"])
            else:
                status_banner.error(sop["badge"])

            police_box.info(f"**👮 Law Enforcement Dispatch:**\n\n{sop['police_status']}")
            route_box.warning(f"**🔀 Automated Route Diversion:**\n\n{sop['route_action']}")

            if logged or frame_counter == 0:
                df = st.session_state.logger.get_dataframe()
                if not df.empty:
                    chart_df = df.tail(50).set_index("Timestamp")[["Headcount"]]
                    chart_box.line_chart(chart_df, height=230)

                top5 = st.session_state.get("hot_top5_logs", [])
                if top5:
                    table_box.dataframe(
                        top5,
                        column_order=("incident_id", "severity", "service_name", "occurrence_count", "affected_users", "last_seen_at"),
                        use_container_width=True,
                        hide_index=True
                    )
                else:
                    table_box.info("🟢 Monitoring active — no YELLOW/RED incidents triggered yet.")

            frame_counter += 1
        cap.release()

    df_final = st.session_state.logger.get_dataframe()
    if not run_cam:
        if not df_final.empty:
            chart_box.line_chart(df_final.tail(50).set_index("Timestamp")[["Headcount"]], height=230)
        top5 = st.session_state.get("hot_top5_logs", [])
        if top5:
            table_box.dataframe(
                top5,
                column_order=("incident_id", "severity", "service_name", "occurrence_count", "affected_users", "last_seen_at"),
                use_container_width=True,
                hide_index=True
            )
        else:
            table_box.info("🟢 No YELLOW or RED crowd incidents recorded yet.")

    if not df_final.empty:
        download_box.download_button(
            label="📥 Download Live Session Report (CSV)",
            data=st.session_state.logger.get_csv_bytes(),
            file_name="crowdshield_session_report.csv",
            mime="text/csv"
        )

    # --- POST-INCIDENT RELIABILITY KPIs, DEEP-LINKS & AUDIT TRAIL ---
    st.markdown("---")
    metrics, audit_trail = get_dashboard_metrics()

    st.subheader("📊 Command Center Reliability & SOP Metrics")
    mk1, mk2, mk3 = st.columns(3)
    mk1.metric("MTTD (Mean Time to Detect)", f"{metrics['mttd_sec']}s")
    mk2.metric("MTTR (Mean Time to Resolve)", f"{metrics['mttr_min']} min")
    mk3.metric(
        "Alert Fatigue (Noise Ratio)",
        f"{metrics['fatigue_pct']}%",
        delta="High Noise" if metrics["fatigue_pct"] > 30 else "Optimal",
        delta_color="inverse"
    )

    deep_col, audit_col = st.columns([1.35, 1])
    with deep_col:
        st.subheader("🔍 Deep-Link Incident Inspector (Top 5)")
        top5_list = st.session_state.get("hot_top5_logs", [])
        if not top5_list:
            st.caption("Trigger a YELLOW or RED alert to inspect incidents here.")
        for inc in top5_list:
            badge = "🔴" if inc["severity"] == "CRITICAL" else "🟡"
            dup = f" (×{inc['occurrence_count']})" if inc["occurrence_count"] > 1 else ""
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                c1.markdown(f"{badge} **{inc['service_name']}** • `{inc['incident_id']}`{dup}")
                c1.caption(f"{inc['message']} | 👥 Impact: **{inc['affected_users']} people**")
                if c2.button("Inspect →", key=f"inspect_{inc['id']}", use_container_width=True):
                    st.query_params["incident_id"] = inc["incident_id"]
                    st.query_params["service"] = inc["service_name"]
                    st.switch_page("pages/all_logs.py")

    with audit_col:
        st.subheader("📜 Live SOP Audit Trail")
        if not audit_trail:
            st.caption("No SOP triggers logged yet.")
        for ev in audit_trail:
            st.markdown(f"**{ev['action_type']}** (`{ev['incident_id']}`)  \n{ev['details']}  \n*{ev['actor']} • {ev['created_at'][:19]}*")
            st.divider()

# ==============================================================================
# TAB 2: PERSONAL VIDEO / YOUTUBE URL CROWD SIMULATOR
# ==============================================================================
with tab_sim:
    st.subheader("🎥 Test Massive Gatherings via YouTube URL or Local Video")
    st.markdown(
        "Paste a **YouTube URL** (e.g., Indian railway station, stadium, festival) or upload an `.mp4` file "
        "to evaluate macro-scale CSRNet counting and automated safety suggestions."
    )

    s_col1, s_col2 = st.columns([2, 1])
    with s_col1:
        video_url = st.text_input(
            "Paste Video URL (YouTube or direct .mp4):",
            placeholder="https://youtube.com..."
        )
        uploaded_vid = st.file_uploader("Or upload a crowd video (.mp4 / .avi)", type=["mp4", "avi", "mov"])
    with s_col2:
        sim_capacity = st.number_input("Simulated Event Capacity", min_value=50, max_value=1000000, value=6000, step=500)
        force_csrnet = st.checkbox("Force CSRNet Density Mode (Recommended for Aerial/Dense Footage)", value=False)

if st.button("🚀 Run Crowd Simulation"):
        source = None
        if uploaded_vid is not None:
            tfile = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
            tfile.write(uploaded_vid.getbuffer())
            tfile.close()
            source = tfile.name
        elif video_url.strip():
            with st.spinner("Resolving video stream via yt-dlp..."):
                try:
                    source = resolve_video_source(video_url.strip())
                except Exception as exc:
                    st.error(f"Failed to load video URL: {exc}")
        else:
            st.warning("⚠️ Please upload a video file or paste a YouTube URL first.")

        if source:
            engine.reset_state()
            if force_csrnet:
                engine.set_thresholds(1, 0)

            cap = cv2.VideoCapture(source)
            if not cap.isOpened():
                st.error("⚠️ OpenCV could not open this video stream/file. Try uploading a standard H.264 .mp4 file.")
            else:
                v_col, i_col = st.columns([1.35, 1])
                sim_video_box = v_col.empty()

                with i_col:
                    st.markdown("### 📊 Simulation Analytics & AI Suggestions")
                    sk1, sk2 = st.columns(2)
                    sm_count = sk1.empty()
                    sm_pct = sk2.empty()
                    sm_ai = st.empty()
                    sm_status = st.empty()
                    sm_advice = st.empty()

                frames_read = 0
                while cap.isOpened():
                    ret, frame = cap.read()
                    if not ret:
                        break
                    frames_read += 1

                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    count, annotated_img, active_ai = engine.analyze_frame(rgb, force_csrnet=force_csrnet)
                    sop = evaluate_incident(count, sim_capacity, f"{event_name} (Sim)")

                    sim_video_box.image(annotated_img, channels="RGB", use_container_width=True)
                    sm_count.metric("Estimated Crowd", f"{count:,}")
                    sm_pct.metric("Capacity Load", f"{sop['pct']:.1f}%")
                    sm_ai.info(f"**Active Model:** {active_ai}")

                    if sop["level"] == "GREEN":
                        sm_status.success(sop["badge"])
                    elif sop["level"] == "YELLOW":
                        sm_status.warning(sop["badge"])
                    else:
                        sm_status.error(sop["badge"])

                    sm_advice.markdown(
                        f"**👮 Police Dispatch:** {sop['police_status']}\n\n"
                        f"**🔀 Route Action:** {sop['route_action']}"
                    )

                cap.release()
                refresh_hot_tier()
                if frames_read == 0:
                    st.error("⚠️ Video opened, but 0 frames could be decoded.")
                else:
                    st.success(f"✅ Simulation complete ({frames_read} frames analyzed)!")