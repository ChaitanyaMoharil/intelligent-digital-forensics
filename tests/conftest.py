"""Shared pytest bootstrap.

Puts backend/ on sys.path (so `import app...` resolves regardless of the
directory pytest is invoked from) and provides dummy env vars for
app.core.config.Settings so importing the app package doesn't require a
live .env / real Postgres-Minio-Redis-Qdrant stack for unit tests.

This file didn't exist before; it's shared test infrastructure only (no
business logic), added because tests/test_contracts.py already needed it
to import `app.*` and no unit test in the repo could otherwise run
without a real .env file.
"""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_DEFAULT_TEST_ENV = {
    "POSTGRES_USER": "test",
    "POSTGRES_PASSWORD": "test",
    "POSTGRES_DB": "test",
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5432",
    "REDIS_URL": "redis://localhost:6379/0",
    "MINIO_ROOT_USER": "test",
    "MINIO_ROOT_PASSWORD": "test",
    "MINIO_URL": "http://localhost:9000",
    "QDRANT_HOST": "localhost",
    "QDRANT_PORT": "6333",
    "SECRET_KEY": "test-secret-key",
}

for key, value in _DEFAULT_TEST_ENV.items():
    os.environ.setdefault(key, value)
