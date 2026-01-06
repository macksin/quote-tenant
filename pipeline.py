"""
Extraction Pipeline - Multi-agent pipeline using ADK primitives.

Combines SequentialAgent for the extraction flow and LoopAgent for refinement.
"""

from google.adk.agents import SequentialAgent, LoopAgent, LlmAgent
from google.adk.models import LiteLlm

from agents.normalizer import create_normalizer_agent
from agents.detector import create_detector_agent
from agents.enricher import create_enricher_agent
from agents.validator import create_validator_agent
from agents.critic import create_critic_agent
from agents.supervisor import create_supervisor_agent


def create_extraction_pipeline(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> SequentialAgent:
    """
    Create the core extraction pipeline as a SequentialAgent.
    
    Flow: detector → enricher → validator
    """
    return SequentialAgent(
        name="extraction_pipeline",
        description="Sequential pipeline for entity detection, enrichment, and validation",
        sub_agents=[
            create_detector_agent(model),
            create_enricher_agent(model),
            create_validator_agent(model),
        ],
    )


def create_refinement_loop(
    model: str = "openrouter/google/gemini-2.5-flash",
    max_iterations: int = 3,
) -> LoopAgent:
    """
    Create the refinement loop using LoopAgent.
    
    The loop continues until the critic approves or max iterations reached.
    """
    # Create a refinement agent that applies critic feedback
    refinement_instruction = """You are a refinement agent for entity extraction.

Given the original text, current extraction, and critic feedback, improve the extraction.

Focus on:
1. Adding missing entities identified in feedback
2. Correcting entities flagged for rechecking
3. Improving low-confidence extractions

Output the improved extraction as a JSON array of entities.
"""
    
    llm = LiteLlm(model=model)
    
    refinement_agent = LlmAgent(
        name="refiner",
        model=llm,
        description="Applies critic feedback to improve extractions",
        instruction=refinement_instruction,
        output_key="refined_entities",
    )
    
    # Pipeline for one iteration: extract → validate → critique
    iteration_pipeline = SequentialAgent(
        name="iteration_pipeline",
        description="One iteration of extraction refinement",
        sub_agents=[
            create_extraction_pipeline(model),
            create_critic_agent(model),
        ],
    )
    
    return LoopAgent(
        name="refinement_loop",
        description="Iteratively refines extraction until quality threshold met",
        sub_agents=[iteration_pipeline, refinement_agent],
        max_iterations=max_iterations,
    )


def create_full_pipeline(
    model: str = "openrouter/google/gemini-2.5-flash",
    max_iterations: int = 3,
) -> SequentialAgent:
    """
    Create the full extraction pipeline including normalization and refinement.
    
    Flow: supervisor → normalizer → refinement_loop
    """
    return SequentialAgent(
        name="quote_extractor",
        description="Full multi-agent pipeline for quote entity extraction",
        sub_agents=[
            create_supervisor_agent(model),
            create_normalizer_agent(model),
            create_refinement_loop(model, max_iterations),
        ],
    )


# Default pipeline instance
def get_pipeline(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> SequentialAgent:
    """Get the default configured extraction pipeline."""
    return create_full_pipeline(model)
