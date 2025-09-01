# Aspiring Life – Document Tracking (Full Build, DB included)

**Ready-to-run** full project with customer/admin panels **and** pre-created SQLite DB at `instance/doc_tracker.db`.

## Run (Windows)
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

- Admin: http://127.0.0.1:5000/admin
- Customer: http://127.0.0.1:5000/

Default admin (auto-seeded first run):
- username: admin
- password: admin123 (change it)

## Features
- Unique Phone per customer (duplicate prevented)
- Auto Tracking ID
- Multi-document upload with "Add another" button
- 6 steps: SDM, HRD, MEA, Embassy, Dispatch, Delivery (timestamps)
- Invoice & Courier Receipt upload (admin) and download (customer)
- Role separation: switching to customer view logs out admin automatically
- Optional Pabbly webhook: set `PABBLY_WORKFLOW_URL` in `.env`

## Env (optional)
Copy `.env.example` → `.env`. If you omit DATABASE_URL, the app uses `instance/doc_tracker.db` which is already included.