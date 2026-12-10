import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from dotenv import load_dotenv
from database.db import init_db
from routes.auth_routes import router as auth_router
from routes.user_routes import router as user_router

load_dotenv()

API_PREFIX = os.getenv("API_PREFIX", "/api/v1")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Employee Timesheet Management System",
    lifespan=lifespan,
)

app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(user_router, prefix=API_PREFIX)


@app.get(f"{API_PREFIX}/")
def health_check():
    return {"status": "ok", "message": "Server is running"}
