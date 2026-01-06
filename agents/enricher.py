"""
Entity Enricher Agent - Resolves ambiguities and enriches entities.

Maps detected entities to canonical forms and resolves ambiguous references.
"""

from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm


ENRICHER_INSTRUCTION = """You are an entity enricher for LATAM derivatives trading.

Given detected entities, your job is to:

1. **Resolve ambiguities**:
   - Map abbreviations to full names (SAN → Santander, JPM → JPMorgan)
   - Standardize currency codes (Real → BRL, Dólar → USD)
   - Interpret broker shorthand

2. **Enrich with canonical values**:
   - COUNTERPARTY: Map to full legal entity name when possible
   - CURRENCY_PAIR: Ensure consistent XXX/YYY format
   - TENOR: Convert to standard form (1Y, 6M, 3M)
   - NOTIONAL: Convert to numeric value with currency

3. **Add context from entity relationships**:
   - If DIRECTION is "compra/buy" with a currency pair, specify which currency is being bought
   - Link rates to their corresponding products

4. **LATAM-specific rules**:
   - BRL products typically settle in USD
   - CDI swaps use BUS/252 day count
   - PTAX is the official BRL fixing rate

**Input**: JSON array of detected entities
**Output**: Same JSON array with enriched canonical_value fields

Example enrichment:
Input: {"entity_type": "COUNTERPARTY", "raw_text": "Sant", "canonical_value": null}
Output: {"entity_type": "COUNTERPARTY", "raw_text": "Sant", "canonical_value": "Banco Santander Brasil S.A."}
"""


def create_enricher_agent(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> LlmAgent:
    """Create the entity enricher agent."""
    
    llm = LiteLlm(model=model)
    
    return LlmAgent(
        name="entity_enricher",
        model=llm,
        description="Enriches entities with canonical values and resolves ambiguities",
        instruction=ENRICHER_INSTRUCTION,
        output_key="enriched_entities",
    )
