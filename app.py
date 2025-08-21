
import json
import math
import time
from typing import Dict, Any, List, Optional

import requests
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title="Kick Creator Analytics", layout="wide")

API_BASE = "https://kick.com/api/v2/channels"

@st.cache_data(ttl=60)
def fetch_json(url: str, headers: Optional[Dict[str,str]] = None) -> Optional[Dict[str, Any]]:
    try:
        r = requests.get(url, timeout=20, headers=headers or {})
        if r.status_code == 200:
            return r.json()
        return None
    except Exception:
        return None

def get_channel(username: str) -> Optional[Dict[str, Any]]:
    return fetch_json(f"{API_BASE}/{username}")

def get_livestream(username: str) -> Optional[Dict[str, Any]]:
    return fetch_json(f"{API_BASE}/{username}/livestream")

def get_videos(username: str) -> Optional[Dict[str, Any]]:
    return fetch_json(f"{API_BASE}/{username}/videos")

# ---- OPTIONAL: Revenue placeholders ----
# If you later obtain authenticated endpoints for gifts/subs/tips, put token in st.secrets["KICK_TOKEN"]
# and add headers={"Authorization": f"Bearer {st.secrets['KICK_TOKEN']}"}
def get_revenue(username: str) -> Dict[str, Optional[float]]:
    # Placeholder: return None-values unless you plug in real endpoints.
    # Expected fields if available: gifts_total_usd, subs_total_usd, tips_total_usd
    return {"gifts_total_usd": None, "subs_total_usd": None, "tips_total_usd": None}

def safe_get(d: Dict[str, Any], path: List[str], default=None):
    cur = d
    try:
        for p in path:
            if cur is None:
                return default
            cur = cur.get(p)
        return cur if cur is not None else default
    except Exception:
        return default

def summarize_creator(username: str) -> Dict[str, Any]:
    ch = get_channel(username)
    ls = get_livestream(username)
    vids = get_videos(username)

    # Followers
    followers = None
    if isinstance(ch, dict):
        for key in ["followers_count", "follower_count", "followers", "follow_count"]:
            if key in ch and isinstance(ch[key], (int, float)):
                followers = int(ch[key])
                break
        # Sometimes nested under 'user' or 'channel'
        if followers is None:
            nested = ch.get("user") or ch.get("channel") or {}
            for key in ["followers_count","follower_count","followers","follow_count"]:
                v = nested.get(key)
                if isinstance(v, (int,float)):
                    followers = int(v)
                    break

    # Live state
    live_viewers = safe_get(ls or {}, ["viewer_count"])
    is_live = bool(ls) and (safe_get(ls, ["is_live"], False) or live_viewers is not None)
    live_title = safe_get(ls or {}, ["session_title"]) or safe_get(ls or {}, ["title"])
    live_category = safe_get(ls or {}, ["category", "name"]) or safe_get(ls or {}, ["category"])

    # Videos
    videos_list = []
    if vids:
        src = None
        if isinstance(vids, dict):
            if "data" in vids and isinstance(vids["data"], list):
                src = vids["data"]
            elif "videos" in vids and isinstance(vids["videos"], list):
                src = vids["videos"]
        if isinstance(vids, list):
            src = vids
        if src:
            for v in src:
                videos_list.append({
                    "id": v.get("id"),
                    "title": v.get("title") or v.get("slug") or "Untitled",
                    "views": v.get("views") or v.get("viewer_count") or None,
                    "duration_sec": v.get("duration") or v.get("length") or None,
                    "created_at": v.get("created_at") or v.get("start_time") or v.get("published_at")
                })
    df_v = pd.DataFrame(videos_list) if videos_list else pd.DataFrame(columns=["id","title","views","duration_sec","created_at"])

    total_video_views = int(df_v["views"].fillna(0).sum()) if not df_v.empty else None
    vod_count = int(len(df_v)) if not df_v.empty else 0
    avg_vod_duration_min = None
    if not df_v.empty and "duration_sec" in df_v.columns:
        if df_v["duration_sec"].notna().any():
            avg_vod_duration_min = float(df_v["duration_sec"].dropna().mean()/60)

    # Average viewers heuristic (if not live)
    avg_viewers_est = None
    if is_live and isinstance(live_viewers, (int, float)):
        avg_viewers_est = int(live_viewers)
    else:
        if not df_v.empty and df_v["duration_sec"].notna().any() and df_v["views"].notna().any():
            recent = df_v.dropna(subset=["views","duration_sec"]).tail(5)
            if not recent.empty:
                vph = (recent["views"] / (recent["duration_sec"]/3600).replace(0, pd.NA)).dropna()
                if not vph.empty:
                    avg_viewers_est = int(vph.mean())

    rev = get_revenue(username)

    return {
        "username": username,
        "followers": followers,
        "is_live": is_live,
        "live_viewers": int(live_viewers) if isinstance(live_viewers, (int, float)) else None,
        "live_title": live_title,
        "live_category": live_category,
        "total_video_views": total_video_views,
        "vod_count": vod_count,
        "avg_vod_duration_min": round(avg_vod_duration_min, 1) if isinstance(avg_vod_duration_min, (int,float)) else None,
        "avg_viewers_est": avg_viewers_est,
        "revenue": rev,
        "videos_df": df_v
    }

