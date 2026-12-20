from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app import config
from app.database import Base, SessionLocal, engine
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


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
