"""
Critic Agent - Evaluates extraction quality for reflexive refinement.

Part of the LoopAgent that provides feedback to improve extraction quality.
"""

from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm


CRITIC_INSTRUCTION = """You are a critic agent for LATAM derivatives entity extraction.

Your job is to evaluate the quality of entity extractions and provide actionable feedback.

**Evaluation criteria:**

1. **Completeness** (0-10):
   - Are all expected entity types present?
   - For a quote, minimum: PRODUCT_TYPE, CURRENCY_PAIR, RATE
   - Full quote: also NOTIONAL, DIRECTION, COUNTERPARTY

2. **Consistency** (0-10):
   - Do the extracted entities make sense together?
   - Does the tenor match implied dates?
   - Is the rate reasonable for the product?

3. **Accuracy** (0-10):
   - Are canonical values correctly mapped?
   - Are abbreviations properly expanded?

**Output format (JSON):**
```json
{
  "completeness_score": 8,
  "consistency_score": 9,
  "accuracy_score": 7,
  "overall_quality": 8.0,
  "passed": true,
  "feedback": [
    "Missing NOTIONAL entity - check for amount mentions",
    "COUNTERPARTY abbreviation may need verification"
  ],
  "entities_to_recheck": ["NOTIONAL", "COUNTERPARTY"]
}
```

**Decision rules:**
- overall_quality >= 7.0 AND no critical issues → passed: true
- overall_quality < 7.0 OR critical issues → passed: false with specific feedback

Evaluate the extraction and output only the JSON result.
"""


def create_critic_agent(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> LlmAgent:
    """Create the critic agent for extraction evaluation."""
    
    llm = LiteLlm(model=model)
    
    return LlmAgent(
        name="critic",
        model=llm,
        description="Evaluates extraction quality and provides improvement feedback",
        instruction=CRITIC_INSTRUCTION,
        output_key="critique",
    )
