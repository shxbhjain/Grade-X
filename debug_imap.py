import imaplib

HOST = "imap.gmail.com"
EMAIL = "shubhjain295@gmail.com"
APP_PASSWORD = "odgmkgntvrpvleny"

imap = imaplib.IMAP4_SSL(HOST)
try:
    imap.login(EMAIL, APP_PASSWORD)
    print("LOGIN OK")
    status, _ = imap.select("INBOX")
    print("SELECT:", status)
finally:
    try:
        imap.close()
    except:
        pass
    imap.logout()
