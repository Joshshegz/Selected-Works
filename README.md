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

## Deploy to Vercel

1. Import the GitHub repository into Vercel. Use the repository root and the Django framework preset. Vercel discovers the WSGI application from `manage.py` and collects static assets automatically. [Vercel’s Django guide](https://vercel.com/docs/frameworks/full-stack/django)
2. Connect a PostgreSQL database through the Marketplace, such as Neon, or use an existing PostgreSQL instance. Check that the production connection string is available as `DATABASE_URL`. [Postgres on Vercel](https://vercel.com/docs/postgres)
3. To enable CV uploads, create a private S3-compatible bucket. Keep public access disabled and use credentials scoped to the bucket. The app can deploy before storage is ready, and new CV uploads become available once all four required storage settings are configured and the app is redeployed. [Cloudflare R2 credentials](https://developers.cloudflare.com/r2/api/s3/tokens/)
4. Add the settings below under **Project Settings → Environment Variables** for **Production**. Enable Vercel’s system environment variables so Django can recognize the deployment host. Use separate resources and secrets if you enable **Preview** deployments. [Vercel environment variables](https://vercel.com/docs/environment-variables/managing-environment-variables)

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string from your database provider |
| `DJANGO_SECRET_KEY` | A new signing key generated using the command above |
| `GROQ_API_KEY` | Server-side API key for CV import and résumé tailoring |
| `CV_STORAGE_BUCKET` | Private bucket name |
| `CV_STORAGE_REGION` | AWS bucket region, or `auto` for Cloudflare R2 |
| `CV_STORAGE_ACCESS_KEY_ID` | Bucket access key ID |
| `CV_STORAGE_SECRET_ACCESS_KEY` | Bucket access key secret |
| `CV_STORAGE_ENDPOINT_URL` | S3 API endpoint for an S3-compatible service such as R2. Leave blank for AWS S3. |
| `DJANGO_ALLOWED_HOSTS` | Additional hostnames, separated by commas, if needed for custom domains |

Set the database URL, signing key, AI key, and storage credentials as secrets. For the first deployment, set the Vercel build command to `python manage.py migrate --noinput` to create the database tables before the app goes live. Vercel runs static collection independently. A fresh production database starts empty.

After deploying, sign up with a test account, import a sample PDF or DOCX, and generate and download a résumé. CV uploads on Vercel are limited to 4 MB to leave room for the surrounding form data. [Vercel’s request limit](https://vercel.com/docs/functions/limitations#request-body-size)

## Run tests

```powershell
.\.venv\Scripts\python.exe manage.py test
```
