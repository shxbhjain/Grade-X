import imaplib
import email
import json
import os
from email.header import decode_header
from typing import List, Dict, Optional


def _decode_subject(raw_subject: Optional[str]) -> str:
    if not raw_subject:
        return ""
    try:
        parts = decode_header(raw_subject)
        pieces = []
        for part, enc in parts:
            if isinstance(part, bytes):
                pieces.append(part.decode(enc or "utf-8", errors="ignore"))
            else:
                pieces.append(part)
        return "".join(pieces)
    except Exception:
        return raw_subject or ""


def load_sample_emails(sample_dir: str = "sample_emails") -> List[Dict]:
    emails = []
    # This logic assumes 'sample_emails' is a directory in the same path
    if not os.path.exists(sample_dir):
        return emails
    for fname in os.listdir(sample_dir):
        if not fname.lower().endswith(".json"):
            continue
        path = os.path.join(sample_dir, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Handle both list of emails and single email dict in the sample file
                if isinstance(data, list):
                    sample_list = data
                elif isinstance(data, dict):
                    sample_list = [data]
                else:
                    continue

                for item in sample_list:
                    subj = item.get("subject") or item.get("Subject") or ""
                    frm = item.get("from") or item.get("From") or ""
                    body = (
                        item.get("body")
                        or item.get("Body")
                        or item.get("content")
                        or ""
                    )
                    emails.append({"subject": subj, "from": frm, "body": body})
        except Exception:
            # Skip corrupted or unreadable files
            continue
    return emails


def _fetch_message_body(msg: email.message.Message) -> str:
    try:
        if msg.is_multipart():
            # Prefer plain text
            for part in msg.walk():
                ctype = part.get_content_type()
                cdisp = str(part.get("Content-Disposition") or "")
                if ctype == "text/plain" and "attachment" not in cdisp:
                    payload = part.get_payload(decode=True)
                    if payload:
                        try:
                            # Use part's charset or fallback to utf-8
                            return payload.decode(
                                part.get_content_charset() or "utf-8",
                                errors="ignore",
                            )
                        except Exception:
                            return payload.decode(errors="ignore")
            # Fallback: HTML
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        try:
                            return payload.decode(
                                part.get_content_charset() or "utf-8",
                                errors="ignore",
                            )
                        except Exception:
                            return payload.decode(errors="ignore")
            return ""
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                try:
                    return payload.decode(
                        msg.get_content_charset() or "utf-8", errors="ignore"
                    )
                except Exception:
                    return payload.decode(errors="ignore")
    except Exception:
        return ""
    return ""

# Map Streamlit category name to Gmail IMAP folder name
GMAIL_FOLDER_MAP = {
    "primary": "INBOX",
    "updates": "[Gmail]/Updates",
    "social": "[Gmail]/Social",
    "promotions": "[Gmail]/Promotions",
    "forums": "[Gmail]/Forums",
}

def fetch_imap_emails(
    host: str,
    address: str,
    password: str,
    fetch_count: int = 20,
    categories: Optional[List[str]] = None,
) -> List[Dict]:
    """
    Connects to IMAP, fetches the latest `fetch_count` messages from selected Gmail folders.
    If no categories are provided, it defaults to 'INBOX'.
    Returns list of dicts: {"subject","from","body"}.
    """
    
    # 1. Determine which folders to check
    # Convert Streamlit categories (lowercase) to actual Gmail folder names
    if not categories:
        folders_to_check = ["INBOX"]
    else:
        # Use a set comprehension to get unique folder names from the map
        folders_to_check = list(set(GMAIL_FOLDER_MAP.get(cat, "INBOX") for cat in categories))

    mails: List[Dict] = []
    
    # Use a dictionary to track unique message IDs across folders to prevent duplicates
    # This is important as some emails might appear in both INBOX (Primary) and another category
    # For simplicity, we won't deduplicate here, but rely on fetching a limited number per folder.
    
    imap = imaplib.IMAP4_SSL(host)
    try:
        try:
            imap.login(address, password)
        except imaplib.IMAP4.error as e:
            raise RuntimeError(f"IMAP login failed: {e}")

        for folder in folders_to_check:
            # Select folder (read-only)
            status, _ = imap.select(folder, readonly=True)
            if status != "OK":
                # Folder may not exist, or IMAP isn't configured for it
                continue

            # Get all message IDs in the folder
            status, data = imap.search(None, "ALL")
            if status != "OK" or not data or not data[0]:
                continue

            all_ids = data[0].split()
            if not all_ids:
                continue

            # Take the newest `fetch_count` IDs from this folder
            # We'll limit the fetch count PER folder, not globally, to ensure representation
            selected = all_ids[-fetch_count:] if len(all_ids) > fetch_count else all_ids

            # Fetch newest-first
            for msg_id in reversed(selected):
                try:
                    res, msg_data = imap.fetch(msg_id, "(RFC822)")
                    if res != "OK" or not msg_data or not msg_data[0]:
                        continue

                    raw = msg_data[0][1]
                    if not raw:
                        continue

                    msg = email.message_from_bytes(raw)
                    subject = _decode_subject(msg.get("Subject", ""))
                    from_ = msg.get("From", "")
                    body = _fetch_message_body(msg)

                    mails.append({"subject": subject, "from": from_, "body": body})
                except Exception:
                    # Skip problematic messages
                    continue
            
            # Since we are fetching a total number of emails that could exceed fetch_count,
            # we can stop early if we have enough.
            if len(mails) >= fetch_count and len(folders_to_check) > 1:
                break # Break out of folder loop once we have enough total emails

    finally:
        try:
            imap.close()
        except Exception:
            pass
        try:
            imap.logout()
        except Exception:
            pass

    # Trim the final list to the requested fetch_count if we over-fetched slightly
    # This ensures the final list size is limited, keeping the newest emails
    return mails[:fetch_count]