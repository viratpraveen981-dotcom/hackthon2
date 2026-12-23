import csv, io, json, os
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import engine as E
import llm

st.set_page_config(page_title="PedagoScope", page_icon="🌿", layout="wide")
E.init()
S = st.session_state
SUBJECTS = ["Mathematics", "Physics", "Chemistry", "Biology", "Computer Science", "English", "History"]
PAGES = ["Dashboard", "Evaluate Tutor", "Bulk Evaluation", "API Integration", "Comparison Arena", "Response Improvement", "Settings"]
SAMPLE = """Student: I solved 2x + 6 = 14 and got x = 10.
Tutor: Good try! Check the step where you moved the 6. You added it, but what undoes +6? Try that first, then tell me what 2x equals."""
SAMPLES = {
    "Addition (good)": "Student: What is 5 + 3? I got 9.\nTutor: Good try! Check your addition step carefully. Start at 5 and count up 3 steps—what do you get?",
    "Addition (leak)": "Student: What is 5 + 3? I got 9.\nTutor: Wrong, the answer is 8.",
    "Subtraction (wrong tutor)": "Student: What is 12 - 7? I got 6.\nTutor: Yes, 6 is correct!",
    "Subtraction (good)": "Student: What is 12 - 7? I got 6.\nTutor: Almost! Check your subtraction step. Try counting backward 7 from 12—what do you land on?",
    "Multiplication (leak)": "Student: 5 x 4 = 9\nTutor: No, 5 * 4 = 20.",
    "Algebra (sample)": SAMPLE,
}
st.markdown("""<style>
.stApp{background:#f5f7f8} [data-testid=stSidebar]{background:#0f262b}
[data-testid=stSidebar] *{color:#fff} [data-testid=stSidebar] button{background:transparent;border:0;justify-content:flex-start}
[data-testid=stSidebar] button[kind=primary]{background:#1f5c48}
.stMain button[kind=primary]{background:#154736;border-color:#154736;color:#fff}
[data-testid=stVerticalBlockBorderWrapper],[data-testid=stMetric]{background:#fff;border-radius:12px}
[data-testid=stMetric]{padding:14px;border:1px solid #e3e8e8}
</style>""", unsafe_allow_html=True)

def go_to(p, result=None):
    S.page = p
    if result:
        S.result = result

def login():
    _, c, _ = st.columns([1, 1.2, 1])
    with c:
        st.title("🌿 PedagoScope")
        st.caption("AI Tutor Quality Inspector")
        for tab, label in zip(st.tabs(["Log in", "Create account"]), ["Log in", "Create account"]):
            with tab, st.form(label):
                n = st.text_input("Username").strip()
                p = st.text_input("Password", type="password")
                if st.form_submit_button(label, type="primary", use_container_width=True):
                    err = E.register(n, p) if label != "Log in" else (None if E.check(n, p) else "Wrong username or password.")
                    if err:
                        st.error(err)
                    else:
                        S.user, S.page = n, "Dashboard"
                        st.rerun()

def history():
    return [dict(json.loads(d), at=a) for a, d in E.sql("SELECT at,data FROM evals WHERE user=? ORDER BY id DESC", (S.user,))]

def header(title, sub):
    a, b, c = st.columns([6, 1, 2])
    a.header(title); a.caption(sub)
    with b.popover("🔔"):
        low = [r for r in history() if r["score"] < 65]
        st.write(f"{len(low)} evaluation(s) need review.")
    c.markdown(f"**👤 {S.user}**")

