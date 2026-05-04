# Task Manager App

A full-stack task manager website with real user authentication, backend logic, database storage, and deployment support.

## Features
- User signup and login with email/password
- Secure password hashing
- Personal task dashboard for each user
- Create, complete, and delete tasks
- SQLite backend database
- Responsive UI with HTML/CSS and minimal JavaScript

## Local Setup
1. Install Python 3.11+ if needed.
2. Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```
3. Install dependencies:

```bash
pip install -r requirements.txt
```
4. Start the app:

```bash
python app.py
```

5. Open `http://127.0.0.1:5000` in your browser.

## Deployment
### Heroku / Render / Railway
- Set the app entrypoint to `gunicorn app:app`
- Set environment variable `SECRET_KEY`
- A `Procfile` is included for simple deployments.

### Docker
Build and run with:

```bash
docker build -t taskmanager-app .
docker run -p 5000:5000 taskmanager-app
```

## File Structure
- `app.py` — Flask backend, auth, task routes
- `templates/` — HTML views for login, signup, and dashboard
- `static/` — CSS and JavaScript
- `taskmanager.db` — SQLite database file (created automatically)

## Notes
- The first time the server runs it will create the database automatically.
- Keep `.env` and database files out of version control.
