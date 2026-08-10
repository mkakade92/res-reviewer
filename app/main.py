from fastapi import FastAPI
from fastapi.templating import Jinja2Templates

from app.api.routes import router

app = FastAPI(title="Resume Reviewer")
templates = Jinja2Templates(directory="app/templates")

app.include_router(router)
