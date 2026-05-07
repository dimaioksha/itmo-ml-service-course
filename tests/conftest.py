import os
import sys
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "test-secret-key-1234567890")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_USER", "mlservice")
os.environ.setdefault("POSTGRES_PASSWORD", "mlservice")
os.environ.setdefault("POSTGRES_DB", "mlservice_test")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
