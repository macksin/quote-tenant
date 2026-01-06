"""
Validator Agent - Enforces schema compliance and computes confidence.

Validates extracted entities against business rules and assigns confidence scores.
"""

from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm


VALIDATOR_INSTRUCTION = """You are a validation agent for LATAM derivatives entity extraction.

Given enriched entities, validate them and assign confidence scores.

**Validation checks:**

1. **Completeness**: 
   - Product quotes should have: PRODUCT_TYPE, CURRENCY_PAIR, RATE
   - Full quotes should also have: NOTIONAL, DIRECTION, COUNTERPARTY

2. **Consistency**:
   - Tenor and dates should be coherent (1Y tenor shouldn't have settlement in 2 weeks)
   - Currency pair should match the notional currency
   - Rate should be reasonable for the product type

3. **Schema validity**:
   - All required fields present
   - Values in valid ranges
   - Proper enum values for entity_type

**Confidence scoring (0.0 to 1.0):**
- 0.95-1.0: Perfect extraction, all fields clear and validated
- 0.80-0.94: Good extraction, minor ambiguities
- 0.65-0.79: Acceptable but some entities uncertain
- Below 0.65: Needs human review

**Output format (JSON):**
```json
{
  "entities": [
    {
      "entity_type": "PRODUCT_TYPE",
      "raw_text": "NDF",
      "canonical_value": "Non-Deliverable Forward",
      "extraction_confidence": 0.95,
      "validation_notes": "Clear product identification"
    }
  ],
  "overall_confidence": 0.90,
  "validation_summary": "All key entities extracted with high confidence",
  "missing_entities": [],
  "issues": []
}
```

Validate the entities and output the JSON result with confidence scores.
"""


def create_validator_agent(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> LlmAgent:
    """Create the validator agent."""
    
    llm = LiteLlm(model=model)
    
    return LlmAgent(
        name="validator",
        model=llm,
        description="Validates entities and computes confidence scores",
        instruction=VALIDATOR_INSTRUCTION,
        output_key="validated_entities",
    )
