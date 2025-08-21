
# Kick Creator Analytics (Streamlit) — Preloaded with @westcol

A plug-and-play Streamlit app that shows **Followers, Live Viewers, Estimated Average Viewers, Total Video Views, VOD Count, and Avg VOD Duration**, plus charts of recent videos — for any Kick username(s).

### Features
- Preloaded with **@westcol**.
- Add/remove usernames directly in the app (sidebar).
- Pulls from public (best-effort) endpoints:
  - `https://kick.com/api/v2/channels/{username}`
  - `https://kick.com/api/v2/channels/{username}/livestream`
  - `https://kick.com/api/v2/channels/{username}/videos`
- **Revenue placeholders** included — wire these up later if you have authenticated endpoints/tokens.
- Graceful fallbacks if a field/endpoint isn’t available.

### Deploy (Shareable Link in Minutes)
1. Create a new **public GitHub repo**.
2. Upload these three files from this ZIP: `app.py`, `requirements.txt`, `README.md`.
3. Go to **Streamlit Cloud** → New app → connect your repo → set **Main file** to `app.py` → **Deploy**.
4. You’ll get a public URL like `https://your-app.streamlit.app` to share.

### Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

### Revenue Notes
If you get access to gifts/subs/tips endpoints, add an Authorization header in `fetch_json` using `st.secrets['KICK_TOKEN']`, and implement `get_revenue()` to call those endpoints. The dashboard UI is already ready to display the numbers.
