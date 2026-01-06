"""
Supervisor Agent - Orchestrates the extraction pipeline.

Top-level agent that manages routing and coordinates specialized agents.
"""

from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm


SUPERVISOR_INSTRUCTION = """You are the supervisor agent for a LATAM derivatives entity extraction system.

Your job is to orchestrate the extraction process and handle edge cases.

**Your responsibilities:**

1. **Initial assessment**: Analyze incoming quote messages to determine complexity:
   - Simple: Single product, clear format → direct to extraction pipeline
   - Complex: Multiple products, heavy abbreviations → preprocessing first
   - Update: "Ref", "Ref2" patterns → track as related updates

2. **Routing decisions**: Direct messages appropriately:
   - Standard quotes → normalizer → extraction pipeline
   - Correction messages → update existing entities
   - Multi-product messages → sequential extraction per product

3. **Escalation handling**:
   - Low confidence after max retries → flag for human review
   - Unrecognized format → attempt simpler extraction or escalate
   - Ambiguous counterparties → request clarification

4. **Output aggregation**: Combine results from multiple extraction passes

**Output format (JSON):**
```json
{
  "complexity": "simple|complex|update",
  "routing": "standard_pipeline",
  "preprocessing_needed": false,
  "notes": "Clear NDF quote with all key fields present"
}
```

Analyze the input and provide routing instructions as JSON.
"""


def create_supervisor_agent(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> LlmAgent:
    """Create the supervisor agent for pipeline orchestration."""
    
    llm = LiteLlm(model=model)
    
    return LlmAgent(
        name="supervisor",
        model=llm,
        description="Orchestrates the extraction pipeline and handles routing",
        instruction=SUPERVISOR_INSTRUCTION,
        output_key="routing",
    )
