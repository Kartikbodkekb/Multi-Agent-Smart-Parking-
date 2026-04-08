"""
  POST /reset: Start new episode
  POST /step:  Take an action
  GET  /state: Get current episode state
  GET  /grade: Get final score (call after done=true)
  GET  /tasks: List available tasks
  GET  /health: Health check
"""

import os
import sys

# Allow imports from parent dir (models.py lives there)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import Any, Dict

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from models import ParkingAction, ParkingObservation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parking_environment import ParkingEnvironment

app = FastAPI(
    title="Smart Parking Environment",
    description=(
        "OpenEnv-compatible environment simulating urban parking in congested "
        "Indian market areas (Tulshibaug, Dagdusheth, Pimpri Market)."
    ),
    version="1.0.0",
)

_envs: Dict[str, ParkingEnvironment] = {}


def _get_env(task: str = "easy") -> ParkingEnvironment:
    if task not in _envs:
        _envs[task] = ParkingEnvironment(task=task)
    return _envs[task]


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "env": "smart_parking_env"}


@app.get("/tasks")
def list_tasks() -> Dict[str, Any]:
    return {
        "tasks": [
            {
                "id": "easy",
                "name": "Residential Area",
                "difficulty": "easy",
                "description": "Low traffic, high availability. Goal: park quickly.",
            },
            {
                "id": "medium",
                "name": "Shopping Area",
                "difficulty": "medium",
                "description": "Moderate traffic, limited slots. Balance time and cost.",
            },
            {
                "id": "hard",
                "name": "Urban Market / Festival",
                "difficulty": "hard",
                "description": (
                    "Very high traffic, scarce slots, festival conditions. "
                    "Goal: strategic survival and optimization."
                ),
            },
        ]
    }


class ResetRequest(BaseModel):
    task: str = "easy"


# ── FIX: async + await throughout ────────────────────────────────────────────

@app.post("/reset")
async def reset(request: ResetRequest) -> Dict[str, Any]:
    """Start a new episode for the given task."""
    if request.task not in ParkingEnvironment.VALID_TASKS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid task '{request.task}'. Choose from: {ParkingEnvironment.VALID_TASKS}",
        )
    env = ParkingEnvironment(task=request.task)
    _envs[request.task] = env
    # FIX: await async reset
    result = await env.reset()
    return {
        "observation": result.observation,
        "task": request.task,
        "episode_id": env.state()["episode_id"],
    }


class StepRequest(BaseModel):
    action: ParkingAction
    task: str = "easy"


@app.post("/step")
async def step(request: StepRequest) -> Dict[str, Any]:
    """Take one action in the environment."""
    env = _get_env(request.task)
    if env._done:
        raise HTTPException(
            status_code=400,
            detail="Episode is done. Call /reset to start a new episode.",
        )
    try:
        # FIX: await async step + correct StepResult unpacking
        result = await env.step(request.action)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "observation": result.observation,
        "reward": result.reward,
        "done": result.done,
        "info": {},
    }


@app.get("/state")
def state(task: str = "easy") -> Dict[str, Any]:
    """Return current episode metadata."""
    env = _get_env(task)
    # FIX: env.state() now exists (sync method)
    return env.state()


@app.get("/grade")
async def grade(task: str = "easy") -> Dict[str, Any]:
    """Return the final score for the completed episode (0.0 → 1.0)."""
    env = _get_env(task)
    # FIX: await async grade
    score = await env.grade()
    return {
        "score": score,
        "task": task,
        "parked": env._obs.parked if env._obs else False,
        "steps": env._step_count,
    }


def main() -> None:
    """Start the uvicorn server. Called by the console_script entry point."""
    uvicorn.run(
        "server.app:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )


if __name__ == "__main__":
    main()