"""
Quote Tenant - Starter Agent with Google ADK and OpenRouter

This module provides a starter agent configured to use OpenRouter via LiteLLM.
"""

import os
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm

# Load environment variables from .env file
load_dotenv()


def create_agent(
    model: str = "openrouter/anthropic/claude-sonnet-4",
    name: str = "quote_agent",
    description: str = "A helpful assistant agent",
    instruction: str = "You are a helpful assistant. Answer questions clearly and concisely.",
) -> LlmAgent:
    """
    Create an LLM agent using OpenRouter via LiteLLM.

    Args:
        model: The OpenRouter model to use (format: openrouter/provider/model-name)
        name: The agent's name
        description: The agent's description
        instruction: The system instruction for the agent

    Returns:
        LlmAgent: A configured agent instance
    """
    # Ensure OpenRouter API key is set
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY environment variable is not set. "
            "Please set it in your .env file or environment."
        )

    # Create the LiteLLM wrapper for OpenRouter
    llm = LiteLlm(model=model)

    # Create and return the agent
    agent = LlmAgent(
        name=name,
        model=llm,
        description=description,
        instruction=instruction,
    )

    return agent


# Default agent instance for quick imports
def get_default_agent() -> LlmAgent:
    """Get the default configured agent."""
    return create_agent()


if __name__ == "__main__":
    # Quick test to verify the agent can be created
    print("Creating test agent...")
    agent = create_agent()
    print(f"✓ Agent '{agent.name}' created successfully!")
    print(f"  Model: openrouter/anthropic/claude-sonnet-4")
    print(f"  Description: {agent.description}")
