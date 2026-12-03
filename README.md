![Lint](https://github.com/software-students-fall2026/containerized-app-exercise-cozy-crabs/actions/workflows/lint.yml/badge.svg)
![ML Client CI](https://github.com/software-students-fall2026/containerized-app-exercise-cozy-crabs/actions/workflows/ml-client.yml/badge.svg)
![Web App CI](https://github.com/software-students-fall2026/containerized-app-exercise-cozy-crabs/actions/workflows/web-app.yml/badge.svg)

# Cozy Crabs Sound Classifier

Record a clip from your microphone in the browser, and our app tells you what it hears. A machine learning client uses Google's [YAMNet](https://www.tensorflow.org/hub/tutorials/yamnet) model to recognize sounds in each recording (speech, music, clapping, finger snapping, typing, and hundreds of other categories) and measures things like duration and loudness. The results are saved to a database and shown in the web app:

- **Record:** capture a clip in your browser and send it off for analysis
- **History:** browse every past recording, and open any one to play it back and see its detected sounds and stats
- **Stats:** charts and totals across all your recordings
- **Accounts:** create an account and log in so your recordings, history, and stats stay private to you

The system runs as three Docker containers:

- **`machine-learning-client/`** – a Python program that picks up new recordings, classifies them with YAMNet, and saves the results to the database
- **`web-app/`** – a Flask app for recording audio and viewing results on the dashboard
- **`mongodb`** – a MongoDB database that both of the above read from and write to

## Team

- [Angelina](https://github.com/ange285)
- [Anthony](https://github.com/aw4580)
- [Daran Tung](https://github.com/slvrtngd)
- [Sara Herschmann](https://github.com/saramhersch)
- [Tristan](https://github.com/Trisolis)

## Running the app

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows, macOS, or Linux)
- [Git](https://git-scm.com/downloads)

That's all you need to run the app. Python and pipenv are only needed to run tests or develop without Docker (see below).

### 1. Clone the repository

```bash
git clone https://github.com/software-students-fall2026/containerized-app-exercise-cozy-crabs.git
cd containerized-app-exercise-cozy-crabs
```

### 2. Set up environment variables

Copy the example file to create your own `.env`:

```bash
# macOS / Linux
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Then open `.env` and fill in real values:

| Variable | What it is | Example |
| --- | --- | --- |
| `MONGO_URI` | Connection string for MongoDB. Inside Docker the host is the compose service name `mongodb`; running locally without Docker, use `localhost`. | `mongodb://mongodb:27017/voiceproject` |
| `FLASK_DEBUG` | `1` to turn on Flask debug mode during development, `0` otherwise | `1` |
| `SECRET_KEY` | Secret Flask uses to sign login sessions. Set it to a long random string, e.g. the output of `python -c "import secrets; print(secrets.token_hex(32))"`. | `change-me` |
| `AUDIO_DIR` | Folder where the web app saves recordings. Leave this as is when using Docker, or set it to any local folder if not using Docker. | `/data/audio` |

Never commit `.env`. It is already listed in `.gitignore`.

### 3. Start all containers

```bash
docker compose up --build
```

This builds and starts the database, the web app, and the ML client together. Once everything is running, open **http://localhost:5000** in your browser.

> **Mac users:** macOS uses port 5000 for AirPlay. If the page won't load or you get "address already in use", turn off AirPlay Receiver in System Settings → General → AirDrop & Handoff, then run `docker compose up` again.

To stop everything, press `Ctrl+C`, then run:

```bash
docker compose down

```
### 4. Create an account

Open **http://localhost:5000** and go to the **Account** page. Pick a username and an 8–128 character password to create an account, or log in to an existing one. Your recordings, history, and stats are private to your account.

### 5. (Optional) Load starter data

To fill the dashboard with 20 fake recordings for testing, run this while the containers are up:

```bash
docker compose exec web-app python seed_data.py
```

This also creates a demo account that owns the sample recordings. Log in with username **`demo`** and password **`demopassword`** to see them.

You can run it again at any time. It only replaces previously seeded entries and leaves real recordings alone.

## Development

Each subsystem has its own dependencies managed with [pipenv](https://pipenv.pypa.io/) and needs Python 3.12.

```bash
pip install pipenv

cd web-app            # or machine-learning-client
pipenv install --dev
```

### Running tests

```bash
pipenv run pytest --cov=. --cov-report=term-missing
```

Each subsystem must keep at least 80% test coverage. CI fails below that.

### Formatting and linting

```bash
pipenv run black .
pipenv run pylint .
```

Both run automatically on every pull request.

## Continuous integration

GitHub Actions runs three workflows:

- **lint-free** – runs `black` and `pylint` on both subsystems for every push and pull request
- **ML Client CI** and **Web App CI** – install dependencies, run tests with coverage, and build each Docker image on every pull request to `main` and every merge to `main`

## Task board

See our [project board](https://github.com/orgs/software-students-fall2026/projects/102) for tasks and progress.
