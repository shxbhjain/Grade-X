import streamlit as st
import pandas as pd
import io
from dotenv import load_dotenv

load_dotenv()

from llm_processor import analyze_email, analyze_email_dummy
from email_fetcher import fetch_imap_emails, load_sample_emails

st.set_page_config(page_title="Grade-X — Inbox Agent", layout="wide")
st.title("GradeX — Inbox Intelligence Agent")

if "imap_host" not in st.session_state:
    st.session_state.imap_host = "imap.gmail.com"
if "email_address" not in st.session_state:
    st.session_state.email_address = ""
if "app_password" not in st.session_state:
    st.session_state.app_password = ""
if "use_dummy" not in st.session_state:
    st.session_state.use_dummy = False
if "fetch_count" not in st.session_state:
    st.session_state.fetch_count = 10
if "emails" not in st.session_state:
    st.session_state.emails = []
if "last_categories" not in st.session_state:
    st.session_state.last_categories = ["primary", "updates"]

st.sidebar.header("Connection & Controls")

st.session_state.imap_host = st.sidebar.text_input(
    "IMAP host", value=st.session_state.imap_host
)
st.session_state.email_address = st.sidebar.text_input(
    "Email address", value=st.session_state.email_address
)
st.session_state.app_password = st.sidebar.text_input(
    "App password (16 chars for Gmail app password)",
    type="password",
    value=st.session_state.app_password,
)
st.session_state.use_dummy = st.sidebar.checkbox(
    "Use dummy analyzer (no network / no API cost)",
    value=st.session_state.use_dummy,
)
st.session_state.fetch_count = st.sidebar.number_input(
    "Fetch count (recent emails to analyze)",
    min_value=1,
    max_value=100,
    value=st.session_state.fetch_count,
)

st.sidebar.markdown("### Gmail categories to include")
category_options = ["primary", "updates", "social", "promotions", "forums"]
selected_categories = st.sidebar.multiselect(
    "Pick categories (use Primary + Updates for inbox focus)",
    options=category_options,
    default=st.session_state.last_categories,
)
st.session_state.last_categories = selected_categories or []

download_name = st.sidebar.text_input("CSV filename", value="action_plan.csv")

st.sidebar.markdown("---")
st.sidebar.caption(
    "To connect Gmail you must: enable IMAP in Gmail settings and create an App Password "
    "(Account → Security → App Passwords). Do NOT use your normal account password here. "
    "For corporate accounts, app passwords may be disabled."
)

col1, col2 = st.sidebar.columns(2)
with col1:
    btn_connect = st.button("Connect & Load Inbox", use_container_width=True, key="btn_connect")
with col2:
    btn_test = st.button("Test connection", use_container_width=True, key="btn_test")
btn_use_samples = st.sidebar.button("Load Sample Emails", use_container_width=True)

status = st.empty()
results_container = st.container()

def analyze_list(items):
    rows = []
    progress_bar = st.progress(0)
    total_emails = len(items)

    for i, e in enumerate(items):
        subj = e.get("subject", "")
        body = e.get("body", "")

        progress_bar.progress((i + 1) / total_emails)

        if st.session_state.use_dummy:
            res = analyze_email_dummy(subj, body)
        else:
            try:
                res = analyze_email(subj, body)
            except Exception as exc:
                st.warning(
                    f"LLM analyze failed for email {i+1} (using dummy fallback): {str(exc)[:180]}"
                )
                res = analyze_email_dummy(subj, body)
        rows.append(
            {
                "subject": subj,
                "from": e.get("from", ""),
                "category": res.get("category", "Other"),
                "summary": res.get("summary", ""),
                "tasks": "; ".join(res.get("tasks", []) or []),
                "deadlines": "; ".join(res.get("deadlines", []) or []),
                "importance": res.get("importance", "Low"),
            }
        )

    progress_bar.empty()
    return rows

