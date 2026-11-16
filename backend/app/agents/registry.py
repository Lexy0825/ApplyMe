"""Agent registry: name → implementation."""

from __future__ import annotations

from app.agents.base import Agent
from app.agents.cover_letter import CoverLetterAgent
from app.agents.cv_tailoring import CvTailoringAgent
from app.agents.estimates import SalaryEstimatesAgent
from app.agents.job_search import JobSearchAgent
from app.agents.profiling import ProfilingAgent
from app.agents.ranking import RankingAgent


def build_agents() -> dict[str, Agent]:
    agents: list[Agent] = [
        ProfilingAgent(),
        JobSearchAgent(),
        SalaryEstimatesAgent(),
        RankingAgent(),
        CvTailoringAgent(),
        CoverLetterAgent(),
    ]
    return {agent.name: agent for agent in agents}


def get_agent(name: str, *, registry: dict[str, Agent] | None = None) -> Agent:
    from app.core import errors

    agents = registry or build_agents()
    agent = agents.get(name)
    if agent is None:
        raise errors.ApiError(
            500, errors.TRANSITION_NOT_ALLOWED, f"No agent registered for step '{name}'."
        )
    return agent
