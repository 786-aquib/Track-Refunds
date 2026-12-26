"""Anonymous sample-only Vercel function. Never mount the private API routers."""
import os

os.environ["DATABASE_URL"] = "postgresql://localhost/disabled"
os.environ["GOOGLE_API_KEY"] = ""
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from app import insights, recovery

app = FastAPI(openapi_url=None)


class Demo(BaseModel):
    path: str
    body: dict


@app.post("/api/demo")
def demo(data: Demo, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if data.path == "/insights":
        query = insights.Query.model_validate({**data.body, "demo": True, "gemini": False})
        return insights.insights(query, None, response)
    if data.path == "/recovery/sample":
        return recovery.preview("sample", None, response)
    if data.path in ("/recovery/sample/pdf", "/recovery/sample/check"):
        return recovery.prepare("sample", data.path.split("/")[-1],
                                recovery.Action(**data.body), None, response)
    raise HTTPException(404)
