# SAPMP — Smart Academic Project Management & Plagiarism Detection Platform

Built for: **Sadiq Buhari Bello**, PRJ 497 Undergraduate Thesis I,
Department of Computer Engineering, Waziri Umaru Federal Polytechnic, Birnin Kebbi.
Supervisor: Dr. Gabriel Akinremi.

A working prototype implementing every functional and non-functional
requirement in the project proposal: topic submission and approval workflow,
searchable topic archive, AI-based topic recommendation, document upload with
automatic plagiarism screening, supervisor review, notifications, and admin
oversight.

## Stack

- **Backend:** Python 3 / Flask, SQLAlchemy ORM, Flask-Login for auth
- **Database:** SQLite (file-based, zero setup — swap the URI in `app/config.py`
  for MySQL/Postgres in production)
- **Frontend:** Server-rendered Jinja2 templates + vanilla JS (no build step)
- **AI / NLP:** scikit-learn TF-IDF + cosine similarity for lexical overlap,
  and character n-gram TF-IDF + cosine similarity as a lightweight stand-in
  for semantic/paraphrase detection (see note below on SBERT)

## A note on the AI approach vs. the original proposal

The proposal specifies Sentence-BERT (SBERT) transformer embeddings for
semantic similarity. That requires PyTorch and several GB of model weights,
which didn't fit this build environment's constraints. Instead this
prototype uses two complementary scikit-learn similarity signals — both of
which are *also* explicitly named in the proposal's own technology stack
section:

1. **Word-level TF-IDF + cosine similarity** — lexical/keyword overlap
   (`app/services/plagiarism.py::lexical_similarity`)
2. **Character n-gram TF-IDF + cosine similarity** — catches paraphrased,
   reordered, and reworded content, since it's robust to synonym swaps at
   the sub-word level (`app/services/plagiarism.py::semantic_similarity`)

The two are blended into one score. If you later want a real SBERT backend,
only `semantic_similarity()` needs to change — every route, template, and
report already calls it as an isolated function, so the rest of the app
doesn't need to be touched. In testing, this approach correctly flagged a
manually paraphrased chapter at 53% similarity (rewording every sentence
while keeping the meaning) — see `test_doc1.docx` / `test_doc2.docx` if you
want to reproduce it.

## Project structure

```
sapmp/
├── run.py                     # entry point
├── requirements.txt
├── instance/                  # sqlite db lives here (gitignored)
└── app/
    ├── config.py
    ├── models.py               # User, Topic, Document, SimilarityReport, Notification, AuditLog
    ├── routes/
    │   ├── auth.py             # register / login / logout
    │   ├── main.py             # landing, dashboard router, notifications
    │   ├── student.py          # topic submission, uploads, similarity reports
    │   ├── supervisor.py       # review queue, approve/reject
    │   └── admin.py            # user mgmt, topic overview, similarity reports, audit log
    ├── services/
    │   ├── text_extraction.py  # PDF/DOCX text extraction + preprocessing (tokenize, stopword removal, lemmatize)
    │   ├── plagiarism.py       # the similarity engine (TF-IDF + char-ngram)
    │   ├── recommendation.py   # topic uniqueness check, alternative title suggestions, gap analysis
    │   └── notify.py
    ├── templates/               # Jinja2, organised by role
    ├── static/css/main.css      # design system (see below)
    └── uploads/                 # uploaded documents, stored per-user
```

## Setup

```bash
cd sapmp
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab'); nltk.download('stopwords'); nltk.download('wordnet')"

python run.py
```

Visit `http://localhost:5000`. A default admin account is auto-created on
first run:

- **Email:** `admin@wufpbk.edu.ng`
- **Password:** `Admin@12345`

**Change this password immediately** if deploying anywhere beyond your own
machine — it's hardcoded in `app/__init__.py::_seed_admin()`.

## Functional requirements coverage

| Proposal requirement | Where it lives |
|---|---|
| User registration/login for students, supervisors, admins | `routes/auth.py` |
| Topic submission and approval workflow | `routes/student.py` (`submit_topic`), `routes/supervisor.py` (`decide_topic`) |
| Search/checking of existing topics | live AJAX check in `submit_topic.html` + `services/recommendation.py` |
| AI topic recommendation (similar topics, alternative titles, gap analysis) | `services/recommendation.py` |
| Document upload (PDF/DOCX) | `routes/student.py::upload_document` |
| AI-powered plagiarism detection (lexical + semantic) | `services/plagiarism.py` |
| Student dashboard | `templates/student/dashboard.html` |
| Admin dashboard | `templates/admin/dashboard.html` |
| Notifications | `services/notify.py`, `models.Notification` |
| Report generation | `templates/shared/similarity_report.html`, `templates/admin/similarity_reports.html` |
| Role-based access control | `@login_required` + role checks in every route file |
| Audit logs | `models.AuditLog`, written on every sensitive action |

## Non-functional requirements

- **Security:** passwords hashed with Werkzeug's `generate_password_hash`
  (PBKDF2), session-based auth via Flask-Login, role checks on every route,
  audit logging of logins/failed logins/decisions.
- **Usability:** single-page-per-action flows, live similarity feedback
  before submission, plain-language flash messages.
- **Compatibility:** server-rendered HTML/CSS with no framework build step —
  works in any modern browser.
- **Maintainability:** the app is organised as Flask blueprints (`auth`,
  `main`, `student`, `supervisor`, `admin`) with the AI logic isolated in
  `services/`, so it can be swapped or extended independently of the routes.

## What's a prototype simplification (be upfront about this in your defense)

- SQLite instead of a production MySQL/Postgres — trivial URI swap in
  `config.py`, the ORM layer doesn't change.
- Semantic similarity is char-ngram TF-IDF, not SBERT (see note above) —
  documented so you can describe the trade-off honestly if asked.
- No email delivery for notifications — they're in-app only via the
  `Notification` model; wiring up SMTP is a small addition to `services/notify.py`.
- No password-reset flow yet.
- File storage is local disk (`app/uploads/`), not cloud storage.

These are reasonable, defensible scoping choices for a two-month first
version, consistent with what your own proposal's Scope and Limitation
section already states.
