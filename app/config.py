import os
from zoneinfo import ZoneInfo

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./clinic.db")

# Hosts like Render/Heroku hand out "postgres://..." which SQLAlchemy 2 rejects.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

CLINIC_TZ = ZoneInfo(os.getenv("CLINIC_TZ", "Africa/Nairobi"))

SLOT_MINUTES = 30
MIN_LEAD_MINUTES = 60  # can't book/reschedule into a slot starting within the next hour

SEED_ON_STARTUP = os.getenv("SEED_ON_STARTUP", "true").lower() == "true"
