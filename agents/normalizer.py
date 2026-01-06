"""
Normalizer Agent - Preprocesses messy broker messages.

Handles:
- Abbreviation expansion (1Y → 1 year, CDI, NDF, etc.)
- Multilingual text normalization (Portuguese/Spanish/English)
- Common broker shorthand interpretation
"""

from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm


NORMALIZER_INSTRUCTION = """You are a text normalizer for LATAM derivatives trading messages.

Your job is to clean and normalize broker quote messages by:

1. **Expand abbreviations**:
   - Time periods: 1Y → 1 year, 6M → 6 months, 3M → 3 months
   - Products: NDF → Non-Deliverable Forward, CDI → Certificado de Depósito Interbancário
   - Common terms: ptos → basis points, fig → figure (100 bps), half → 50 basis points
   - Counterparties: SAN/Sant → Santander, Brad/BBDC → Bradesco

2. **Standardize currency pairs**: Always use format XXX/YYY (e.g., USD/BRL)

3. **Preserve numbers and rates exactly** as they appear

4. **Handle multilingual text**: The message may mix Portuguese, Spanish, and English

5. **Identify "Ref" updates**: Messages with "Ref", "Ref2", etc. indicate price updates

Output the normalized text clearly. If you cannot normalize something, keep it as-is.

Example:
Input: "NDF 1Y USD/BRL 5.45 SAN compra 50MM"
Output: "Non-Deliverable Forward 1 year USD/BRL rate 5.45 Santander buying 50 million USD notional"
"""


def create_normalizer_agent(
    model: str = "openrouter/google/gemini-2.5-flash"
) -> LlmAgent:
    """Create the normalizer agent for text preprocessing."""
    
    llm = LiteLlm(model=model)
    
    return LlmAgent(
        name="normalizer",
        model=llm,
        description="Normalizes and cleans broker quote messages",
        instruction=NORMALIZER_INSTRUCTION,
        output_key="normalized_text",
    )
