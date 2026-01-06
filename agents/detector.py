"""
Entity Detector Agent - Identifies and classifies entity mentions.

Detects trading entities from normalized text and classifies them by type.
"""

from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm


DETECTOR_INSTRUCTION = """You are an entity detector for LATAM derivatives trading quotes.

From the normalized quote text, identify ALL trading entities and classify them.

**Entity Types to detect:**
- PRODUCT_TYPE: NDF, CDI swap, FX forward, DI futures, cupom cambial
- CURRENCY_PAIR: USD/BRL, EUR/USD, MXN/USD, etc.
- NOTIONAL: Trading amounts (50MM, 10 milhões, 25M USD)
- RATE: Prices, rates, spreads (5.45, +15bps, 13.25%)
- TENOR: Duration periods (1Y, 6M, 3 months, 1 year)
- DATE: Settlement dates, fixing dates (15-Jan, 02/03/2026)
- DIRECTION: Buy/Sell indicators (compra, vende, bid, offer, pago, dado)
- COUNTERPARTY: Bank/institution names (Santander, Bradesco, JPM)
- BROKER: Broker names (BGC, Tradition, ICAP)

**Output format (JSON list):**
```json
[
  {
    "entity_type": "PRODUCT_TYPE",
    "raw_text": "NDF",
    "canonical_value": "Non-Deliverable Forward"
  },
  {
    "entity_type": "CURRENCY_PAIR",
    "raw_text": "USD/BRL",
    "canonical_value": "USD/BRL"
  }
]
```

**Rules:**
1. Extract EVERY entity you can identify
2. Be precise with span boundaries
3. For rates/prices, preserve exact numeric values
4. For multiple "Ref" updates, each is a separate entity set
5. If unsure about type, use your best judgment

Analyze the text and output only the JSON array of entities.
"""


def create_detector_agent(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> LlmAgent:
    """Create the entity detector agent."""
    
    llm = LiteLlm(model=model)
    
    return LlmAgent(
        name="entity_detector",
        model=llm,
        description="Detects and classifies trading entities from text",
        instruction=DETECTOR_INSTRUCTION,
        output_key="raw_entities",
    )
