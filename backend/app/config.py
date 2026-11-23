import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./planner.db")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me-in-production-32b!")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
DEADLINE_CHECK_SECONDS = int(os.getenv("DEADLINE_CHECK_SECONDS", "3600"))
