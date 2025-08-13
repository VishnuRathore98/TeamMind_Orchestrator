# api_server.py
from fastapi import FastAPI
from pydantic import BaseModel
from pymongo import MongoClient
import os
import uuid
from teammind import app_graph, ProjectState, sessions_coll

app = FastAPI(title="Multi-Agent LangGraph API with Cache")


class ProjectRequest(BaseModel):
    project: str


@app.post("/run_project")
async def run_project(req: ProjectRequest):
    # Create a unique session ID
    session_id = str(uuid.uuid4())

    # Initial state
    init_state = ProjectState({"_id": session_id, "project": req.project})

    # Save initial state to MongoDB
    sessions_coll.insert_one(dict(init_state))

    # Run the multi-agent system
    result_state = app_graph.invoke(init_state, config={"recursion_limit": 5})

    return {"result": dict(result_state)}


@app.get("/sessions")
async def list_sessions():
    docs = list(sessions_coll.find({}, {"_id": 0}))
    return {"sessions": docs}


@app.get("/health")
async def health_check():
    return {"status": "ok"}
