# SafeSteps: Child Safety & Check-In Tracker

A Django web app where guardians record and monitor a child's check-ins and check-outs at approved safety zones.

## Deployment
- **Live site:** https://safesteps-coraler-brentbrynner-g6.onrender.com
- **Hosting:** Render (Gunicorn, WhiteNoise) with a Supabase PostgreSQL database
- Note: the free Render instance sleeps when idle, so the first load can take up to a minute.

## Test accounts
| Role | Email | Password |
|---|---|---|
| Guardian | sean@gmail.com | Sean12345. |
| Caregiver | james@gmail.com | James12345. |

## Core feature: Child Check-In / Check-Out
- Guardians add child profiles, safety zones and assign caregivers.
- Guardians and assigned caregivers record check-ins and check-outs, and view the history.
- Rules: age under 18, max 5 children and 5 caregivers, zone radius 50–1000 m, no check-out without an open check-in. Check-in records cannot be edited or deleted.
- Roles: Guardian (full management) and Caregiver (assigned children only).

## Setup (run locally)
1. Clone the repo and create a virtual environment: `python -m venv venv`, then activate it.
2. Install packages: `pip install -r requirements.txt`
3. Create a `.env` file with SECRET_KEY, DEBUG, DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT (Supabase PostgreSQL). Never commit this file.
4. Run migrations: `python manage.py migrate`
5. Start the server: `python manage.py runserver 8080`

## Deployment steps followed
1. Added production settings (DEBUG off, SECRET_KEY and database credentials from environment variables, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, WhiteNoise for static files, Gunicorn) on a `deploy/` branch, merged it into `develop` by pull request, then `develop` into `main`.
2. Created a Render Web Service connected to this GitHub repository (branch `main`, free instance).
3. Build command: `./build.sh` (installs packages, runs `collectstatic`, applies migrations). Start command: `gunicorn config.wsgi:application`.
4. Set the environment variables in Render: SECRET_KEY, DEBUG=False, DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT.
5. Render built the service and it went live. Tested login and the core feature over HTTPS.

## Tech stack
Django 6, PostgreSQL (Supabase), Bootstrap 5, Gunicorn, WhiteNoise, Render.

## Branches
`main` (stable), `develop` (integration), and work branches: `feature/`, `fix/`, `hardening/`, `test/`, `docs/` and `deploy/`.

## Running the tests
`python manage.py test`

## Documentation
Final SRS and SDD are in the `docs/` folder.