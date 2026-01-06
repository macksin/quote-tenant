"""
Agents package for quote entity extraction.

This package contains specialized agents for the extraction pipeline.
"""

from agents.normalizer import create_normalizer_agent
from agents.detector import create_detector_agent
from agents.enricher import create_enricher_agent
from agents.validator import create_validator_agent
from agents.critic import create_critic_agent
from agents.supervisor import create_supervisor_agent

__all__ = [
    "create_normalizer_agent",
    "create_detector_agent",
    "create_enricher_agent",
    "create_validator_agent",
    "create_critic_agent",
    "create_supervisor_agent",
]
