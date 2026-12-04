"""Container entry point: runtime-only key, migrations, idempotent seed, one worker."""

import os
from pathlib import Path
import secrets
import subprocess
import sys


if os.environ.get("SECRET_KEY") == "generate" and os.environ.get("ENV", "development") == "development":
    key_path = Path("/data/secrets/jwt-key")
    if not key_path.exists():
        key_path.write_text(secrets.token_hex(32))
        key_path.chmod(0o600)
    os.environ["SECRET_KEY"] = key_path.read_text().strip()

from config import settings  # noqa: E402 -- validate after development bootstrap

settings.video_dir.mkdir(parents=True, exist_ok=True)

if "--check-migrations" in sys.argv:
    raise SystemExit(subprocess.run(["alembic", "check"]).returncode)
if "--reindex" in sys.argv:
    raise SystemExit(subprocess.run(["python", "reindex.py"]).returncode)

subprocess.run(["alembic", "upgrade", "head"], check=True)
subprocess.run(["python", "seed_data.py"], check=True)
os.execvp(
    "uvicorn", ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
)