def metric_block(label: str, value, help_text: str = ""):
    if value is None:
        st.metric(label, "N/A", help=help_text)
    else:
        if isinstance(value, float):
            st.metric(label, f"{value:,.1f}", help=help_text)
        else:
            st.metric(label, f"{int(value):,}", help=help_text)

st.title("📊 Kick Creator Analytics")
st.caption("Preloaded with @westcol. Add more Kick usernames below. Uses public endpoints; fields may vary by channel.")

# Session-state list to store usernames
if "usernames" not in st.session_state:
    st.session_state.usernames = ["westcol"]

with st.sidebar:
    st.header("Manage Creators")
    new_username = st.text_input("Add a Kick username", value="")
    add_btn = st.button("Add Creator")
    if add_btn and new_username.strip():
        nu = new_username.strip().lstrip("@")
        if nu and nu not in st.session_state.usernames:
            st.session_state.usernames.append(nu)
    # Allow removal
    if st.session_state.usernames:
        remove_choice = st.selectbox("Remove creator", ["(none)"] + st.session_state.usernames)
        if st.button("Remove Selected") and remove_choice != "(none)":
            st.session_state.usernames = [u for u in st.session_state.usernames if u != remove_choice]

# Display tabs per creator
if st.session_state.usernames:
    tabs = st.tabs([f"@{u}" for u in st.session_state.usernames])
    for u, tab in zip(st.session_state.usernames, tabs):
        with tab:
            st.subheader(f"@{u}")
            data = summarize_creator(u)

            top = st.container()
            with top:
                col1, col2, col3, col4, col5, col6 = st.columns(6)
                with col1:
                    metric_block("Followers", data["followers"], "Channel followers (if available)")
                with col2:
                    metric_block("Live Viewers", data["live_viewers"], "Current live viewers (if live)")
                with col3:
                    metric_block("Avg Viewers (est.)", data["avg_viewers_est"], "Heuristic from recent VODs if not live")
                with col4:
                    metric_block("Total VOD Views", data["total_video_views"], "Sum of video views (if available)")
                with col5:
                    metric_block("VOD Count", data["vod_count"], "Number of videos returned by API")
                with col6:
                    metric_block("Avg VOD Duration (min)", data["avg_vod_duration_min"], "Average duration of videos")

                # Revenue placeholders
                st.markdown("#### Revenue (placeholders)")
                colr1, colr2, colr3 = st.columns(3)
                with colr1:
                    metric_block("Gifts (USD)", data["revenue"]["gifts_total_usd"], "Requires authenticated gifts endpoint")
                with colr2:
                    metric_block("Subs (USD)", data["revenue"]["subs_total_usd"], "Requires authenticated subs endpoint")
                with colr3:
                    metric_block("Tips (USD)", data["revenue"]["tips_total_usd"], "Requires authenticated tips endpoint")

                if data["is_live"]:
                    st.success(f"🔴 LIVE: {data['live_title'] or 'Live stream'} — {data['live_category'] or ''}")
                else:
                    st.info("Channel is currently offline. Showing recent VOD analytics.")

            st.markdown("---")
            df_v = data["videos_df"]
            if not df_v.empty:
                # Convert created_at if present
                if "created_at" in df_v.columns:
                    try:
                        df_v["created_at"] = pd.to_datetime(df_v["created_at"])
                    except Exception:
                        pass

                chart_cols = st.columns(2)
                with chart_cols[0]:
                    fig = px.bar(df_v.tail(20), x="title", y="views", title="Recent Video Views (last 20)")
                    fig.update_layout(xaxis_title="", yaxis_title="Views", xaxis_tickangle=-45, height=400)
                    st.plotly_chart(fig, use_container_width=True)

                with chart_cols[1]:
                    if "duration_sec" in df_v.columns:
                        df_v["_duration_min"] = (df_v["duration_sec"].fillna(0) / 60).round(1)
                        fig2 = px.bar(df_v.tail(20), x="title", y="_duration_min", title="Video Duration (min, last 20)")
                        fig2.update_layout(xaxis_title="", yaxis_title="Minutes", xaxis_tickangle=-45, height=400)
                        st.plotly_chart(fig2, use_container_width=True)

                st.markdown("### Video Library")
                st.dataframe(df_v.tail(100), use_container_width=True)
            else:
                st.info("No videos returned or endpoint unavailable for this user.")
