# Smart Attendance System 

## Prerequisites
- Python 3.11 (64-bit). Newer versions will not install these PyTorch versions.
- VS Code, Git, a webcam, internet for the first install.

## Setup (run inside this folder, in the VS Code terminal)

Windows (PowerShell):

    py -3.11 -m venv venv
    venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    copy .env.example .env

If activation is blocked, run this once, then activate again:

    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

macOS / Linux:

    python3.11 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env

## Set the secret key
    python -c "import secrets; print(secrets.token_hex(32))"
Paste the output after SECRET_KEY= in .env.

## Verify
    python verify_setup.py
    python -m pytest
Then:

    flask --app app create-admin admin
    python app.py

Open http://127.0.0.1:5000 and log in.
