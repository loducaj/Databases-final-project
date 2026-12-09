"""Adds a random TOKEN_SECRET to .env, once. The API signs login tokens with it.
Run it from the repo root, after copying .env.example to .env:
    .venv\\Scripts\\python backend\\make_token_secret.py
It never prints the secret: anyone who knew it could make a login token for any user."""
import secrets
import sys
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / ".env"

if not ENV.exists():
    sys.exit("No .env yet. Copy .env.example to .env first.")
text = ENV.read_text(encoding="utf-8-sig")
if any(line.startswith("TOKEN_SECRET=") for line in text.splitlines()):
    print("TOKEN_SECRET is already in .env. Nothing changed.")
else:
    with ENV.open("a", encoding="utf-8") as env:
        if text and not text.endswith("\n"):
            env.write("\n")
        env.write(f"TOKEN_SECRET={secrets.token_urlsafe(48)}\n")
    print("Added a random TOKEN_SECRET to .env.")
