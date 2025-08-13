import uuid
import time
from langgraph.graph import StateGraph
from langchain.chat_models import init_chat_model
from langchain.schema import HumanMessage
from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------
# MongoDB Setup for Caching
# ---------------------------
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGODB_DB", "multiagent_db")
MONGO_COLL = os.getenv("MONGODB_COLL", "sessions")
mongo_client = MongoClient(MONGO_URI)
mongo_db = mongo_client[MONGO_DB]
sessions_coll = mongo_db[MONGO_COLL]


# ---------------------------
# Project State
# ---------------------------
class ProjectState(dict):
    pass


# ---------------------------
# LLM Factory
# ---------------------------
def create_llm():
    # You can swap to Groq or any provider here
    return init_chat_model(model="groq:llama-3.3-70b-versatile", temperature=0)


# ---------------------------
# Role Prompts
# ---------------------------
ROLE_PROMPTS = {
    "manager": "You are the Manager Agent. Break down the project into tasks and assign the next specialist: designer, developer, or tester.",
    "designer": "You are the Designer Agent. Create a UI/UX specification for the given project requirement.",
    "developer": "You are the Developer Agent. Write functional code based on the design specification.",
    "tester": "You are the Tester Agent. Review the code and return a pass/fail report with issues if any.",
}


# ---------------------------
# Helper: Run an Agent
# ---------------------------
def run_agent(role, state):
    # Ensure session ID exists
    if "_id" not in state:
        state["_id"] = str(uuid.uuid4())

    # Cache check — skip if we already have output
    if role in state:
        print(f"✅ Using cached {role} output")
        return state

    llm = create_llm()
    messages = [
        HumanMessage(content=f"{ROLE_PROMPTS[role]}\n\nProject Context: {state}")
    ]
    print(f"🚀 Running {role} agent...")
    output = llm(messages).content
    state[role] = output

    # Save partial state to MongoDB
    sessions_coll.update_one(
        {"_id": state["_id"]}, {"$set": {role: output}}, upsert=True
    )

    # Delay to avoid hitting RPM limit
    time.sleep(2)
    return state


# ---------------------------
# Agent Functions
# ---------------------------
def manager(state):
    if "designer" not in state:
        state["next"] = "designer"
    elif "developer" not in state:
        state["next"] = "developer"
    elif "tester" not in state:
        state["next"] = "tester"
    else:
        state["next"] = "done"
    return run_agent("manager", state)


def done(state):
    print("Project complete!")
    return state


def designer(state):
    return run_agent("designer", state)


def developer(state):
    return run_agent("developer", state)


def tester(state):
    return run_agent("tester", state)


# ---------------------------
# Build Graph
# ---------------------------
graph = StateGraph(ProjectState)
graph.add_node("manager", manager)
graph.add_node("designer", designer)
graph.add_node("developer", developer)
graph.add_node("tester", tester)
graph.add_node("done", done)

graph.add_edge("manager", "designer")
graph.add_edge("manager", "developer")
graph.add_edge("manager", "tester")
graph.add_edge("designer", "manager")
graph.add_edge("developer", "manager")
graph.add_edge("tester", "done")

graph.set_entry_point("manager")

# Compile runnable graph
app_graph = graph.compile()
