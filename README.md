# Job Application Tracker

A full-stack app to track job applications on a drag-and-drop kanban board, with follow-up reminders, a stats dashboard and AI resume tips.

## Features

- **Kanban board** with Wishlist, Applied, Interview, Offer and Rejected columns. Drag cards between and within columns (mouse, touch or keyboard). The order is saved on the server.
- **Reminders:** set a follow-up date per application. Overdue, due-today and upcoming reminders show at the top of the board.
- **Dashboard:** total and active applications, interview and offer rates, a funnel, a status breakdown and applications per week for the last 8 weeks.
- **Resume tips:** paste your resume and Gemini compares it with the saved job description.
- **Accounts:** sign up and log in. Every user only sees their own data.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 19, TypeScript, Vite, dnd-kit |
| Backend | Python, FastAPI, SQLAlchemy 2, Pydantic |
| Database | SQLite by default, PostgreSQL supported |
| Auth | JWT access tokens (PyJWT), scrypt password hashing |
| AI | Google Gemini API |
| Tests | pytest |

## Run it locally

You need Python 3.10+ and Node.js 20+ (LTS).

### 1. Backend

```
cd backend
python -m venv venv
venv\Scripts\activate            # Windows (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # then edit .env (see below)
uvicorn app.main:app --reload
```

The API runs at http://127.0.0.1:8000 and interactive docs are at http://127.0.0.1:8000/docs.

In `.env` set `SECRET_KEY` to a long random string:
```
python -c "import secrets; print(secrets.token_hex(32))"
```
`GEMINI_API_KEY` is only needed for the resume-tips feature (get a key at https://aistudio.google.com/apikey).

### 2. Frontend (a second terminal)

```
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open http://localhost:5173, create an account and add your first application.

### Optional: PostgreSQL

```
docker compose up -d
pip install -r backend/requirements-postgres.txt
```
then set `DATABASE_URL=postgresql+psycopg://tracker:tracker@localhost:5432/tracker` in `backend/.env`.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | Create account, log in (returns a token) |
| GET | `/auth/me` | Current user |
| GET, POST | `/applications` | List and create |
| GET, PATCH, DELETE | `/applications/{id}` | Read, edit, delete |
| POST | `/applications/{id}/move` | Drop a card at `{status, position}` |
| GET | `/reminders` | Overdue and upcoming reminders |
| GET | `/stats` | Dashboard numbers |
| POST | `/ai/resume-tips` | Resume tips for one application |

## Tests

```
cd backend
pytest
```

The tests cover the ordering and statistics logic, password hashing and tokens, and the full API (auth, ownership checks, drag-and-drop moves, stats, reminders and the AI endpoint with a fake model, so no API key is needed).

## Design notes

- **Ownership checks:** every query is filtered by the logged-in user, and another user's item returns 404.
- **Stats use history:** each move is stored as an event, so an application that reached an interview and was later rejected still counts in the interview rate.
- **Ordering:** moving a card renumbers both the source and target columns, so positions never have gaps or duplicates.
- **Validation:** job links must be http(s), so a saved link can never run script. Text lengths are capped.
- **Prompt safety:** the job description and resume are passed to the model as untrusted data.
- **Logins** take the same time for unknown emails and wrong passwords, and a corrupted stored hash is a failed login, not a crash.

## Limitations

- Database tables are created on startup. A production app would use Alembic migrations.
- No email verification or password reset.
- Reminders are shown in the app; they are not sent by email.