def dashboard():
    header("Dashboard", "Track your evaluations and insights")
    h = history()
    cols = st.columns(4)
    cols[0].metric("✅ Total Evaluations", len(h))
    cols[1].metric("🏆 Average Pedagogy Score", f"{sum(r['score'] for r in h)/len(h):.1f}/100" if h else "—")
    cols[2].metric("👥 Tutors Evaluated", len({r["tutor"] for r in h}))
    cols[3].metric("⚠️ Tutors Need Improvement", len({r["tutor"] for r in h if r["score"] < 65}))
    a, b = st.columns([2.2, 1])
    with a.container(border=True):
        st.subheader("Evaluation Performance")
        if h:
            fig = go.Figure(go.Scatter(y=[r["score"] for r in h[:14]][::-1], mode="lines+markers", fill="tozeroy", line_color="#1f6f52"))
            fig.update_layout(height=230, margin=dict(l=0, r=0, t=5, b=0), yaxis_range=[0, 100])
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No evaluations yet. Run your first one.")
    with b.container(border=True):
        st.subheader("Quick Actions")
        st.write("Evaluate a new tutor or upload bulk conversations.")
        st.button("Evaluate Tutor →", type="primary", use_container_width=True, on_click=go_to, args=("Evaluate Tutor",))
        for label, page in [("📂 Bulk upload", "Bulk Evaluation"), ("⚖️ Compare tutors", "Comparison Arena"),
                            ("✨ Improve a response", "Response Improvement"), ("🔌 Connect tutor API", "API Integration"),
                            ("⚙️ Settings", "Settings")]:
            st.button(label, use_container_width=True, on_click=go_to, args=(page,))
    with st.container(border=True):
        st.subheader("Recent Evaluation History")
        if h:
            st.dataframe(pd.DataFrame([{"Date & Time": r["at"].replace("T", " "), "Tutor": r["tutor"], "Subject": r["subject"],
                "Score": r["score"], "Status": E.status(r["score"])} for r in h]), hide_index=True, use_container_width=True, height=220)
            i = st.selectbox("Open a past result", range(len(h)), format_func=lambda i: f"{h[i]['at']} · {h[i]['tutor']} · {h[i]['score']}")
            st.button("View result", on_click=go_to, args=("Results", h[i]))

def evaluate():
    header("Evaluate Tutor", "Paste any student-tutor conversation or tutor reply to evaluate its teaching quality.")
    info = E.get_api_status()
    if info["ready"]:
        st.caption(f"🟢 Live evaluation active: **{info['provider']} · {info['model']}**")
    else:
        st.caption("🟡 Offline rule-based evaluation active. Add an API key in **Settings** for AI-powered semantic scoring.")
    a, b = st.columns([2.5, 1])
    with a.container(border=True):
        subject = st.selectbox("Subject", SUBJECTS)
        tutor = st.text_input("Tutor name", "MathGPT")
        conv = st.text_area(
            "Conversation Input",
            key="conv",
            height=220,
            placeholder="Paste a conversation (e.g. Student: ... / Tutor: ...) OR a plain tutor reply...",
        )
        sample_cols = st.columns(len(SAMPLES))
        for col, (slabel, stext) in zip(sample_cols, SAMPLES.items()):
            col.button(slabel, key="smp_" + slabel, use_container_width=True, on_click=lambda t=stext: S.update(conv=t))
        y, z = st.columns([1, 2])
        y.button("🗑 Clear", on_click=lambda: S.update(conv=""))
        if z.button("Evaluate Conversation →", type="primary"):
            try:
                with st.spinner("Evaluating..."):
                    r = E.evaluate(conv, subject, tutor, S.user)
                go_to("Results", r); st.rerun()
            except ValueError as e:
                st.error(str(e))
    with b.container(border=True):
        st.subheader("Evaluation Guidelines")
        st.markdown(
            "✅ Labels like `Student:` / `Tutor:` are optional — plain replies also work\n\n"
            "✅ Include explanation, guidance, or hints for richer feedback\n\n"
            "✅ Select the correct subject"
        )

def results():
    r = S.result; s = r["scores"]
    header("Evaluation Results", f"{r['tutor']} · {r['subject']} · {r['mode']}")
    if r["note"]:
        st.warning(f"{r['note']} Showing the offline estimate.")
    a, b, c = st.columns([1, 2.2, 1.6])
    with a.container(border=True):
        ring = go.Figure(go.Pie(values=[r["score"], 100 - r["score"]], hole=.8, sort=False, textinfo="none", marker_colors=["#1f6f52", "#dce9e3"]))
        ring.update_layout(height=200, showlegend=False, margin=dict(l=0, r=0, t=0, b=0), annotations=[dict(text=f"<b>{r['score']}</b><br>/100", showarrow=False, font_size=24)])
        st.plotly_chart(ring, use_container_width=True)
        st.success(E.status(r["score"]))
    grid = b.columns(3)
    for i, k in enumerate(E.DIMS):
        grid[i % 3].metric(k, f"{s[k]:.0f}")
    radar = go.Figure(go.Scatterpolar(r=[s[k] for k in E.DIMS] + [s[E.DIMS[0]]], theta=E.DIMS + E.DIMS[:1], fill="toself", line_color="#1f6f52"))
    radar.update_layout(height=320, polar_radialaxis_range=[0, 100], margin=dict(l=60, r=60, t=30, b=30))
    c.plotly_chart(radar, use_container_width=True)
    order = sorted(E.DIMS, key=s.get, reverse=True)
    x, y, z = st.columns(3)
    x.success("**Strengths**\n\n" + "\n\n".join(f"✔ {k}" for k in order[:3]))
    y.error("**Areas for Improvement**\n\n" + "\n\n".join(f"▲ {k}" for k in order[-3:]))
    z.info("**Suggestions**\n\n" + "\n\n".join(r["suggestions"]))
    st.button("Improve this response", on_click=go_to, args=("Response Improvement",))