if btn_test:
    if not st.session_state.email_address or not st.session_state.app_password:
        st.sidebar.error("Enter email address and app password first.")
    else:
        status.info("Testing IMAP login and filters...")
        try:
            fetched = fetch_imap_emails(
                st.session_state.imap_host,
                st.session_state.email_address,
                st.session_state.app_password,
                fetch_count=1,
                categories=st.session_state.last_categories,
            )

            if fetched and len(fetched) > 0:
                status.success(
                    f"Test connection OK — fetched {len(fetched)} email(s) matching your filters."
                )
            else:
                status.error(
                    "Connected, but no emails matched your current filters. "
                    "Try clearing categories or increasing fetch count."
                )
        except Exception as e:
            status.error(f"Test connection failed: {repr(e)}")

if btn_use_samples:
    st.session_state.emails = load_sample_emails()
    status.success(f"Loaded {len(st.session_state.emails)} sample emails.")

if btn_connect:
    if not st.session_state.email_address or not st.session_state.app_password:
        st.sidebar.error("Enter email address and app password (App Password for Gmail).")
    else:
        status.info("Connecting to IMAP and fetching emails...")
        try:
            emails = fetch_imap_emails(
                st.session_state.imap_host,
                st.session_state.email_address,
                st.session_state.app_password,
                st.session_state.fetch_count,
                categories=st.session_state.last_categories,
            )

            st.session_state.emails = emails or []
            if st.session_state.emails:
                status.success(
                    f"Fetched {len(st.session_state.emails)} emails from {st.session_state.email_address} across {len(st.session_state.last_categories)} categories."
                )
            else:
                status.error(
                    "Connected successfully but no emails were fetched. "
                    "Relax your filters (categories, fetch count) and try again."
                )
        except Exception as e:
            st.session_state.emails = []
            status.error(f"IMAP fetch failed: {repr(e)}")

emails = st.session_state.emails

if emails:
    st.subheader(f"Loaded {len(emails)} emails")

    if len(emails) > 0:
        selected_index = st.selectbox(
            "Pick an email to preview",
            options=range(len(emails)),
            format_func=lambda i: f"{i + 1}. {emails[i]['subject'][:80]}",
        )
        email = emails[selected_index]
        st.markdown(f"**From:** {email.get('from', '-')}")
        st.markdown(f"**Subject:** {email.get('subject', '-')}")
        with st.expander("Show full body", expanded=False):
            st.code(email.get("body", ""))

        if st.button("Analyze this email"):
            with st.spinner("Analyzing..."):
                rows = analyze_list([email])
            df = pd.DataFrame(rows)
            st.success("Analysis complete.")
            st.dataframe(df, use_container_width=True)

        if st.button("Analyze all loaded emails"):
            with st.spinner(
                "Analyzing all emails... (this may take a few seconds per email)"
            ):
                rows = analyze_list(emails)
            df = pd.DataFrame(rows)
            st.success("Analysis complete.")

            st.subheader("Today's Action Plan (sorted by importance)")
            order_map = {"High": 0, "Medium": 1, "Low": 2}
            df["importance_sort"] = df["importance"].map(order_map).fillna(3)
            df_sorted = df.sort_values(by=["importance_sort"])

            for idx, r in df_sorted.iterrows():
                st.markdown(f"**{r['importance']}** — **{r['subject']}**")

                details = []
                if r["summary"]:
                    details.append(f"Summary: {r['summary']}")
                if r["tasks"]:
                    details.append(f"Tasks: {r['tasks']}")
                if r["deadlines"] and r["deadlines"].strip().lower() not in ("none", ""):
                    details.append(f"Deadlines: {r['deadlines']}")

                if details:
                    st.markdown("\n".join(f"* {d}" for d in details))

                st.markdown("---")

            st.subheader("Parsed Results (table)")
            st.dataframe(
                df.drop(columns=["importance_sort"]), use_container_width=True
            )

            csv_buffer = io.StringIO()
            df.to_csv(csv_buffer, index=False)
            csv_bytes = csv_buffer.getvalue().encode("utf-8")
            st.download_button(
                "Download CSV",
                data=csv_bytes,
                file_name=download_name,
                mime="text/csv",
            )
    else:
        st.info("No emails loaded to preview.")
else:
    st.info(
        "No emails loaded. Use 'Connect & Load Inbox' or 'Load Sample Emails' from the sidebar."
    )

st.markdown("---")
st.caption(
    "Tip: For Gmail, create an App Password via Google Account → Security → App Passwords "
    "(requires 2-Step Verification). Use dummy analyzer to demo offline without API calls."
)
