import streamlit as st
import streamlit.components.v1
import tempfile, os, json
import pandas as pd
from datetime import datetime
from database import (
    init_db, get_all_accidents, update_accident,
    soft_delete_accident, hard_delete_accident, restore_accident,
    authenticate_operator, get_all_operators, add_operator,
    update_operator, change_password, delete_operator,
    get_all_settings, update_setting, get_activity_log, get_stats, log_activity
)

st.set_page_config(page_title="AccidentAI", page_icon="⚡",
                   layout="wide", initial_sidebar_state="expanded")

# ── GLOBAL CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');

@keyframes gradShift{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
@keyframes fadeUp{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}
@keyframes pulseGlow{0%,100%{box-shadow:0 0 0 0 rgba(6,182,212,0)}50%{box-shadow:0 0 20px 6px rgba(6,182,212,0.15)}}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes shimmerBtn{0%{left:-60%}100%{left:120%}}
@keyframes orb1m{0%,100%{transform:translate(0,0)}33%{transform:translate(50px,-30px)}66%{transform:translate(-25px,40px)}}
@keyframes orb2m{0%,100%{transform:translate(0,0)}33%{transform:translate(-35px,25px)}66%{transform:translate(30px,-40px)}}
@keyframes gridPulse{0%,100%{opacity:.03}50%{opacity:.06}}

*{box-sizing:border-box}
html,body,[data-testid="stAppViewContainer"]{
  background:#080810 !important; color:#f0eeff !important;
  font-family:'Space Grotesk',sans-serif !important;
}
[data-testid="stAppViewContainer"]::before{
  content:''; position:fixed; inset:0; pointer-events:none; z-index:0;
  background:repeating-linear-gradient(0deg,transparent,transparent 2px,rgba(124,106,245,.015) 2px,rgba(124,106,245,.015) 4px);
}
[data-testid="stHeader"]{
  background:rgba(8,8,16,.92) !important; backdrop-filter:blur(20px);
  border-bottom:1px solid rgba(124,106,245,.15) !important;
}
[data-testid="stMainBlockContainer"]{
  padding-top:4.5rem !important; padding-left:1.5rem !important;
  padding-right:1.5rem !important; position:relative; z-index:1;
  max-width:100% !important;
}
[data-testid="stVerticalBlock"]{gap:.5rem}
section[data-testid="stSidebar"]{width:260px !important; min-width:260px !important}
[data-testid="stSidebarContent"]{
  background:linear-gradient(180deg,#0a0a1c 0%,#080810 100%) !important;
  border-right:1px solid rgba(124,106,245,.12) !important;
}
[data-testid="stSidebarContent"]::before{
  content:''; position:absolute; top:0; left:0; right:0; height:2px;
  background:linear-gradient(90deg,transparent,#7c6af5,#06b6d4,transparent);
  background-size:200% auto; animation:gradShift 3s linear infinite;
}
[data-testid="stSidebarContent"] *{color:#e2d9ff !important}
[data-testid="stSidebarContent"] hr{border-color:rgba(124,106,245,.1) !important}
[data-testid="stSidebarContent"] .stRadio>div{gap:2px !important}
[data-testid="stSidebarContent"] .stRadio label{
  padding:9px 14px !important; border-radius:10px !important;
  transition:all .18s !important; color:#5a5880 !important;
  font-size:.86rem !important; font-weight:500 !important;
  border:1px solid transparent !important;
}
[data-testid="stSidebarContent"] .stRadio label:hover{
  background:rgba(124,106,245,.1) !important; color:#e2d9ff !important;
  border-color:rgba(124,106,245,.18) !important;
}
h1,h2,h3,h4{color:#f0eeff !important; font-weight:700 !important; letter-spacing:-.02em}
input,textarea,[data-baseweb="input"] input,[data-baseweb="textarea"] textarea{
  background:rgba(20,20,40,.85) !important; color:#f0eeff !important;
  border:1px solid rgba(124,106,245,.22) !important; border-radius:10px !important;
  font-family:'Space Grotesk',sans-serif !important; transition:all .2s !important;
}
input:focus,textarea:focus{
  border-color:#06b6d4 !important;
  box-shadow:0 0 0 3px rgba(6,182,212,.12),0 0 18px rgba(6,182,212,.07) !important;
}
input::placeholder,textarea::placeholder{color:#363660 !important}
[data-baseweb="select"]>div{
  background:rgba(20,20,40,.85) !important; border:1px solid rgba(124,106,245,.22) !important;
  border-radius:10px !important; color:#f0eeff !important;
}
.stButton>button{
  background:linear-gradient(135deg,#7c6af5 0%,#5b8ef0 50%,#06b6d4 100%) !important;
  background-size:200% auto !important; color:#080810 !important;
  border:none !important; border-radius:10px !important; font-weight:700 !important;
  font-size:.85rem !important; letter-spacing:.04em; padding:.52rem 1.4rem !important;
  box-shadow:0 4px 20px rgba(124,106,245,.28); transition:all .25s !important;
  position:relative; overflow:hidden;
}
.stButton>button::after{
  content:''; position:absolute; top:-50%; left:-60%; width:40%; height:200%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.18),transparent);
  transform:skewX(-20deg); animation:shimmerBtn 2.4s ease infinite;
}
.stButton>button:hover{
  background-position:right center !important; transform:translateY(-2px) !important;
  box-shadow:0 8px 32px rgba(124,106,245,.38),0 0 20px rgba(6,182,212,.18) !important;
}
.stButton>button:active{transform:translateY(0) scale(.98) !important}
.stButton>button[kind="secondary"]{
  background:rgba(124,106,245,.08) !important; color:#a78bfa !important;
  border:1px solid rgba(124,106,245,.22) !important; box-shadow:none !important;
}
.stButton>button[kind="secondary"]:hover{
  background:rgba(6,182,212,.08) !important; color:#06b6d4 !important;
  border-color:rgba(6,182,212,.28) !important;
}
.stDownloadButton>button{
  background:rgba(6,182,212,.06) !important; color:#06b6d4 !important;
  border:1px solid rgba(6,182,212,.2) !important; border-radius:10px !important;
  font-weight:500 !important; box-shadow:none !important;
}
.stDownloadButton>button:hover{background:rgba(6,182,212,.14) !important; box-shadow:0 0 12px rgba(6,182,212,.2) !important}
[data-baseweb="tab-list"]{
  background:rgba(12,12,24,.9) !important; border-radius:12px !important;
  padding:5px !important; border:1px solid rgba(124,106,245,.14) !important; gap:3px !important;
  backdrop-filter:blur(10px);
}
[data-baseweb="tab"]{
  color:#5a5880 !important; border-radius:8px !important; font-weight:500 !important;
  font-size:.85rem !important; padding:7px 20px !important; transition:all .2s !important;
}
[aria-selected="true"][data-baseweb="tab"]{
  background:linear-gradient(135deg,#7c6af5,#06b6d4) !important; color:#080810 !important;
  font-weight:700 !important; box-shadow:0 2px 16px rgba(124,106,245,.4) !important;
}
[data-testid="stExpander"]{
  background:rgba(12,12,24,.8) !important; border:1px solid rgba(124,106,245,.12) !important;
  border-radius:12px !important; margin-bottom:8px !important; transition:all .25s !important;
  backdrop-filter:blur(8px);
}
[data-testid="stExpander"]:hover{
  border-color:rgba(6,182,212,.28) !important;
  box-shadow:0 4px 24px rgba(6,182,212,.07),inset 0 0 30px rgba(6,182,212,.02) !important;
}
[data-testid="stExpander"] summary{color:#e2d9ff !important; font-weight:500 !important}
[data-testid="stExpander"] summary:hover{color:#06b6d4 !important}
[data-testid="stDataFrame"]{
  background:rgba(12,12,24,.9) !important; border-radius:12px !important;
  border:1px solid rgba(124,106,245,.14) !important; overflow:hidden;
}
[data-testid="stProgress"]>div>div{
  background:linear-gradient(90deg,#7c6af5,#5b8ef0,#06b6d4) !important;
  background-size:200% auto !important; border-radius:999px !important;
  animation:gradShift 2s linear infinite !important;
}
[data-testid="stProgress"]>div{background:rgba(15,15,31,.8) !important; border-radius:999px !important}
[data-testid="stAlert"]{
  border-radius:12px !important; background:rgba(6,182,212,.04) !important;
  border:1px solid rgba(6,182,212,.18) !important;
}
[data-testid="stSlider"] [role="slider"]{
  background:linear-gradient(135deg,#7c6af5,#06b6d4) !important;
  box-shadow:0 0 10px rgba(6,182,212,.45) !important;
}
label{color:#5a5880 !important; font-size:.82rem !important; font-weight:500 !important}
[data-testid="stCheckbox"] label{color:#c4b0fc !important; font-size:.88rem !important}
[data-testid="stCaptionContainer"] p{color:#363660 !important}
hr{border-color:rgba(124,106,245,.1) !important; margin:1rem 0 !important}
::-webkit-scrollbar{width:4px;height:4px}
::-webkit-scrollbar-track{background:#080810}
::-webkit-scrollbar-thumb{background:linear-gradient(#7c6af5,#06b6d4);border-radius:4px}

/* ── Shared UI atoms ── */
.grad-text{
  background:linear-gradient(135deg,#a78bfa 0%,#5b8ef0 45%,#22d3ee 100%);
  background-size:200% auto; -webkit-background-clip:text;
  -webkit-text-fill-color:transparent; animation:gradShift 4s linear infinite;
}
.g-card{
  background:linear-gradient(145deg,rgba(18,18,38,.96),rgba(10,10,24,.98));
  border:1px solid rgba(124,106,245,.16); border-radius:16px; padding:22px 20px;
  position:relative; overflow:hidden; backdrop-filter:blur(12px);
  transition:all .3s cubic-bezier(.4,0,.2,1);
  animation:fadeUp .45s ease both;
}
.g-card::before{
  content:''; position:absolute; top:0; left:0; right:0; height:1.5px;
  background:linear-gradient(90deg,transparent,#7c6af5,#06b6d4,transparent);
  background-size:200% auto; animation:gradShift 3s linear infinite;
}
.g-card:hover{
  border-color:rgba(6,182,212,.28);
  box-shadow:0 12px 40px rgba(124,106,245,.1),inset 0 0 40px rgba(6,182,212,.015);
  transform:translateY(-3px);
}
.sec-bar{display:flex;align-items:center;gap:10px;margin-bottom:14px}
.sec-bar::before{content:'';width:3px;height:16px;border-radius:2px;
  background:linear-gradient(#7c6af5,#06b6d4);box-shadow:0 0 8px rgba(6,182,212,.4)}
.sec-bar span{font-size:.67rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#454568}
.badge{display:inline-block;padding:3px 11px;border-radius:20px;
  font-size:.69rem;font-weight:700;letter-spacing:.07em;text-transform:uppercase}
.badge-approved{background:rgba(6,182,212,.12);color:#22d3ee;border:1px solid rgba(6,182,212,.28)}
.badge-pending{background:rgba(124,106,245,.1);color:#a78bfa;border:1px solid rgba(124,106,245,.24)}
.badge-deleted{background:rgba(107,106,138,.1);color:#5a5880;border:1px solid rgba(107,106,138,.18)}
.badge-admin{background:linear-gradient(135deg,rgba(124,106,245,.14),rgba(6,182,212,.08));
  color:#e2d9ff;border:1px solid rgba(124,106,245,.28)}
.badge-op{background:rgba(124,106,245,.08);color:#a78bfa;border:1px solid rgba(124,106,245,.18)}
.sb-logo{font-size:1.3rem;font-weight:800;letter-spacing:-.03em;
  background:linear-gradient(135deg,#a78bfa,#5b8ef0,#22d3ee);
  background-size:200% auto; -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  animation:gradShift 4s linear infinite}
.sb-sub{font-size:.68rem;color:#252545 !important;letter-spacing:.07em;text-transform:uppercase}
.cbar-wrap{background:rgba(15,15,31,.9);border-radius:999px;height:5px;width:100%;margin:4px 0 2px}
.cbar-fill{background:linear-gradient(90deg,#7c6af5,#06b6d4);border-radius:999px;height:5px;
  background-size:200% auto;animation:gradShift 2.5s linear infinite}
.cbar-lbl{font-size:.74rem;color:#06b6d4;font-weight:600}
</style>
""", unsafe_allow_html=True)

init_db()
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.operator  = None

def sec_title(t):
    st.markdown(f'<div class="sec-bar"><span>{t}</span></div>', unsafe_allow_html=True)

def conf_bar(c):
    p = int((c or 0)*100)
    return (f'<div class="cbar-wrap"><div class="cbar-fill" style="width:{p}%"></div></div>'
            f'<span class="cbar-lbl">&nbsp;{p}%</span>')

def badge(t, k="pending"):
    return f'<span class="badge badge-{k}">{t}</span>'


# ══════════════════════════════════════════════════════════════════════════════
# LOGIN
# ══════════════════════════════════════════════════════════════════════════════
def show_login():
    st.markdown("""
    <style>
    .l-orb1{position:fixed;width:520px;height:520px;border-radius:50%;filter:blur(90px);
      pointer-events:none;background:radial-gradient(circle,rgba(124,106,245,.16) 0%,transparent 70%);
      top:-120px;left:-120px;animation:orb1m 11s ease-in-out infinite}
    .l-orb2{position:fixed;width:420px;height:420px;border-radius:50%;filter:blur(90px);
      pointer-events:none;background:radial-gradient(circle,rgba(6,182,212,.12) 0%,transparent 70%);
      bottom:-80px;right:-80px;animation:orb2m 13s ease-in-out infinite}
    .l-grid{position:fixed;inset:0;pointer-events:none;z-index:0;
      background-image:linear-gradient(rgba(124,106,245,.03) 1px,transparent 1px),
        linear-gradient(90deg,rgba(124,106,245,.03) 1px,transparent 1px);
      background-size:48px 48px;animation:gridPulse 6s ease-in-out infinite}
    .l-title{font-size:3.2rem;font-weight:800;text-align:center;letter-spacing:-.04em;
      background:linear-gradient(135deg,#a78bfa 0%,#5b8ef0 40%,#22d3ee 100%);
      background-size:200% auto; -webkit-background-clip:text; -webkit-text-fill-color:transparent;
      animation:gradShift 4s linear infinite;margin-bottom:6px;line-height:1.1}
    .l-sub{text-align:center;font-size:.75rem;color:#2e2e58;
      text-transform:uppercase;letter-spacing:.18em;margin-bottom:36px}
    .l-card{background:linear-gradient(145deg,rgba(14,14,30,.97),rgba(9,9,20,.98));
      border:1px solid rgba(124,106,245,.2);border-radius:20px;padding:38px 34px;
      position:relative;overflow:hidden;backdrop-filter:blur(24px);
      box-shadow:0 32px 80px rgba(0,0,0,.55),0 0 0 1px rgba(6,182,212,.04),
        inset 0 1px 0 rgba(255,255,255,.04)}
    .l-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;
      background:linear-gradient(90deg,transparent,#7c6af5,#06b6d4,transparent);
      background-size:200% auto;animation:gradShift 2.5s linear infinite}
    .l-label{font-size:.68rem;color:#363660;text-transform:uppercase;
      letter-spacing:.12em;margin-bottom:18px;font-weight:600}
    </style>
    <div class="l-grid"></div>
    <div class="l-orb1"></div>
    <div class="l-orb2"></div>
    <br><br>
    <div class="l-title">AccidentAI</div>
    <div class="l-sub">Real-Time Detection &amp; Management System</div>
    """, unsafe_allow_html=True)

    _, col, _ = st.columns([1, 1.05, 1])
    with col:
        st.markdown('<div class="l-card"><div class="l-label">Operator Sign In</div>', unsafe_allow_html=True)
        username = st.text_input("", placeholder="Username", label_visibility="collapsed", key="li_u")
        password = st.text_input("", type="password", placeholder="Password", label_visibility="collapsed", key="li_p")
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Sign In  →", use_container_width=True):
            if username and password:
                op = authenticate_operator(username, password)
                if op:
                    st.session_state.logged_in = True
                    st.session_state.operator  = op
                    log_activity(username, "login")
                    st.rerun()
                else:
                    st.error("Invalid credentials.")
            else:
                st.warning("Enter both fields.")
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('<p style="text-align:center;font-size:.68rem;color:#1e1e40;margin-top:14px">Default credentials: admin / admin123</p>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
def show_sidebar():
    op = st.session_state.operator
    with st.sidebar:
        st.markdown('<div class="sb-logo">AccidentAI</div>', unsafe_allow_html=True)
        st.markdown('<div class="sb-sub" style="margin-bottom:18px">Detection System</div>', unsafe_allow_html=True)

        role_kind = "admin" if op["role"] == "admin" else "op"
        role_lbl  = op["role"].capitalize()
        st.markdown(f"""
        <div style="padding:12px 14px;background:rgba(124,106,245,.07);border-radius:12px;
                    border:1px solid rgba(124,106,245,.12);margin-bottom:14px">
          <div style="font-size:.9rem;font-weight:600;color:#e2d9ff">{op['full_name'] or op['username']}</div>
          <div style="margin-top:6px;display:flex;align-items:center;gap:8px">
            <span class="badge badge-{role_kind}">{role_lbl}</span>
            <span style="font-size:.68rem;color:#363660">{op['username']}</span>
          </div>
        </div>""", unsafe_allow_html=True)

        nav = ["Dashboard", "Run Detection", "Accident Logs"]
        if op["role"] == "admin": nav.append("Admin Panel")
        nav.append("My Profile")
        page = st.radio("", nav, label_visibility="collapsed")
        st.divider()
        if st.button("Sign Out", use_container_width=True):
            log_activity(op["username"], "logout")
            st.session_state.logged_in = False
            st.session_state.operator  = None
            st.rerun()
        st.markdown(f'<div style="margin-top:14px;font-size:.65rem;color:#1e1e40">{datetime.now().strftime("%d %b %Y · %H:%M")}</div>', unsafe_allow_html=True)
    return page


# ══════════════════════════════════════════════════════════════════════════════
# DASHBOARD  — full-width, no cutoff, wavy chart, download report
# ══════════════════════════════════════════════════════════════════════════════
def page_dashboard():
    accidents = get_all_accidents()
    stats     = get_stats()
    total     = stats["total"] or 1
    appr_rate = round((stats["approved"] / total) * 100)
    pend      = max(0, stats["total"] - stats["approved"] - stats["deleted"])

    # ── Build chart data ──────────────────────────────────────────────────────
    if accidents:
        df = pd.DataFrame(accidents)
        df["ts"]   = pd.to_datetime(df["timestamp"], format="%Y%m%d_%H%M%S", errors="coerce")
        df["date"] = df["ts"].dt.strftime("%b %d")
        daily      = df.groupby("date").size().reset_index(name="n")
        days       = json.dumps(daily["date"].tolist())
        counts     = json.dumps(daily["n"].tolist())
        cvals      = json.dumps([round(float(c)*100,1) if c else 0 for c in df["confidence"].tolist()])
        cids       = json.dumps([f"#{int(i)}" for i in df["id"].tolist()])
        rows = ""
        for _, r in df.head(8).iterrows():
            ts2 = r["ts"].strftime("%Y-%m-%d %H:%M:%S") if pd.notna(r["ts"]) else str(r["timestamp"])
            c   = int((r["confidence"] or 0)*100)
            sc  = "appr" if r["approved"] else "pend"
            st2 = "APPROVED" if r["approved"] else "PENDING"
            rows += f"""<tr>
              <td class="tid">#{int(r['id'])}</td>
              <td class="tts">{ts2}</td>
              <td class="tcf">
                <div style="display:flex;align-items:center;gap:10px">
                  <div class="cbar"><div class="cfill" style="width:{c}%"></div></div>
                  <span class="cpct">{c}%</span>
                </div>
              </td>
              <td><span class="st-b st-{sc}">{st2}</span></td>
            </tr>"""
    else:
        days="[]"; counts="[]"; cvals="[]"; cids="[]"
        rows='<tr><td colspan="4" class="empty-row">No data yet — run detection to get started</td></tr>'

    tc = "ok" if stats["today"]==0 else "warn"
    tt = "No incidents" if stats["today"]==0 else "Active today"
    pc = "" if pend==0 else "warn"
    pt = "All clear" if pend==0 else "Needs attention"

    # ── Full HTML dashboard (self-contained, no cutoff) ───────────────────────
    html = f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700;800&display=swap');
@keyframes gradShift{{0%{{background-position:0% 50%}}50%{{background-position:100% 50%}}100%{{background-position:0% 50%}}}}
@keyframes fadeUp{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes cUp{{from{{opacity:0;transform:scale(.6)}}to{{opacity:1;transform:scale(1)}}}}
@keyframes waveMove{{0%{{d:path('M0,35 C150,10 300,60 450,35 C600,10 750,60 900,35 L900,70 L0,70 Z')}}
  50%{{d:path('M0,45 C150,65 300,20 450,45 C600,65 750,20 900,45 L900,70 L0,70 Z')}}
  100%{{d:path('M0,35 C150,10 300,60 450,35 C600,10 750,60 900,35 L900,70 L0,70 Z')}}}}

*{{box-sizing:border-box;margin:0;padding:0;font-family:'Space Grotesk',sans-serif;color:#f0eeff}}
body{{background:transparent;padding:0}}

/* ── Metric cards ── */
.grid5{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:16px;width:100%}}
.mc{{background:linear-gradient(145deg,rgba(18,18,38,.97),rgba(10,10,24,.99));
  border-radius:16px;padding:20px 18px;border:1px solid rgba(124,106,245,.15);
  position:relative;overflow:hidden;animation:fadeUp .45s ease both;
  transition:all .28s cubic-bezier(.4,0,.2,1)}}
.mc::before{{content:'';position:absolute;top:0;left:0;right:0;height:1.5px;
  background:linear-gradient(90deg,transparent,#7c6af5,#06b6d4,transparent);
  background-size:200% auto;animation:gradShift 3s linear infinite}}
.mc::after{{content:'';position:absolute;top:-50px;right:-50px;width:110px;height:110px;
  border-radius:50%;background:radial-gradient(circle,rgba(124,106,245,.07) 0%,transparent 70%)}}
.mc:hover{{border-color:rgba(6,182,212,.3);
  box-shadow:0 14px 44px rgba(124,106,245,.12),inset 0 0 40px rgba(6,182,212,.02);
  transform:translateY(-4px)}}
.mc:nth-child(1){{animation-delay:.04s}}.mc:nth-child(2){{animation-delay:.08s}}
.mc:nth-child(3){{animation-delay:.12s}}.mc:nth-child(4){{animation-delay:.16s}}
.mc:nth-child(5){{animation-delay:.20s}}
.mn{{font-size:2.1rem;font-weight:800;letter-spacing:-.03em;
  background:linear-gradient(135deg,#a78bfa,#5b8ef0,#22d3ee);background-size:200% auto;
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;
  animation:cUp .5s ease both,gradShift 4s linear infinite;line-height:1.1}}
.ml{{font-size:.63rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
  color:#363660;margin-top:5px}}
.md{{font-size:.7rem;margin-top:7px;font-weight:600}}
.md.ok{{color:#22d3ee}}.md.warn{{color:#f59e0b}}.md.good{{color:#a78bfa}}

/* ── Chart row ── */
.crow{{display:grid;grid-template-columns:1.6fr 1fr;gap:12px;margin-bottom:14px;
  animation:fadeUp .5s .28s ease both;width:100%}}
.cbox{{background:linear-gradient(145deg,rgba(12,12,26,.97),rgba(8,8,18,.99));
  border-radius:16px;padding:22px;border:1px solid rgba(124,106,245,.1);
  position:relative;overflow:hidden}}
.cbox::after{{content:'';position:absolute;bottom:0;left:0;right:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(6,182,212,.25),transparent)}}
.ct{{font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;
  color:#363660;margin-bottom:16px;display:flex;align-items:center;gap:8px}}
.ct::before{{content:'';width:3px;height:14px;border-radius:2px;
  background:linear-gradient(#7c6af5,#06b6d4);box-shadow:0 0 8px rgba(6,182,212,.4);flex-shrink:0}}

/* ── Activity table ── */
.atbl{{background:linear-gradient(145deg,rgba(12,12,26,.97),rgba(8,8,18,.99));
  border-radius:16px;padding:22px;border:1px solid rgba(124,106,245,.1);
  animation:fadeUp .5s .44s ease both;width:100%}}
table{{width:100%;border-collapse:collapse}}
th{{text-align:left;font-size:.61rem;color:#363660;text-transform:uppercase;
  letter-spacing:.08em;padding:0 0 12px;border-bottom:1px solid rgba(124,106,245,.08);font-weight:700}}
td{{padding:11px 0;border-bottom:1px solid rgba(124,106,245,.05);vertical-align:middle}}
tr:last-child td{{border-bottom:none}}
tr{{transition:background .15s}}
tr:hover td{{background:rgba(6,182,212,.025)}}
.tid{{color:#a78bfa;font-weight:700;width:50px;font-size:.86rem}}
.tts{{color:#5a5880;font-size:.82rem;padding-right:12px}}
.tcf{{width:220px;padding-right:12px}}
.cbar{{flex:1;background:rgba(15,15,31,.9);border-radius:99px;height:4px}}
.cfill{{background:linear-gradient(90deg,#7c6af5,#06b6d4);height:4px;border-radius:99px;
  background-size:200% auto;animation:gradShift 2.5s linear infinite}}
.cpct{{font-size:.74rem;color:#06b6d4;font-weight:700;min-width:32px;text-align:right}}
.st-b{{display:inline-block;padding:2px 10px;border-radius:20px;font-size:.67rem;font-weight:700;
  letter-spacing:.07em;text-transform:uppercase}}
.st-appr{{background:rgba(6,182,212,.1);color:#22d3ee;border:1px solid rgba(6,182,212,.24)}}
.st-pend{{background:rgba(124,106,245,.1);color:#a78bfa;border:1px solid rgba(124,106,245,.22)}}
.empty-row{{text-align:center;padding:32px;color:#363660;font-size:.9rem}}
canvas{{max-width:100%;display:block}}
</style>
</head><body>

<div class="grid5">
  <div class="mc"><div class="mn">{stats['total']}</div><div class="ml">Total Accidents</div><div class="md good">All time</div></div>
  <div class="mc"><div class="mn">{stats['today']}</div><div class="ml">Today</div><div class="md {tc}">{tt}</div></div>
  <div class="mc"><div class="mn">{stats['approved']}</div><div class="ml">Approved</div><div class="md good">{appr_rate}% rate</div></div>
  <div class="mc"><div class="mn">{pend}</div><div class="ml">Pending</div><div class="md {pc}">{pt}</div></div>
  <div class="mc"><div class="mn">{stats['operators']}</div><div class="ml">Operators</div><div class="md good">Active</div></div>
</div>

<div class="crow">
  <div class="cbox"><div class="ct">Accidents over time</div><canvas id="wc" height="160"></canvas></div>
  <div class="cbox"><div class="ct">Confidence scores</div><canvas id="bc" height="160"></canvas></div>
</div>

<div class="atbl">
  <div class="ct" style="margin-bottom:14px">Recent detections</div>
  <table>
    <thead><tr><th>ID</th><th>Timestamp</th><th>Confidence</th><th>Status</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>

<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script>
Chart.defaults.color="#363660";
Chart.defaults.font.family="Space Grotesk, sans-serif";
Chart.defaults.font.size=11;
const GR="rgba(124,106,245,0.06)";
const TIP={{
  backgroundColor:"rgba(10,10,22,0.97)",borderColor:"rgba(124,106,245,0.2)",
  borderWidth:1,titleColor:"#e2d9ff",bodyColor:"#06b6d4",padding:11,cornerRadius:9
}};

/* Accidents over time - line graph with clearly visible data points */
const wctx=document.getElementById("wc").getContext("2d");
const wg=wctx.createLinearGradient(0,0,0,220);
wg.addColorStop(0,"rgba(124,106,245,0.30)");
wg.addColorStop(0.55,"rgba(91,142,240,0.12)");
wg.addColorStop(1,"rgba(6,182,212,0.01)");
new Chart(wctx,{{
  type:"line",
  data:{{
    labels:{days},
    datasets:[{{
      data:{counts},
      borderColor:"#7c6af5",
      borderWidth:3,
      backgroundColor:wg,
      fill:true,
      tension:0.38,
      pointBackgroundColor:"#22d3ee",
      pointBorderColor:"#080810",
      pointBorderWidth:3,
      pointRadius:7,
      pointHoverRadius:10,
      pointHitRadius:18,
      spanGaps:true
    }}]
  }},
  options:{{
    responsive:true,
    animation:{{duration:1100,easing:"easeOutQuart"}},
    plugins:{{legend:{{display:false}},tooltip:TIP}},
    scales:{{
      x:{{grid:{{color:GR}},ticks:{{color:"#454568"}}}},
      y:{{grid:{{color:GR}},ticks:{{color:"#454568",stepSize:1,callback:v=>Number.isInteger(v)?v:""}},beginAtZero:true,grace:"20%"}}
    }}
  }}
}});

/* Bar chart - confidence */
const bctx=document.getElementById("bc").getContext("2d");
const bg2=bctx.createLinearGradient(0,0,0,200);
bg2.addColorStop(0,"rgba(124,106,245,0.75)");bg2.addColorStop(1,"rgba(6,182,212,0.32)");
new Chart(bctx,{{
  type:"bar",
  data:{{
    labels:{cids},
    datasets:[{{
      data:{cvals},
      backgroundColor:bg2,borderColor:"rgba(167,139,250,0.4)",
      borderWidth:1,borderRadius:6,borderSkipped:false,
      hoverBackgroundColor:"rgba(6,182,212,0.65)"
    }}]
  }},
  options:{{
    responsive:true,
    animation:{{duration:1000,easing:"easeOutBounce"}},
    plugins:{{legend:{{display:false}},tooltip:TIP}},
    scales:{{
      x:{{grid:{{color:GR}},ticks:{{color:"#454568"}}}},
      y:{{grid:{{color:GR}},ticks:{{color:"#454568",callback:v=>v+"%"}},beginAtZero:true,max:100}}
    }}
  }}
}});
</script>
</body></html>"""

    st.components.v1.html(html, height=860, scrolling=False)

    # ── Download report button ────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1,1,1])
    with col1:
        if accidents:
            df2 = pd.DataFrame(accidents)
            df2["ts"] = pd.to_datetime(df2["timestamp"], format="%Y%m%d_%H%M%S", errors="coerce")
            report_df = df2[["id","timestamp","frame_number","confidence","approved","approved_by","notes","latitude","longitude"]].copy()
            report_df.columns = ["ID","Timestamp","Frame","Confidence","Approved","Approved By","Notes","Latitude","Longitude"]
            csv = report_df.to_csv(index=False)
            st.download_button("⬇  Download Full Report (CSV)", data=csv,
                               file_name=f"accident_report_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                               mime="text/csv", use_container_width=True)
    with col2:
        if accidents:
            df3 = pd.DataFrame(accidents)
            approved_df = df3[df3["approved"]==1][["id","timestamp","confidence","approved_by"]]
            csv2 = approved_df.to_csv(index=False)
            st.download_button("⬇  Download Approved Only (CSV)", data=csv2,
                               file_name=f"approved_accidents_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                               mime="text/csv", use_container_width=True)
    with col3:
        log_data = get_activity_log(500)
        if log_data:
            log_df = pd.DataFrame(log_data)[["timestamp","username","action","details"]]
            st.download_button("⬇  Download Activity Log (CSV)", data=log_df.to_csv(index=False),
                               file_name=f"activity_log_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                               mime="text/csv", use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# RUN DETECTION
# ══════════════════════════════════════════════════════════════════════════════
def page_detection():
    st.markdown('<h2 class="grad-text" style="margin-bottom:20px">Run Detection</h2>', unsafe_allow_html=True)
    settings = get_all_settings()
    col1, col2 = st.columns([2,1])
    with col1:
        source = st.radio("Source", ["Upload video file","Webcam / RTSP"], horizontal=True)
        if source == "Upload video file":
            uploaded = st.file_uploader("Choose a video", type=["mp4","avi","mov","mkv"])
            rtsp_val = None
        else:
            uploaded = None
            rtsp_val = st.text_input("Camera index or RTSP URL", value="0")
    with col2:
        sec_title("Settings")
        conf  = st.slider("Confidence threshold", 0.1, 1.0,
                          float(settings.get("confidence_threshold",0.5)), step=0.05)
        fskip = st.slider("Frame skip", 1, 10, int(settings.get("frame_skip",3)),
                          help="Higher = faster, less precise")
        model = st.text_input("Model path", value="best.pt")
    st.divider()
    if st.button("Start Detection  ⚡", use_container_width=True):
        if not os.path.exists(model):
            st.error(f"Model '{model}' not found. Place best.pt in the app folder."); return
        try:
            from detector import AccidentDetector
        except ImportError as e:
            st.error(f"Import error: {e}"); return
        det = AccidentDetector(model, confidence_threshold=conf)
        det.frame_skip = fskip
        bar  = st.progress(0, text="Initialising…")
        info = st.empty()
        def cb(p): bar.progress(min(p,1.0), text=f"Processing — {int(p*100)}%")
        if source == "Upload video file":
            if not uploaded: st.warning("Please upload a video file."); return
            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
                f.write(uploaded.read()); vpath = f.name
        else:
            vpath = rtsp_val or "0"
        with st.spinner("Running YOLOv8 detection…"):
            det.process_video(vpath, progress_callback=cb)
        bar.progress(1.0, text="Complete")
        info.success(f"Detection finished — **{det.accident_count}** accident(s) found. Check Accident Logs.")
        log_activity(st.session_state.operator["username"], "run_detection",
                     details=f"{det.accident_count} accidents found")


# ══════════════════════════════════════════════════════════════════════════════
# ACCIDENT LOGS
# ══════════════════════════════════════════════════════════════════════════════
def page_accident_logs():
    op = st.session_state.operator
    st.markdown('<h2 class="grad-text" style="margin-bottom:20px">Accident Logs</h2>', unsafe_allow_html=True)

    # quick stats bar
    accidents_all = get_all_accidents(include_deleted=False)
    total_a = len(accidents_all)
    approved_a = sum(1 for a in accidents_all if a["approved"])
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Total Records", total_a)
    c2.metric("Approved", approved_a)
    c3.metric("Pending", total_a - approved_a)
    c4.metric("Archived", len([a for a in get_all_accidents(include_deleted=True) if a["deleted"]]))

    st.divider()
    tab_active, tab_archive = st.tabs(["Active Records", "Archived"])

    with tab_active:
        if not accidents_all:
            st.info("No accident records yet.")
        else:
            for acc in accidents_all:
                pct  = int((acc["confidence"] or 0)*100)
                stat = "Approved" if acc["approved"] else "Pending"
                bk   = "approved" if acc["approved"] else "pending"
                with st.expander(f"#{acc['id']}  ·  {acc['timestamp']}  ·  Conf {pct}%  ·  {stat}"):
                    col1, col2 = st.columns([1,1])
                    with col1:
                        st.markdown(f"**Frame:** `{acc['frame_number']}`")
                        st.markdown(f"**Location:** `{acc['latitude']}, {acc['longitude']}`")
                        st.markdown(f"**Status:** {badge(stat, bk)}", unsafe_allow_html=True)
                        if acc["approved_by"]:
                            st.markdown(f"**Approved by:** `{acc['approved_by']}`")
                        if acc["notes"]:
                            st.info(acc["notes"])
                        st.markdown(conf_bar(acc["confidence"]), unsafe_allow_html=True)
                        if acc["screenshot_path"] and os.path.exists(acc["screenshot_path"]):
                            st.image(acc["screenshot_path"], caption="Detection screenshot",
                                     use_container_width=True)
                    with col2:
                        sec_title("Downloads")
                        if acc["map_path"] and os.path.exists(acc["map_path"]):
                            with open(acc["map_path"],"r") as mf:
                                st.download_button("Hospital map (HTML)", data=mf.read(),
                                    file_name=f"map_{acc['id']}.html", mime="text/html",
                                    key=f"map_{acc['id']}", use_container_width=True)
                        if acc["clip_path"] and os.path.exists(acc["clip_path"]):
                            with open(acc["clip_path"],"rb") as cf:
                                st.download_button("Evidence clip (MP4)", data=cf.read(),
                                    file_name=f"clip_{acc['id']}.mp4", mime="video/mp4",
                                    key=f"clip_{acc['id']}", use_container_width=True)
                        # single-row CSV for this incident
                        row_csv = (f"id,timestamp,confidence,approved,approved_by,notes\n"
                                   f"{acc['id']},{acc['timestamp']},{acc['confidence']},"
                                   f"{acc['approved']},{acc['approved_by']},{acc['notes']}")
                        st.download_button("Incident report (CSV)", data=row_csv,
                            file_name=f"incident_{acc['id']}.csv", mime="text/csv",
                            key=f"csv_{acc['id']}", use_container_width=True)

                    st.markdown("---")
                    ca, cb2, cc = st.columns(3)
                    with ca:
                        nn = st.text_input("Add notes", value=acc["notes"] or "",
                                           key=f"n_{acc['id']}", placeholder="Notes…",
                                           label_visibility="collapsed")
                        if st.button("Save notes", key=f"sv_{acc['id']}"):
                            update_accident(acc["id"], notes=nn)
                            log_activity(op["username"],"update_notes","accidents",acc["id"])
                            st.rerun()
                    with cb2:
                        if not acc["approved"]:
                            if st.button("Approve", key=f"ap_{acc['id']}"):
                                update_accident(acc["id"], approved=1, approved_by=op["username"])
                                log_activity(op["username"],"approve","accidents",acc["id"])
                                st.rerun()
                        else:
                            if st.button("Revoke approval", key=f"rv_{acc['id']}"):
                                update_accident(acc["id"], approved=0, approved_by=None)
                                log_activity(op["username"],"revoke","accidents",acc["id"])
                                st.rerun()
                    with cc:
                        if st.button("Archive", key=f"ar_{acc['id']}"):
                            soft_delete_accident(acc["id"], op["username"]); st.rerun()

    with tab_archive:
        archived = [a for a in get_all_accidents(include_deleted=True) if a["deleted"]]
        if not archived:
            st.info("No archived records.")
        else:
            for acc in archived:
                with st.expander(f"#{acc['id']}  ·  {acc['timestamp']}  ·  archived"):
                    c1,c2,c3 = st.columns(3)
                    with c1: st.markdown(f"Confidence: **{int((acc['confidence'] or 0)*100)}%**")
                    with c2:
                        if st.button("Restore", key=f"rs_{acc['id']}"):
                            restore_accident(acc["id"], op["username"]); st.rerun()
                    with c3:
                        if op["role"]=="admin":
                            if st.button("Delete permanently", key=f"hd_{acc['id']}"):
                                hard_delete_accident(acc["id"], op["username"]); st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN PANEL
# ══════════════════════════════════════════════════════════════════════════════
def page_admin():
    op = st.session_state.operator
    if op["role"] != "admin":
        st.error("Access denied — Admin only."); return

    st.markdown('<h2 class="grad-text" style="margin-bottom:20px">Admin Panel</h2>', unsafe_allow_html=True)
    t1,t2,t3,t4 = st.tabs(["Operators","System Settings","Activity Log","Change Password"])

    with t1:
        sec_title("Active Operators")
        for o in get_all_operators():
            rb = "Admin" if o["role"]=="admin" else "Operator"
            with st.expander(f"{o['username']}  ·  {o['full_name'] or '—'}  ·  {rb}{'  · inactive' if not o['active'] else ''}"):
                c1,c2 = st.columns(2)
                with c1:
                    fn=st.text_input("Full name",  value=o["full_name"] or "", key=f"fn_{o['id']}")
                    em=st.text_input("Email",       value=o["email"] or "",     key=f"em_{o['id']}")
                    tg=st.text_input("Telegram ID", value=o["telegram_chat_id"] or "", key=f"tg_{o['id']}")
                with c2:
                    rl=st.selectbox("Role",["admin","operator"],
                                    index=0 if o["role"]=="admin" else 1,key=f"rl_{o['id']}")
                    ac=st.checkbox("Active",value=bool(o["active"]),key=f"ac_{o['id']}")
                    st.caption(f"Last login: {o['last_login'] or 'Never'}")
                    st.caption(f"Created: {str(o['created_at'])[:10]}")
                ca,cb2,cc = st.columns(3)
                with ca:
                    if st.button("Update",key=f"upd_{o['id']}"):
                        update_operator(o["id"],fn,em,rl,tg,ac,op["username"])
                        st.success("Updated."); st.rerun()
                with cb2:
                    np2=st.text_input("New password",type="password",key=f"npw_{o['id']}",
                                      placeholder="New password", label_visibility="collapsed")
                    if st.button("Set password",key=f"spw_{o['id']}"):
                        if np2: change_password(o["id"],np2,op["username"]); st.success("Done.")
                        else: st.warning("Enter a password.")
                with cc:
                    if o["username"]!=op["username"]:
                        if st.button("Delete",key=f"dop_{o['id']}"):
                            delete_operator(o["id"],op["username"]); st.rerun()

        st.divider()
        sec_title("Add New Operator")
        with st.form("add_op_form", clear_on_submit=True):
            c1,c2 = st.columns(2)
            with c1:
                nu=st.text_input("Username *"); np3=st.text_input("Password *",type="password")
                nr=st.selectbox("Role",["operator","admin"])
            with c2:
                nf=st.text_input("Full name"); ne=st.text_input("Email")
                ntg=st.text_input("Telegram chat ID")
            if st.form_submit_button("Add Operator"):
                if nu and np3:
                    ok,msg=add_operator(nu,np3,nr,nf,ne,ntg,op["username"])
                    if ok: st.success(msg); st.rerun()
                    else: st.error(msg)
                else: st.warning("Username and password required.")

    with t2:
        settings=get_all_settings()
        sec_title("Detection Parameters")
        c1,c2,c3=st.columns(3)
        with c1: cv=st.number_input("Confidence",0.0,1.0,float(settings.get("confidence_threshold",0.5)),step=0.05)
        with c2: cd=st.number_input("Cooldown (s)",1,120,int(settings.get("alert_cooldown",5)))
        with c3: md=st.number_input("Min detections",1,20,int(settings.get("min_consecutive_detections",3)))
        c1,c2,c3=st.columns(3)
        with c1: cb_=st.number_input("Clip before (s)",1,30,int(settings.get("clip_before_seconds",5)))
        with c2: ca_=st.number_input("Clip after (s)",1,30,int(settings.get("clip_after_seconds",5)))
        with c3: fs=st.number_input("Frame skip",1,10,int(settings.get("frame_skip",3)))
        sec_title("Location")
        c1,c2=st.columns(2)
        with c1: lv=st.text_input("Latitude",value=settings.get("location_lat","19.1197"))
        with c2: lo=st.text_input("Longitude",value=settings.get("location_lon","72.8468"))
        sec_title("Telegram Bots")
        c1,c2=st.columns(2)
        with c1:
            bt1=st.text_input("Bot 1 token",value=settings.get("telegram_bot_1_token",""),type="password")
            bc1=st.text_input("Bot 1 chat ID",value=settings.get("telegram_chat_id_1",""))
        with c2:
            bt2=st.text_input("Bot 2 token",value=settings.get("telegram_bot_2_token",""),type="password")
            bc2=st.text_input("Bot 2 chat ID",value=settings.get("telegram_chat_id_2",""))
        if st.button("Save All Settings  ✓", use_container_width=True):
            for k,v in {"confidence_threshold":str(cv),"alert_cooldown":str(cd),
                        "min_consecutive_detections":str(md),"clip_before_seconds":str(cb_),
                        "clip_after_seconds":str(ca_),"frame_skip":str(fs),
                        "location_lat":lv,"location_lon":lo,
                        "telegram_bot_1_token":bt1,"telegram_chat_id_1":bc1,
                        "telegram_bot_2_token":bt2,"telegram_chat_id_2":bc2}.items():
                update_setting(k,v,op["username"])
            log_activity(op["username"],"update_settings")
            st.success("Settings saved.")

    with t3:
        sec_title("Operator Activity Log")
        limit=st.slider("Show last N entries",20,500,100)
        logs=get_activity_log(limit)
        if logs:
            ldf=pd.DataFrame(logs)[["timestamp","username","action","target_table","target_id","details"]]
            ldf.columns=["Timestamp","Operator","Action","Table","Record","Details"]
            st.dataframe(ldf,use_container_width=True,hide_index=True)
            st.download_button("Export Activity Log CSV", data=ldf.to_csv(index=False),
                               file_name="activity_log.csv",mime="text/csv")
        else: st.info("No activity logged yet.")

    with t4:
        sec_title("Change Your Password")
        with st.form("admin_pw"):
            cur=st.text_input("Current password",type="password")
            n1=st.text_input("New password",type="password")
            n2=st.text_input("Confirm password",type="password")
            if st.form_submit_button("Update Password"):
                if not authenticate_operator(op["username"],cur): st.error("Current password incorrect.")
                elif n1!=n2: st.error("Passwords do not match.")
                elif len(n1)<6: st.warning("Minimum 6 characters.")
                else: change_password(op["id"],n1,op["username"]); st.success("Password updated.")


# ══════════════════════════════════════════════════════════════════════════════
# MY PROFILE
# ══════════════════════════════════════════════════════════════════════════════
def page_profile():
    op=st.session_state.operator
    st.markdown('<h2 class="grad-text" style="margin-bottom:20px">My Profile</h2>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="g-card" style="margin-bottom:20px">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;font-size:.88rem">
        <div><div style="font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#363660;margin-bottom:4px">Username</div>
          <div style="color:#e2d9ff;font-weight:600">{op['username']}</div></div>
        <div><div style="font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#363660;margin-bottom:4px">Role</div>
          <span class="badge badge-{'admin' if op['role']=='admin' else 'op'}">{op['role'].capitalize()}</span></div>
        <div><div style="font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#363660;margin-bottom:4px">Email</div>
          <div style="color:#e2d9ff">{op['email'] or '—'}</div></div>
        <div><div style="font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#363660;margin-bottom:4px">Telegram ID</div>
          <div style="color:#e2d9ff;font-family:monospace">{op['telegram_chat_id'] or '—'}</div></div>
        <div><div style="font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#363660;margin-bottom:4px">Account created</div>
          <div style="color:#e2d9ff">{str(op['created_at'])[:10] if op['created_at'] else '—'}</div></div>
        <div><div style="font-size:.63rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:#363660;margin-bottom:4px">Last login</div>
          <div style="color:#e2d9ff">{str(op['last_login'])[:19] if op['last_login'] else '—'}</div></div>
      </div>
    </div>""", unsafe_allow_html=True)
    sec_title("Change Password")
    with st.form("profile_pw"):
        cur=st.text_input("Current password",type="password")
        n1 =st.text_input("New password",type="password")
        n2 =st.text_input("Confirm password",type="password")
        if st.form_submit_button("Update Password"):
            if not authenticate_operator(op["username"],cur): st.error("Current password incorrect.")
            elif n1!=n2: st.error("Passwords do not match.")
            elif len(n1)<6: st.warning("Minimum 6 characters.")
            else: change_password(op["id"],n1,op["username"]); st.success("Password updated.")


# ══════════════════════════════════════════════════════════════════════════════
# ROUTER
# ══════════════════════════════════════════════════════════════════════════════
if not st.session_state.logged_in:
    show_login()
else:
    page = show_sidebar()
    if   page == "Dashboard":       page_dashboard()
    elif page == "Run Detection":   page_detection()
    elif page == "Accident Logs":   page_accident_logs()
    elif page == "Admin Panel":     page_admin()
    elif page == "My Profile":      page_profile()