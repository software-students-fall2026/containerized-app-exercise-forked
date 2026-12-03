[![ML client CI](https://github.com/software-students-fall2026/containerized-app-exercise-forked/actions/workflows/ml-ci.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-forked/actions/workflows/ml-ci.yml)
[![Web app CI](https://github.com/software-students-fall2026/containerized-app-exercise-forked/actions/workflows/web-app-ci.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-forked/actions/workflows/web-app-ci.yml)
[![Lint](https://github.com/software-students-fall2026/containerized-app-exercise-forked/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-forked/actions/workflows/lint.yml)

# Sign2Text

Sign2Text is a browser tool for translating American Sign Language (ASL) fingerspelling. Hold a sign in front of your webcam and the app predicts the corresponding letter. The dashboard shows your recent predictions, their confidence scores, and how often each letter was predicted. You can also play Hangman and Wordle with signed or typed guesses and explore shared letter collections in Bottles.

## Team Members

- [Shuo Cao](https://github.com/ShuoWu6529)
- [Jack Jiang](https://github.com/jack-k-jiang)
- [Ronald Szeto](https://github.com/ronaldszeto)
- [Eric Wu](https://github.com/ew2725)
- [Ruikun Xu](https://github.com/xuruikun)

## How it works

Sign2Text runs in three Docker containers on a shared network.

| Container | Folder | What it does |
| --- | --- | --- |
| `web-app` | `web-app/` | Serves the pages, handles user accounts, forwards camera frames, and saves game scores and bottle contributions. |
| `ml-client` | `machine-learning-client/` | Uses MediaPipe to find a hand in each frame and a random forest to classify its pose, and returns the predicted letter and confidence score. |
| `mongo` | Official `mongo` image | Stores accounts, predictions, Hangman and Wordle scores, and bottles. |

While the camera is on, your browser sends short bursts of frames to the web app, which forwards them to the ML client along with your account ID. When the ML client recognizes a letter, it saves the prediction to MongoDB and the web app adds the letter to a shared bottle. Each bottle holds up to 50 letters.

## Installation & Start

### Requirements

- [Git](https://git-scm.com/downloads) to clone the repository.
- [Docker Desktop](https://www.docker.com/products/docker-desktop/). Start Docker before running the app.
- Internet access for the first Docker build.
- A browser with webcam access.

### Starting the app

1. Clone the repository.

   ```bash
   git clone https://github.com/software-students-fall2026/containerized-app-exercise-forked.git
   cd containerized-app-exercise-forked
   ```

2. Build and start the containers.

   ```bash
   docker compose up --build
   ```

3. [Open Sign2Text](http://localhost:5000) when the web app is listening.

### Using Sign2Text

1. Choose **Register** and create an account. After you register, you sign in automatically.
2. On **Sign Translator**, click **Start Camera** and allow camera access. Hold one hand clearly in view and sign a letter. The app shows its prediction automatically. Click **End Camera** when you’re finished.
3. Check **Translated Letters** for your latest 20 predictions and **Letter Frequency** for counts across your saved predictions. Click **Load Sample Letters** to try the dashboard without a camera.
4. Open **Hangman** and hold a sign until it registers as a guess, or type a letter. The app saves your wins and losses.
5. Open **Wordle** and sign or type a five-letter guess. Click **Submit** or press **Enter**. The app saves your wins and losses.
6. Open **Bottles** and select a bottle or choose **Open Random Bottle**.

### Stopping the app

Press `Ctrl+C` if Docker Compose is running in the foreground. Run the following command from the repository root to remove the containers and keep the database.

```bash
docker compose down
```

Add `--volumes` only when you want to permanently erase the local database.

## Configuration

Docker Compose starts with the defaults below. To customize them, copy [.env.example](.env.example) to `.env` in the repository root.

| Variable | Default | Purpose |
| --- | --- | --- |
| `WEB_APP_PORT` | `5000` | Port for the web app. |
| `ML_CLIENT_PORT` | `6700` | Port for the ML client. |
| `MONGO_PORT` | `27017` | Host port for MongoDB. The containers connect to port `27017` inside Docker Compose. |
| `MONGO_URI` | `mongodb://localhost:27017/` | Database address when developing locally without docker containers for web-app and ml-client. |
| `ML_CLIENT_URL` | `http://localhost:6700` | ML API base URL when running developing locally without docker containers for web-app and ml-client. |
| `SECRET_KEY` | `sign2text-local-dev-key` in Docker Compose | Flask session-signing key. Docker Compose uses the local default when the value is unset or empty. |

To set your own `SECRET_KEY`, run `python -c "import secrets; print(secrets.token_hex(32))"` and paste the output in place of the placeholder in `.env`. Use a private key for shared deployments and keep `.env` out of Git.

Run `docker compose up -d` to apply the changes.

## Database

MongoDB starts automatically with Docker Compose and creates collections as you use the app. The app can start with an empty database.

To populate the dashboard, sign in and click **Load Sample Letters**. Each click adds four sample predictions to your account.

**Clear Predictions** deletes your prediction history, including samples, and resets the frequency chart.

| Collection | Contents |
| --- | --- |
| `users` | Usernames and password hashes |
| `predictions` | Per-account letters, confidence scores, timestamps, and frame counts for camera predictions |
| `hangman_scores` | Hangman wins and losses per account |
| `wordle_scores` | Wordle wins and losses per account |
| `bottles` | Shared letter collections with contributor IDs |

Run the following command to inspect the predictions collection in `myappdb` while the containers are running.

```bash
docker compose exec mongo mongosh myappdb --eval "db.predictions.find().toArray()"
```

Replace `predictions` with another collection name to inspect that collection.

## Development

Each subsystem has its own [Pipenv](https://pipenv.pypa.io/) environment and uses Python 3.15.

### Run without Docker Compose

1. Start MongoDB in a standalone container.

   ```bash
   docker run --name sign2text-mongo -d -p 127.0.0.1:27017:27017 -v sign2text-mongo-data:/data/db mongo:latest
   ```

2. Create `.env` in the repository root as described under [Configuration](#configuration). Keep `MONGO_URI=mongodb://localhost:27017/` and `ML_CLIENT_URL=http://localhost:6700`, and set your own `SECRET_KEY`.

3. Start the ML client in one terminal from the repository root.

   ```bash
   cd machine-learning-client
   pipenv sync --dev
   pipenv run python client.py
   ```

4. Start the web app in a second terminal from the repository root.

   ```bash
   cd web-app
   pipenv sync --dev
   pipenv run python app.py
   ```

5. [Open Sign2Text](http://localhost:5000).

### Tests

Run each block from the repository root.

**Web app**

```bash
cd web-app
pipenv sync --dev
pipenv run coverage run --source=. -m pytest tests/
pipenv run coverage report --omit="tests/*"
```

**ML client**

```bash
cd machine-learning-client
pipenv sync --dev
pipenv run coverage run --source=. -m pytest tests/
pipenv run coverage report --omit="tests/*"
```

### Formatting and linting

Run these commands inside `web-app/` or `machine-learning-client/` before opening a pull request.

```bash
pipenv run black .
pipenv run pylint *.py tests/*.py
```