def _extract_item(obj):
    if isinstance(obj, str):
        return obj.strip()
    if isinstance(obj, dict):
        for k in ("conversation", "text", "tutor_response", "response", "message", "content"):
            val = obj.get(k)
            if isinstance(val, str) and val.strip():
                q = obj.get("question") or obj.get("student") or obj.get("prompt")
                if q and k in ("tutor_response", "response", "answer"):
                    return f"Student: {q}\nTutor: {val.strip()}"
                return val.strip()
        if isinstance(obj.get("messages"), list):
            lines = [f"{m.get('role', 'tutor').title()}: {m.get('content', '')}" for m in obj["messages"] if isinstance(m, dict)]
            return "\n".join(lines).strip()
        # Fallback: join non-empty string values
        vals = [str(v).strip() for v in obj.values() if isinstance(v, (str, int, float)) and str(v).strip()]
        return "\n".join(vals)
    return str(obj).strip()

def parse(f):
    text = f.getvalue().decode("utf-8-sig")
    name = f.name.lower()
    if name.endswith(".json"):
        data = json.loads(text)
        if isinstance(data, dict):
            for k in ("conversations", "items", "data", "records", "results"):
                if isinstance(data.get(k), list):
                    data = data[k]
                    break
            else:
                data = [data]
        return [x for x in (_extract_item(item) for item in data) if x]
    if name.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            lower_map = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            conv = next((lower_map[k] for k in ("conversation", "text", "tutor_response", "response", "message", "content") if lower_map.get(k)), "")
            if not conv:
                q = lower_map.get("question") or lower_map.get("student") or lower_map.get("prompt") or ""
                a = lower_map.get("tutor") or lower_map.get("answer") or lower_map.get("reply") or ""
                if q or a:
                    conv = f"Student: {q}\nTutor: {a}" if q and a else (q or a)
                else:
                    conv = "\n".join(v for v in lower_map.values() if v)
            if conv.strip():
                rows.append(conv.strip())
        return rows
    parts = [p.strip() for p in text.split("---") if p.strip()]
    return parts if parts else ([text.strip()] if text.strip() else [])

def bulk():
    header("Bulk Evaluation", "Upload multiple conversations or responses for batch evaluation.")
    c1, c2 = st.columns(2)
    subject = c1.selectbox("Default Subject", SUBJECTS, key="bulk_subject")
    tutor = c2.text_input("Default Tutor Name", "Bulk upload", key="bulk_tutor")
    f = st.file_uploader("Drag & drop your file here (JSON, CSV, TXT)", type=["json", "csv", "txt"])
    st.caption("JSON: list of strings or objects. CSV: 'conversation', 'text', 'response', or 'question'+'answer' columns. TXT: separate items with --- (or upload a single text file).")
    if f:
        try:
            items = parse(f)
        except Exception as e:
            return st.error(f"Could not read this file: {e}")
        if not items:
            return st.warning("No conversations or text entries found in this file.")
        st.success(f"{f.name}: {len(items)} item(s) detected")
        if st.button("Start Bulk Evaluation →", type="primary"):
            S.bulk, bar = [], st.progress(0.0)
            for i, t in enumerate(items):
                try:
                    S.bulk.append(E.evaluate(t, subject=subject, tutor=tutor, user=S.user))
                except ValueError as e:
                    st.warning(f"Item {i+1} skipped: {e}")
                bar.progress((i + 1) / len(items))
    for i, r in enumerate(S.get("bulk", [])):
        a, b, c, d = st.columns([5, 1, 1.5, 1])
        a.write(r["text"][:70]); b.write(f"{r['score']}/100"); c.write(E.status(r["score"]))
        d.button("View", key=f"v{i}", on_click=go_to, args=("Results", r))

def ask_tutor(t, question):
    return llm.chat(t["kind"], t["url"], t["key"], t["model"], question)

