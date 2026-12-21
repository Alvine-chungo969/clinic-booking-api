from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import config
from app.database import Base, SessionLocal, engine, get_db
from app.errors import DomainError, domain_error_handler, validation_error_handler
from app.routers import appointments, doctors, patients
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    # create_all is fine for a small start; the README explains the move to migrations.
    Base.metadata.create_all(engine)
    if config.SEED_ON_STARTUP:
        with SessionLocal() as db:
            seed(db)
    yield


app = FastAPI(
    title="Clinic Booking API",
    description="Book, cancel and reschedule 30-minute doctor appointments.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.include_router(appointments.router)
app.include_router(doctors.router)
app.include_router(patients.router)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["meta"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
