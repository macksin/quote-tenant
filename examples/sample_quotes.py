"""
Sample broker quote messages for testing the extraction pipeline.
"""

SAMPLE_QUOTES = [
    # Simple NDF quote in Portuguese
    "NDF 1Y USD/BRL 5.45 Sant compra 50MM",
    
    # Full quote with broker
    "BGC: NDF 6M USDBRL 5.32/5.35 bid/offer 25MM Bradesco",
    
    # CDI swap quote
    "Swap DI 1Y 13.25% Itau paga 100MM BRL",
    
    # Multiple Ref updates (common in chat)
    """Ref: NDF 1Y 5.45
Ref2: 5.47
Ref3: 5.48 done 50MM JPM""",
    
    # Mixed language quote
    "Vou fazer um NDF de 50MM USD/BRL 1 ano, cotação 5.45, Santander compra",
    
    # Complex multi-product
    """USDBRL spot 5.40
NDF 3M 5.42
NDF 6M 5.45
CDI 1Y 13.50%
All vs Bradesco 100MM each""",
    
    # Broker shorthand
    "NDF 1Y ptos 250 over casado SAN 25MM",
    
    # FX Forward with dates
    "FWD USDBRL 5.48 settle 15-Mar-2026 fixing 13-Mar-2026 Itau 30MM",
]


def get_sample_quotes() -> list[str]:
    """Get the list of sample quotes for testing."""
    return SAMPLE_QUOTES