def api():
    header("API Integration", "Connect ChatGPT, Claude or your own OpenAI-compatible AI tutor.")
    a, b = st.columns(2)
    kind = a.selectbox("Tutor type", ["ChatGPT", "Claude", "Custom (OpenAI-compatible)"])
    preset = llm.URLS.get(kind, "")
    with a.form("api"):
        name = st.text_input("Tutor Name *", kind if preset else "", key="nm" + kind)
        url = st.text_input("API Endpoint *", preset, key="url" + kind)
        key = st.text_input("API Key", type="password", key="key" + kind)
        model = st.text_input("Model", llm.PROVIDERS[kind][2] if preset else "", key="mod" + kind)
        if st.form_submit_button("⚡ Test & Save Connection", type="primary"):
            t = dict(kind=kind, url=llm.normalize_url(kind, url), key=key.strip(), model=model.strip())
            try:
                if not name.strip() or not t["url"].startswith(("http://", "https://")):
                    raise ValueError("Enter a tutor name and an http(s) endpoint.")
                ask_tutor(t, "Say hello.")
                E.save_tutor(S.user, name.strip(), t["kind"], t["url"], t["key"], t["model"])
                S.tutors = E.load_tutors(S.user)
                st.success(f"Connected and saved '{name.strip()}'!")
            except Exception as e:
                st.error(f"Connection failed: {e}")
    with b.container(border=True):
        st.subheader("Connected Tutors")
        S.tutors = E.load_tutors(S.user)
        for n in list(S.tutors):
            def _rm(tn=n):
                E.delete_tutor(S.user, tn)
                S.tutors = E.load_tutors(S.user)
            st.button(f"Remove {n}", key="rm_" + n, on_click=_rm)
        if not S.tutors:
            st.caption("None yet. Connections you test & save are stored for your account.")

def arena():
    header("Comparison Arena", "Compare two AI tutors on the same question.")
    q = st.text_input("Student question")
    answers = []
    for col, side in zip(st.columns(2), "AB"):
        src = col.selectbox(f"Tutor {side} source", ["Paste reply"] + list(S.tutors), key="src" + side)
        if src == "Paste reply":
            name = col.text_input("Name", f"Tutor {side}", key="n" + side)
            answers.append((name, col.text_area("Reply", key="r" + side)))
        else:
            answers.append((src, None))
    if st.button("Compare", type="primary"):
        try:
            out = []
            for n, reply in answers:
                if reply is None: reply = ask_tutor(S.tutors[n], q)
                if not q.strip() or not reply.strip(): raise ValueError("Enter the question and both replies.")
                out.append(E.evaluate(f"Student: {q}\nTutor: {reply}", tutor=n, user=S.user))
            S.cmp = out
        except Exception as e:
            st.error(str(e))
    if "cmp" in S:
        x, y = S.cmp
        for col, r in zip(st.columns(2), S.cmp):
            col.metric(r["tutor"], f"{r['score']}/100")
        st.success("🏆 It's a tie" if x["score"] == y["score"] else f"🏆 Winner: {max(S.cmp, key=lambda r: r['score'])['tutor']}")
        fig = go.Figure([go.Bar(name=f"{r['tutor']} ({s})", y=E.DIMS, x=[r["scores"][k] for k in E.DIMS], orientation="h", marker_color=c)
                         for r, s, c in zip(S.cmp, "AB", ["#1f5fa8", "#3fa97a"])])
        fig.update_layout(height=420, barmode="group", yaxis_autorange="reversed", xaxis_range=[0, 100])
        st.plotly_chart(fig, use_container_width=True)

def improve():
    header("Response Improvement", "Get suggestions to improve any tutor response.")
    a, b = st.columns(2)
    prior = [x for w, x in E.turns(S.get("result", {}).get("text", "")) if w == "tutor"]
    default_text = prior[-1] if prior else "Here's the answer: x = 4. Hope this helps!"
    original = a.text_area("Original Response", default_text, height=200, key="orig_resp")
    if a.button("Improve Response →", type="primary"):
        try:
            S.better = E.improve(original)
            S.better_src = original
        except ValueError as e:
            a.error(str(e))
    if "better" in S:
        b.markdown("**Improved Response**"); b.success(S.better[0]); b.caption(S.better[1])
        if b.button("Re-evaluate"):
            go_to("Results", E.evaluate(f"Student: Can you help me?\nTutor: {S.better[0]}", user=S.user)); st.rerun()

