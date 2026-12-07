# FoundIt
 
**A campus lost-and-found web app that uses AI to classify photos.**
 
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-ResNet18-EE4C2C?logo=pytorch&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-401%20passing-brightgreen)
[![Live](https://img.shields.io/badge/live-onrender.com-46E3B7?logo=render&logoColor=white)](https://lost-and-found-d2a8.onrender.com/)
 
FoundIt helps students get lost belongings back. Users post items they lost or
found, then browse and search what others have posted. Owners prove an item is
theirs by answering private ownership questions, and posters and claimants talk
through in-app messages. When someone attaches a photo, a fine-tuned ResNet18
model guesses the item's category and fills it in. Every photo is stripped of GPS
and EXIF metadata before it is stored.
 
> **Live site:** **<https://lost-and-found-d2a8.onrender.com/>**
>
> Create an account to try posting, claiming and messaging. The first request
> after a period of inactivity can take a few seconds while the server wakes up.
 
### Highlights
 
- **31-class image classifier** (fine-tuned ResNet18, **81.1%** held-out test accuracy) that fills in the item category from a photo and powers **search by photo**
- **Privacy-first photo pipeline:** checks real file content, strips GPS and EXIF data, and re-encodes every image before it is stored or seen by the model
- **Full claim workflow:** private ownership questions, approve or deny, in-app messaging and notifications
- **Moderation:** user reports, an admin review page, bans and layered rate limiting
- **401 automated tests**, plus 10 migrations, a live HTTPS deployment and phone-friendly pages
 
EECS 581, Group 14, University of Kansas.
 
---
 
## Table of Contents
 
- [Features](#features)
- [Screenshots](#screenshots)
- [Using FoundIt](#using-foundit)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [Running the Tests](#running-the-tests)
- [Admin Commands](#admin-commands)
- [The Image Model](#the-image-model)
- [Security](#security)
- [API Reference](#api-reference)
- [Project Structure](#project-structure)
- [Deployment](#deployment)
- [Known Limitations and Future Work](#known-limitations-and-future-work)
- [Documentation](#documentation)
- [Team](#team)
 
---
 
## Features
 
**Posts and search**
- Create, edit, delete and resolve **lost** and **found** posts
- Keyword search, filter by category or listing type, and sort newest or oldest
- **Search by photo:** upload a picture of what you lost to see open *found* posts in the same category
- Posts left open for more than 60 days close automatically
 
**AI category guess**
- A fine-tuned ResNet18 classifies uploads into 31 everyday item categories, such as backpack, keys, phone or water bottle
- The guess is only a suggestion. Low-confidence guesses leave the field blank, and the poster always has the final say
 
**Claims, messages and notifications**
- Posters set ownership questions, and claimants answer them privately
- Posters approve or deny claims, and claimants follow each claim's status
- Private conversations about an item, sorted into inbox threads
- Unread notifications for new claims, claim decisions and messages
 
**Accounts and moderation**
- Register, log in and log out, with public profiles that show only a username
- Users can report posts and other users; admins review reports, remove posts and ban accounts
- Rate limits on logins, posting, reports and every route
 
**Photo privacy**
- Accepts JPEG, PNG, WebP and HEIC/HEIF files up to 10 MB
- Checks real file content, not just the file extension
- Removes EXIF and GPS metadata, applies orientation, and re-encodes as JPEG before storage
 
---
 
## Screenshots
 
Screenshots were taken at phone width for Req 28 (phone-friendly pages).
 
| Home | Post detail | Submit a claim | Conversation |
| :---: | :---: | :---: | :---: |
| ![Home](documents/req-28-phone-check/03-home.png) | ![Post detail](documents/req-28-phone-check/04-post-detail.png) | ![Submit claim](documents/req-28-phone-check/10-submit-claim.png) | ![Conversation](documents/req-28-phone-check/07-conversation.png) |
 
<details>
<summary><b>More screenshots</b> (sign-up, new post, claims, messages, profile, notifications, admin)</summary>
<br>
 
| Log in | Sign up | New post | Messages |
| :---: | :---: | :---: | :---: |
| ![Log in](documents/req-28-phone-check/01-login.png) | ![Sign up](documents/req-28-phone-check/02-sign-up.png) | ![New post](documents/req-28-phone-check/05-new-post.png) | ![Messages](documents/req-28-phone-check/06-messages.png) |
 
| My claims | Review claims | Profile | Notifications |
| :---: | :---: | :---: | :---: |
| ![My claims](documents/req-28-phone-check/08-my-claims.png) | ![Review claims](documents/req-28-phone-check/09-review-claims.png) | ![Profile](documents/req-28-phone-check/11-profile.png) | ![Notifications](documents/req-28-phone-check/12-notifications.png) |
 
| Admin reports |
| :---: |
| ![Admin reports](documents/req-28-phone-check/13-admin-reports.png) |
 
</details>
 
---
 
## Using FoundIt
 
**If you lost something**
 
1. **Search** the home page by keyword, category or listing type, or use **Search by photo** with a picture of a similar item. Photo search shows only *found* posts.
2. Open a matching post and select **Claim this**. Answer the poster's ownership questions, which only the poster can see.
3. Watch for a **notification** when the poster approves or denies the claim, then arrange the return in **Messages**.
4. Nothing yet? **Create a lost post** so a finder can reach you.
 
**If you found something**
 
1. Select **New post**, choose *found*, and add a photo. The category fills itself in when the model is confident enough.
2. Add **ownership questions** that only the real owner could answer, such as "What sticker is on the back?"
3. **Review claims** as they arrive and approve the right one.
4. Select **Mark resolved** once the item is returned. Unresolved posts close automatically after 60 days.
 
**If you're an admin**
 
Open **Admin reports** to review flagged posts and users. You can dismiss a report, delete the post or ban the account.
 
---
 
## Architecture
 
FoundIt is a single Flask application built with an **app factory**. Each feature
is its own **blueprint**. Pages are rendered on the server with Jinja and then
load their data from the app's own JSON API. The photo pipeline and the model
are reached only through narrow interfaces, `save_photo()`/`get_photo()` and
`predict(image_bytes)`, so either side can change without breaking the other.
 
```mermaid
flowchart TD
  U["User / Admin<br/>(browser or phone)"] -->|HTTPS| W["Flask app<br/>app factory + blueprints<br/>CSRF · sessions · rate limits"]
  W --> AUTH[Auth & Profiles]
  W --> POSTS[Posts API & Pages]
  W --> CLAIMS[Claims]
  W --> MSG[Messages]
  W --> NOTIF[Notifications]
  W --> MOD[Reports & Moderation]
  CLAIMS --> NOTIF
  MSG --> NOTIF
  POSTS -->|upload| PIPE["Photo pipeline<br/>validate → strip EXIF/GPS → re-encode JPEG"]
  PIPE -->|clean bytes| S3[("AWS S3<br/>private bucket")]
  PIPE -->|clean bytes| ML["ResNet18 model<br/>predict() → category, confidence"]
  AUTH & POSTS & CLAIMS & MSG & NOTIF & MOD --> DB[("SQLite<br/>SQLAlchemy + Alembic")]
```
 
### Posting with a photo
 
```mermaid
sequenceDiagram
  actor P as Poster
  participant F as Post form (JS)
  participant A as Flask API
  participant I as Photo pipeline
  participant M as Model
  participant S as S3
  participant D as Database
  P->>F: Attach photo
  F->>A: POST /api/posts/category-guess
  A->>I: Validate, strip metadata, re-encode
  I->>M: predict(clean bytes)
  M-->>A: (category, confidence)
  A-->>F: category if confidence ≥ 0.60, else blank
  P->>F: Confirm or change category, submit
  F->>A: POST /api/posts/
  A->>I: Validate, strip metadata, re-encode
  I->>S: Store cleaned JPEG
  A->>D: Save Item (with photo key)
  A-->>P: Post created
```
 
The model and storage only ever receive the **cleaned** photo. The original
upload, including its GPS coordinates, is never stored.
 
### Data model
 
```mermaid
erDiagram
  USER ||--o{ ITEM : posts
  USER ||--o{ CLAIM : submits
  ITEM ||--o{ CLAIM : receives
  USER ||--o{ MESSAGE : "sends / receives"
  ITEM |o--o{ MESSAGE : "is about"
  USER ||--o{ NOTIFICATION : gets
  CLAIM |o--o{ NOTIFICATION : triggers
  MESSAGE |o--o{ NOTIFICATION : triggers
  USER ||--o{ REPORT : "files / reviews"
  ITEM |o--o{ REPORT : "is target of"
 
  USER {
    int id PK
    string email UK
    string username UK
    string password_hash
    bool is_admin
    bool is_banned
  }
  ITEM {
    int id PK
    int user_id FK
    string title
    string category
    string listing_type "lost or found"
    string general_location
    bool resolved
    bool auto_closed
    string photo_key "S3 key"
    json ownership_questions
  }
  CLAIM {
    int id PK
    int item_id FK
    int claimant_id FK
    json ownership_answers
    string status "pending, approved or denied"
  }
  MESSAGE {
    int id PK
    int sender_id FK
    int recipient_id FK
    int item_id FK
    string text
  }
  NOTIFICATION {
    int id PK
    int user_id FK
    int claim_id FK
    int message_id FK
    string type
    bool read
  }
  REPORT {
    int id PK
    int reporter_id FK
    int target_item_id FK
    int target_user_id FK
    int reviewer_id FK
    string reason
    string status
  }
```
 
Every schema change goes through an Alembic migration in
[`migrations/versions/`](migrations/versions/), so the hosted database always
matches the code. The full design is in
[`documents/architecture.md`](documents/architecture.md).
 
---
 
## Tech Stack
 
| Layer | Technology |
| --- | --- |
| Backend | Flask 3 (app factory with one blueprint per feature), Flask-Login, Flask-WTF (CSRF), Flask-Limiter |
| Database | SQLite through SQLAlchemy, with schema migrations managed by Alembic/Flask-Migrate |
| Frontend | Server-rendered Jinja templates that fetch data from a JSON API; plain JavaScript and CSS |
| Machine learning | PyTorch and torchvision with a fine-tuned ResNet18 |
| Images | Pillow and pillow-heif |
| Storage | Private AWS S3 bucket accessed with presigned URLs (boto3) |
| Testing | pytest |
| Hosting | Gunicorn on Render ([`render.yaml`](render.yaml)) |
 
---
 
## Getting Started
 
### Prerequisites
 
- **Python 3.12**
- **Git**
- About **1 GB of free disk space**, mostly for PyTorch
 
All commands below run from the project root.
 
### 1. Clone the repository
 
```sh
git clone https://github.com/RockettKings/Lost-and-Found.git
cd Lost-and-Found
```
 
### 2. Create and activate a virtual environment
 
```sh
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```
 
```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```
 
### 3. Install dependencies
 
`requirements-dev.txt` includes `requirements.txt` and also adds pytest.
 
```sh
python -m pip install -r requirements-dev.txt
```
 
> torch and torchvision are by far the largest dependencies, at a few hundred MB.
 
### 4. Configure the environment
 
```sh
cp .env.example .env            # Windows: Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```
 
Paste the generated value into `.env` as `SECRET_KEY`. For local development,
everything else can stay blank. See [Environment Variables](#environment-variables).
 
### 5. Check the model weights
 
The trained checkpoint, **`best_weights_resnet18_base.pt` (44.8 MB)**, is
committed in the **project root**, so a normal clone includes it and nothing is
downloaded at runtime.
 
```sh
ls -l best_weights_resnet18_base.pt
```
 
If the file is missing, the app still runs. The category field just never gets
filled in automatically.
 
### 6. Create the database and run the app
 
```sh
python -m flask --app run db upgrade
python -m flask --app run run --debug
```
 
Open <http://127.0.0.1:5000>. To check that the app is working, visit
<http://127.0.0.1:5000/healthz>. It returns `{"status":"ok"}` when the database is
ready and `503` if the database is missing or unmigrated.
 
> Use `--debug` only for local development.
 
---
 
## Environment Variables
 
`create_app()` reads these from `.env`. [`.env.example`](.env.example) is the
template. **Never commit your own `.env`.**
 
| Variable | Required | Default if blank | Purpose |
| --- | --- | --- | --- |
| `APP_ENV` | No | `development` | Set to `production` to require a 32+ character `SECRET_KEY`, an absolute SQLite path and secure cookies |
| `SECRET_KEY` | **Yes** | — | Signs sessions and CSRF tokens. Generate a separate key for each environment |
| `DATABASE_URL` | No | `sqlite:///lost_found.sqlite3` in `instance/` | SQLAlchemy database URL |
| `MODEL_WEIGHTS_PATH` | No | `best_weights_resnet18_base.pt` in the project root | Points to a different checkpoint |
| `S3_BUCKET` | For photos | — | Private bucket that stores item photos |
| `AWS_DEFAULT_REGION` | For photos | `us-east-1` | Region of the bucket |
| `AWS_ACCESS_KEY_ID` | For photos | — | Use an IAM role if possible; otherwise a dedicated, limited IAM user |
| `AWS_SECRET_ACCESS_KEY` | For photos | — | Secret that goes with the key ID |
| `AWS_SESSION_TOKEN` | No | — | Needed only for temporary credentials |
 
**Optional advanced settings.** These are not in `.env.example`.
 
| Variable | Default | Purpose |
| --- | --- | --- |
| `RATELIMIT_STORAGE_URI` | `memory://` | Shared rate-limit storage, such as Redis, when running more than one worker or server |
| `TRUSTED_PROXY_COUNT` | `1` | Number of reverse proxies in front of the app in production. Used to find the real client IP for rate limiting |
 
The S3 IAM policy is in
[`deploy/s3-policy.example.json`](deploy/s3-policy.example.json).
 
---
 
## Running the Tests
 
```sh
python -m pytest                                   # full suite (401 tests)
python -m pytest -q tests/test_category_guess.py   # a single file
```
 
- Each database test runs against a **fresh, migrated SQLite file** in pytest's
  temp directory, so `instance/` is never touched.
- AWS is **always replaced with a fake**, so no test uploads anything.
- Tests that need the real model checkpoint **skip themselves** if the file is
  missing.
 
[`tests/sample_photos/`](tests/sample_photos/) holds **93 held-out photos**,
three for each of the 31 categories, taken from the model's test split. The
category-guess and photo-search tests use them. Their source and licensing are
documented in that folder's [README](tests/sample_photos/README.md) and
[ATTRIBUTION.csv](tests/sample_photos/ATTRIBUTION.csv).
 
---
 
## Admin Commands
 
Admin rights can be changed **only from the terminal**, never through the website.
 
```sh
python -m flask --app run make-admin you@example.com     # grant admin rights
python -m flask --app run remove-admin you@example.com   # revoke admin rights
python -m flask --app run close-old-posts                # resolve open posts older than 60 days
```
 
Admins can see the report review page at `/admin/reports/`. There they can
dismiss reports, delete posts and ban accounts. Admin accounts cannot be banned.
 
---
 
## The Image Model
 
| | |
| --- | --- |
| Architecture | ResNet18, pretrained on ImageNet and fine-tuned on our own labeled dataset |
| Classes | 31 item categories (see [`app/categories.py`](app/categories.py)) |
| Test accuracy | **81.1% top-1** on a held-out split of 1,147 photos (ship floor: 75%) |
| Sample-set accuracy | **79.6%** on the 93 photos in `tests/sample_photos/` (regression floor: 70%) |
| Confidence threshold | **0.60**: fills the field for about 54% of uploads and is correct about 97% of the time when it does |
 
**How it is used**
 
- `app/model.py` is the only ML code in `app/`. It provides
  `predict(image_bytes) -> (category, confidence)` and `guess_for_form()`.
- **Post form:** `POST /api/posts/category-guess` fills in the category when the
  confidence is at least 0.60. A low-confidence guess, an unreadable photo or a
  missing checkpoint leaves the field blank and never blocks a post.
- **Photo search:** `POST /api/posts/photo-search` returns open *found* posts in
  the guessed category, newest first. The search photo is validated like a post
  photo but **never stored**. If the guess has low confidence, the page links to
  keyword search instead.
 
**Training.** `cnn.py` trains the model, `data_pipeline.py` builds the
train/validation/test split, and `ensemble.py` combines checkpoints. The
training dataset is kept out of the repository on purpose. The full reasoning
behind the accuracy floors and threshold is in
[`documents/model-decisions.md`](documents/model-decisions.md).
 
---
 
## Security
 
| Control | Implementation |
| --- | --- |
| Passwords | Salted password hashes; plaintext passwords are never stored |
| Secrets | Loaded from environment variables; `.env` is gitignored |
| CSRF | Every form and state-changing API call requires a CSRF token |
| Sessions | HttpOnly, SameSite=Lax cookies; Secure in production; sessions last 2 hours |
| Uploads | Checks real file content, limits size and pixel count, strips EXIF and GPS, re-encodes as JPEG |
| Privacy | Public pages show only a username; an email address appears only on its owner's account page |
| Authorization | Ownership checks on every edit, delete and resolve; admin routes check the user's role |
| Abuse prevention | A global rate limit plus stricter limits on login, registration, posting and reports; reports and bans |
| Photo storage | Private S3 bucket; photos are viewed through presigned URLs that expire after 15 minutes |
 
---
 
## API Reference
 
JSON endpoints live under `/api`. Every request that changes data needs a
logged-in session and a CSRF token.
 
| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/posts/` | List posts. Query: `q`, `category`, `listing_type`, `sort` (`newest`/`oldest`), `page`, `per_page` |
| `GET` | `/api/posts/<id>` | Get one post |
| `POST` | `/api/posts/` | Create a post (multipart, optional photo) |
| `PATCH` | `/api/posts/<id>` | Edit or resolve your own post |
| `DELETE` | `/api/posts/<id>` | Delete your own post |
| `POST` | `/api/posts/category-guess` | Guess a photo's category |
| `POST` | `/api/posts/photo-search` | Find open found posts that match a photo |
| `GET` | `/api/profiles/<id>` | Public profile |
| `PATCH` | `/api/profiles/me` | Update your profile |
| `POST` | `/api/reports/posts/<id>` | Report a post |
| `POST` | `/api/reports/users/<id>` | Report a user |
| `GET` | `/healthz` | Health check (`200` when OK, `503` when the database is unavailable) |
 
<details>
<summary><b>Page routes</b></summary>
<br>
 
| Area | Routes |
| --- | --- |
| Auth | `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/username` |
| Posts | `/`, `/posts/new`, `/posts/<id>`, `/posts/<id>/edit` |
| Claims | `/posts/<id>/ownership-questions`, `/posts/<id>/claims/new`, `/posts/<id>/claims`, `/claims/mine`, `/claims/<id>`, `/claims/<id>/review` |
| Messages | `/messages/`, `/messages/new`, `/messages/<id>`, `/messages/unread-count` |
| Notifications | `/notifications/`, `/notifications/<id>/open` |
| Profiles | `/profiles/me`, `/profiles/me/edit`, `/profiles/me/history`, `/profiles/<id>` |
| Admin | `/admin/reports/`, `/admin/reports/<id>/{dismiss,delete-post,ban-user}`, `/admin/users/<id>/{ban,unban}` |
 
</details>
 
---
 
## Project Structure
 
```
.
├── app/
│   ├── __init__.py          # App factory, config, error handlers, / and /healthz
│   ├── models.py            # Users, items, photos, claims, messages, notifications, reports
│   ├── auth/                # Register, log in, log out, choose username
│   ├── posts/               # Posts JSON API, pages, category guess, photo search, auto-close
│   ├── claims/              # Ownership questions, claim submit/review
│   ├── messages/            # Private conversations
│   ├── notifications/       # Notification inbox
│   ├── profiles/            # Profile pages and API, resolved-post history
│   ├── reports/             # Report posts/users, admin review page
│   ├── moderation/          # Bans
│   ├── admin/               # Admin-only decorators
│   ├── photo_pipeline/      # Validate → strip metadata → re-encode
│   ├── storage.py           # S3 upload, presigned URLs, delete
│   ├── model.py             # Category prediction
│   ├── cli.py               # make-admin, remove-admin, close-old-posts
│   ├── static/              # CSS and JavaScript
│   └── templates/           # Jinja templates
├── migrations/              # Alembic migration history
├── tests/                   # pytest suite, fixtures, sample photos
├── documents/               # Architecture, sprint plans, requirements, logs
├── deploy/                  # S3 IAM policy, hosted photo-path check
├── cnn.py                   # Model training
├── data_pipeline.py         # Dataset split
├── ensemble.py              # Checkpoint ensembling
├── best_weights_resnet18_base.pt  # Shipped model checkpoint
├── render.yaml              # Render deployment blueprint
└── run.py                   # WSGI entry point
```
 
---
 
## Deployment
 
[`render.yaml`](render.yaml) is a blueprint for [Render](https://render.com). It
installs CPU-only PyTorch, runs migrations on startup, serves the app with
Gunicorn, and keeps SQLite on a persistent disk at `/var/data`. The blueprint is
not deployed automatically: it needs paid compute and a disk, and it has to be
created by hand in the Render dashboard.
 
The production site is live at <https://lost-and-found-d2a8.onrender.com/>.
 
After deploying, use [`deploy/check_photo_path.py`](deploy/check_photo_path.py)
for the Req 5g check on the hosted site. It creates a GPS-tagged JPEG and a fake
`.jpg`. Post both, then run the script on the photo the site stored to confirm
the metadata was removed. The automated version of this check is
`tests/test_photo_path_integration.py`.
 
---
 
## Known Limitations and Future Work
 
| Limitation | Why it's acceptable for now | Next step |
| --- | --- | --- |
| SQLite with a single Gunicorn worker | Plenty for campus-scale traffic and keeps hosting simple | Move to PostgreSQL and add workers |
| Rate limits are stored in memory | Correct with one worker | Set `RATELIMIT_STORAGE_URI` to Redis when scaling out |
| The model is about 81% accurate | Its guess is only a suggestion, the threshold keeps prefills about 97% correct, and the poster can always change it | Collect more labeled campus photos and retrain |
| 31 trained categories | Unusual items can be posted as **other** | Add categories as data comes in |
| Web only | Pages are tested at phone width | Native mobile app |
 
---
 
## Documentation
 
| Document | Contents |
| --- | --- |
| [Architecture](documents/architecture.md) | Components, data flow, data model, security, hosting, testing |
| [Sprint plan](documents/sprint-plan.md) | Schedule, owners and workload |
| [Sprint 2 requirements](documents/sprint-2-requirements.md) | Sprint 2 acceptance criteria and checkpoint status |
| [Sprint 3 requirements](documents/sprint-3-requirements.md) | Sprint 3 acceptance criteria |
| [Model decisions](documents/model-decisions.md) | Where the weights live, accuracy floors, confidence threshold |
| [Hour log](documents/hour-log.md) | Hours worked by each team member |
 
---
 
## Team
 
**EECS 581, Group 14**
 
| Name | Roles |
| --- | --- |
| Jaycob Campos | Project Manager, ML Lead, ML Engineer |
| Khang Phan | Backend Lead; Posts, Profiles and Reports |
| Andrew Kruckemyer | Database and DevOps; Claims |
| Nick Heyer | Security, Admin and Docs; Search and Browse |
| Jonathan Kazmaier | Frontend Lead; Image Pipeline |
| Lydia Peng | QA Lead; Messaging and Notifications |
 
Built over three agile sprints, Nov 8 to Dec 6, 2026, worth 219 story points
in total. The schedule and points for each person are in the
[sprint plan](documents/sprint-plan.md).
 
