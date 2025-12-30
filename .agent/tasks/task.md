# Deploying to GitHub Actions

This document outlines the plan to deploy the `my-stocks` project using GitHub Actions.

## Project Analysis

### Backend (`backend/`)
- **Type**: Python Script / Data Fetcher
- **Dependencies**: `akshare`, `pandas`, etc. (from `requirements.txt`)
- **Function**: Likely fetches stock data and updates a database.
- **Database**: Currently seems to use a local database (likely SQLite based on file structure).
- **Execution**: Needs to run periodically (Scheduled Job).

### Frontend (`frontend/`)
- **Type**: Vue.js Application (Vite)
- **Deployment**: Static Site (HTML/CSS/JS).
- **Hosting**: GitHub Pages is a suitable candidate.

## Deployment Strategy

### 1. Database Migration (Critical)
GitHub Actions runners are ephemeral (temporary). A local SQLite database file inside the Action will be lost after the job finishes.
**Options:**
1.  **Cloud Database (Recommended)**: Use a free tier PostgreSQL database (e.g., Supabase, Neon, Railway).
2.  **Commit to Repo (Not Recommended)**: Commit the SQLite file back to the repo after every update. (causes repo bloat, merge conflicts).
3.  **Artifacts**: Save SQLite as an artifact (cumbersome to persist state across runs).

**Recommendation**: We will assume migrating to a **Cloud Database** or keeping the backend running on a **VPS** if real-time access is needed.
*However*, if the user just wants the *fetcher* to run on GitHub Actions, we need to know where the data goes.

### 2. GitHub Actions Workflows

#### Workflow 1: Backend Scheduler (`.github/workflows/fetch_data.yml`)
- **Trigger**: Schedule (CRON) e.g., every day at a specific time.
- **Steps**:
    - Checkout code.
    - Setup Python.
    - Install dependencies.
    - Run `python backend/main_fetcher.py`.
- **Secrets**: Database credentials stored in GitHub Secrets.

#### Workflow 2: Frontend Deploy (`.github/workflows/deploy_frontend.yml`)
- **Trigger**: Push to `main` branch.
- **Steps**:
    - Checkout code.
    - Setup Node.js.
    - `npm install`.
    - `npm run build`.
    - Deploy to **GitHub Pages**.

## Privacy & Security (`.env`)
- **NEVER** commit `.env` files.
- Use **GitHub Secrets** (Settings -> Secrets and variables -> Actions) to store sensitive values:
    - `DB_HOST`
    - `DB_USER`
    - `DB_PASSWORD`
    - `VITE_API_URL` (if frontend hits backend directly)

## Next Steps
1.  [x] Analyze `backend/db_client.py` and `backend/main_fetcher.py`. (Confirmed Supabase usage)
2.  [x] Create `.github/workflows/daily_fetch.yml` for backend.
3.  [x] Remove `.github/workflows/deploy_web.yml` (Using Vercel).
4.  [x] Update `DEPLOY.md` for Vercel instructions.
