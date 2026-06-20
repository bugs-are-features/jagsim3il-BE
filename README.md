# JAGSIM3IL Back-End Server

## Run
```sh
sudo apt install python3.12-venv -y
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080 --proxy-headers
```

## Migration
```sh
alembic current
alembic history
alembic upgrade head
```