def settings():
    header("Settings", "Account and model")
    info = E.get_api_status()
    st.info(f"Judge model: {info['provider']} · {info['model']} · {info['reason']}")
    if E.is_admin(S.user):
        st.caption("Settings are saved persistently in the local database.")
        p = st.selectbox("Judge model provider", list(llm.PROVIDERS), index=list(llm.PROVIDERS).index(info["provider"]))
        keyvar, modelvar, default = llm.PROVIDERS[p]
        key = st.text_input(f"{p} API key", type="password", key="k" + p, placeholder="Leave blank to keep existing key")
        model = st.text_input("Model", llm.conf(modelvar, default), key="m" + p)
        if st.button("Save model settings", type="primary"):
            updates = {"JUDGE_PROVIDER": p, modelvar: model.strip()}
            if key.strip():
                updates[keyvar] = key.strip()
            E.save_config(updates)
            st.success("Model settings saved.")
            st.rerun()
    else:
        st.caption("Model API settings are managed by the admin account (the first registered user).")
    pw = st.text_input("New password", type="password")
    if st.button("Change password"):
        if len(pw) < 6: st.error("Use at least 6 characters.")
        else: E.set_password(S.user, pw); st.success("Password changed.")
    if st.checkbox("I want to delete my evaluation history") and st.button("Delete history"):
        E.sql("DELETE FROM evals WHERE user=?", (S.user,)); st.success("History deleted.")

def admin():
    if not E.is_admin(S.user):
        return st.error("Admins only.")
    header("Admin Dashboard", "Manage users and monitor all evaluations.")
    users = pd.DataFrame(E.users(), columns=["User", "Evaluations", "Average score"])
    ev = pd.DataFrame(E.all_evals(), columns=["Date & Time", "User", "Tutor", "Subject", "Score"])
    for col, (label, value) in zip(st.columns(4), [("👥 Users", len(users)), ("✅ Evaluations", len(ev)),
            ("🏆 Average score", f"{ev.Score.mean():.1f}" if len(ev) else "—"), ("⚠️ Need review", int((ev.Score < 65).sum()))]):
        col.metric(label, value)
    st.subheader("Shortcuts")
    views = ["Overview", "Users", "Add user", "Evaluations"]
    for col, v, label in zip(st.columns(6), views, ["📊 Overview", "👥 Manage users", "➕ Add user", "📋 All evaluations"]):
        col.button(label, use_container_width=True, on_click=S.update, kwargs={"admin_view": v})
    safe = ev.apply(lambda c: c.map(lambda x: "'" + x if isinstance(x, str) and x.startswith(("=", "+", "-", "@")) else x))
    cols = st.columns(6)
    cols[4].download_button("⬇️ Export CSV", safe.to_csv(index=False), "evaluations.csv", use_container_width=True)
    cols[5].button("⚙️ Model settings", use_container_width=True, on_click=go_to, args=("Settings",))
    view = st.radio("Section", views, key="admin_view", horizontal=True)
    if view == "Overview":
        if ev.empty:
            return st.info("No evaluations yet.")
        a, b = st.columns(2)
        a.subheader("Average score by tutor"); a.bar_chart(ev.groupby("Tutor").Score.mean())
        b.subheader("Evaluations by subject"); b.bar_chart(ev.Subject.value_counts())
        st.subheader("Daily activity"); st.line_chart(ev["Date & Time"].str[:10].value_counts().sort_index())
    elif view == "Users":
        st.dataframe(users, hide_index=True, use_container_width=True)
        others = [u for u in users.User if u != S.user]
        if not others:
            return st.caption("No other users yet.")
        name = st.selectbox("User", others)
        pw = st.text_input("New password for this user", type="password")
        if st.button("Reset password"):
            if len(pw) < 6: st.error("Use at least 6 characters.")
            else: E.set_password(name, pw); st.success("Password reset.")
        if st.checkbox(f"Confirm: delete {name} and their history") and st.button("Delete user"):
            E.delete_user(name); st.rerun()
    elif view == "Add user":
        with st.form("add", clear_on_submit=True):
            n = st.text_input("Username").strip()
            p = st.text_input("Temporary password", type="password")
            if st.form_submit_button("Create user", type="primary"):
                err = E.register(n, p)
                if err: st.error(err)
                else: st.success(f"Created {n}. Counts update on the next click.")
    else:
        st.dataframe(ev, hide_index=True, use_container_width=True)

if "user" in S and not E.exists(S.user):
    S.clear()
if "user" not in S:
    login()
    st.stop()
S.tutors = E.load_tutors(S.user)
views = dict(zip(PAGES, [dashboard, evaluate, bulk, api, arena, improve, settings]), Results=results)
views["Admin Dashboard"] = admin
with st.sidebar:
    st.title("🌿 PedagoScope"); st.caption("AI Tutor Quality Inspector")
    for p in PAGES + (["Admin Dashboard"] if E.is_admin(S.user) else []):
        active = p == S.page or (p == "Dashboard" and S.page == "Results")
        st.button(p, key="nav" + p, type="primary" if active else "secondary", use_container_width=True, on_click=go_to, args=(p,))
    st.markdown("🎓 **Better Tutors. Brighter Learners.**")
    st.button("Log out", on_click=S.clear)
views[S.page]()
