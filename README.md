# Selected Works

Selected Works is a Django app for keeping one career history and creating a tailored résumé for each job application.

## How it works

1. **Build your career history.** Add roles, projects, achievements, skills, languages, education, and certifications in My Experience.
2. **Import an existing CV.** Upload a text-based PDF or DOCX up to 5 MB. Review, correct, or discard the proposed entries before saving them.
3. **Tailor a résumé.** Paste a job description, generate a draft from your saved achievements, and review the job matches and gaps. Check the sources behind the suggested bullets and edit the draft before saving.
4. **Save and export.** Reopen or duplicate a saved version and download it as Word (.docx) or PDF.

## Run locally

You’ll need Python 3.10 or newer. From the project directory, create a virtual environment and install the dependencies. These commands use PowerShell and run the environment’s Python directly.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

If you already have a `.env` file, keep it and add any missing settings from `.env.example`. Set `DJANGO_SECRET_KEY` to a unique value so it stays consistent between restarts. You can generate one with:

```powershell
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Set `GROQ_API_KEY` in your local `.env` to enable CV import and AI draft generation. Manual career history editing works without an API key.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Open [Selected Works on your local server](http://127.0.0.1:8000/) and choose **Sign in** to reach the account creation link, or choose **Try a sample** to preview the workflow.

## Data and AI

Local accounts and workspace data are stored in SQLite, and uploaded CVs are stored in `private_uploads/`. Both are ignored by Git, along with `.env`.

CV import sends extracted text to the external AI service after you consent. Remove sensitive client details before uploading. Résumé tailoring sends the job description and eligible career evidence after you consent, excluding entries marked client-private.

## Run tests

```powershell
.\.venv\Scripts\python.exe manage.py test
```
