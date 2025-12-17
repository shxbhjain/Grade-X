# GradeX — Inbox Intelligence Agent

GradeX is a Streamlit-based Inbox Intelligence system that connects to an email inbox (currently via IMAP), fetches recent emails, and uses an LLM-powered analyzer to extract actionable insights such as summaries, tasks, deadlines, and importance levels.

This is **not a chatbot**.
It is a **decision-auditing and action-extraction system** focused on inbox triage and operational clarity.

---

## Features

* Secure IMAP-based email fetching (Gmail supported)
* Gmail category filtering (Primary, Updates, Social, Promotions, Forums)
* LLM-powered email analysis:

  * Category classification
  * Concise summaries
  * Task extraction
  * Deadline detection
  * Importance scoring
* Dummy analyzer for offline testing (no API cost)
* Streamlit UI with:

  * Email preview
  * Per-email analysis
  * Bulk inbox analysis
  * Priority-sorted action plan
* Export analyzed results as CSV
* Session-state driven UX (no accidental data loss on reruns)

---

## Tech Stack

### Backend / Logic

* Python 3
* IMAP (`imaplib`)
* Email parsing (`email`)
* dotenv (`python-dotenv`)
* Custom LLM processing module

### Frontend

* Streamlit

### Data Handling

* Pandas
* CSV export

### Environment & Config

* `.env` for secrets
* Virtual environment (`venv`)

---

## Project Structure

```
GradeX/
│
├── app.py                  # Streamlit application entry point
├── email_fetcher.py        # IMAP email fetching & parsing logic
├── llm_processor.py        # LLM + dummy email analyzer
├── sample_emails.py        # Offline test data
├── .env                    # API keys & secrets (NOT committed)
├── requirements.txt
└── README.md
```

---

## Setup Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/gradex.git
cd gradex
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate        # Linux / Mac
venv\Scripts\activate           # Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file:

```env
OPENAI_API_KEY=your_api_key_here
```

(If using the dummy analyzer, this is optional.)

---

## Gmail Configuration (Important)

To use Gmail with IMAP:

* Enable IMAP in Gmail settings
* Enable 2-Step Verification
* Generate an App Password
* Use the app password — **never your main Gmail password**

If IMAP or app passwords are disabled (common in corporate accounts), this system will not work without protocol changes.

---

## Running the App

```bash
streamlit run app.py
```

Open the provided local URL in your browser.

---

## Usage Flow

* Enter IMAP host, email address, and app password
* Select Gmail categories to include
* Choose number of recent emails to fetch
* Test connection (recommended)
* Load inbox or sample emails
* Analyze:

  * Single email
  * Entire inbox
* Review:

  * Priority-sorted action plan
  * Structured table output
* Export results as CSV

---

## Dummy Analyzer Mode

Enable **"Use dummy analyzer"** to:

* Avoid API calls
* Test UI and IMAP logic
* Run the app fully offline

Useful for development, demos, and CI testing.

---

## Limitations (Be Honest)

* IMAP is legacy and fragile
* Gmail category mapping is heuristic-based
* LLM output quality depends on prompt and model
* No long-term memory or decision versioning yet
* No encryption at rest for fetched emails
* Not production-hardened for multi-user deployment

---

## Future Scope

* Replace IMAP with modern, secure APIs (OAuth-based)
* Improve email parsing accuracy (HTML-heavy emails)
* Decision versioning and audit trails
* Bias-aware task prioritization
* Persistent storage (vector DB / relational DB)
* Role-based access control
* Multi-inbox support
* Background schedulers for continuous inbox monitoring

---

## Security Notes

* Never commit `.env`
* Use app passwords only
* Do not deploy this publicly without authentication
* Treat inbox data as sensitive by default

---

## License

MIT License
Use it, modify it, but don’t pretend it’s production-ready unless you actually harden it.
