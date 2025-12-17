# agent.py
from email_fetcher import load_sample_emails, fetch_imap_emails
from llm_processor import analyze_email
import csv, os
from datetime import datetime
import toml

CONFIG = toml.load("config.toml")

def get_emails():
    if not CONFIG['email'].get('use_imap', False):
        return load_sample_emails()
    else:
        return fetch_imap_emails(
            CONFIG['email']['imap_host'],
            CONFIG['email']['email_address'],
            CONFIG['email']['app_password'],
            CONFIG['email'].get('fetch_count', 20)
        )

def run_and_export():
    emails = get_emails()
    results = []
    for e in emails:
        subject = e.get('subject','')
        body = e.get('body','')
        out = analyze_email(subject, body)
        out_record = {
            "subject": subject,
            "from": e.get('from',''),
            "category": out.get('category','Other'),
            "summary": out.get('summary',''),
            "tasks": "; ".join(out.get('tasks',[])),
            "deadlines": "; ".join(out.get('deadlines',[])),
            "importance": out.get('importance','Low')
        }
        results.append(out_record)

    # Print action plan
    print("\n=== TODAY'S ACTION PLAN ===")
    high = [r for r in results if r['importance']=="High"]
    med = [r for r in results if r['importance']=="Medium"]
    low = [r for r in results if r['importance']=="Low"]
    rank = high + med + low
    for idx, r in enumerate(rank,1):
        tasks = r['tasks'] or "(no explicit task)"
        print(f"{idx}. [{r['importance']}] {r['subject']} -> {tasks} (Deadline: {r['deadlines']})")

    # upcoming deadlines
    print("\n=== UPCOMING DEADLINES ===")
    for r in results:
        if r['deadlines']:
            print(f"- {r['deadlines']} : {r['subject']}")

    # export CSV
    out_csv = CONFIG['app'].get('output_csv', 'outputs/action_plan.csv')
    os.makedirs(os.path.dirname(out_csv) or ".", exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["subject","from","category","summary","tasks","deadlines","importance"])
        writer.writeheader()
        writer.writerows(results)
    print(f"\nExported CSV -> {out_csv}")
