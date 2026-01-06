"""
Entity schemas for quote extraction.

Defines Pydantic models for extracted trading entities with confidence scoring.
"""

from enum import Enum
from typing import Optional, Union
from datetime import date
from pydantic import BaseModel, Field, computed_field


class EntityType(str, Enum):
    """Types of entities that can be extracted from broker quotes."""
    
    PRODUCT_TYPE = "PRODUCT_TYPE"  # e.g., NDF, CDI swap, FX forward
    CURRENCY_PAIR = "CURRENCY_PAIR"  # e.g., USD/BRL, EUR/USD
    NOTIONAL = "NOTIONAL"  # Amount being traded
    RATE = "RATE"  # Price, rate, or spread
    TENOR = "TENOR"  # Duration (1Y, 6M, etc.)
    DATE = "DATE"  # Settlement date, fixing date, etc.
    DIRECTION = "DIRECTION"  # Buy/Sell, Bid/Offer
    COUNTERPARTY = "COUNTERPARTY"  # Bank or institution name
    BROKER = "BROKER"  # Broker name or abbreviation


class ExtractedEntity(BaseModel):
    """A single entity extracted from a quote message."""
    
    entity_type: EntityType = Field(
        description="The type of entity extracted"
    )
    raw_text: str = Field(
        description="The original text span from the message"
    )
    canonical_value: Union[str, float, None] = Field(
        default=None,
        description="Normalized/canonical form of the entity value"
    )
    span_start: Optional[int] = Field(
        default=None,
        description="Start character position in original text"
    )
    span_end: Optional[int] = Field(
        default=None,
        description="End character position in original text"
    )
    token_confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence from token probabilities"
    )
    extraction_confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Overall extraction confidence"
    )
    
    @computed_field
    @property
    def needs_review(self) -> bool:
        """Flag if confidence is below threshold."""
        return self.extraction_confidence < 0.65


class ExtractionResult(BaseModel):
    """Result of extracting entities from a quote message."""
    
    original_text: str = Field(
        description="The original input quote message"
    )
    normalized_text: Optional[str] = Field(
        default=None,
        description="Text after normalization/preprocessing"
    )
    entities: list[ExtractedEntity] = Field(
        default_factory=list,
        description="List of extracted entities"
    )
    overall_confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Overall extraction confidence score"
    )
    iteration_count: int = Field(
        default=1,
        description="Number of refinement iterations performed"
    )
    
    @computed_field
    @property
    def needs_review(self) -> bool:
        """Flag if any entity needs human review."""
        return any(e.needs_review for e in self.entities) or self.overall_confidence < 0.65
    
    @computed_field
    @property
    def entity_count(self) -> int:
        """Number of entities extracted."""
        return len(self.entities)


# LATAM-specific extensions for CDI swaps and NDFs
class CDISwapFields(BaseModel):
    """Additional fields for Brazilian CDI swap extractions."""
    
    cdi_index: Optional[str] = None
    ptax_rate: Optional[float] = None
    fixing_source: Optional[str] = None
    settlement_currency: str = "USD"
    day_count: str = "BUS/252"


class NDFFields(BaseModel):
    """Additional fields for NDF extractions."""
    
    fixing_date: Optional[date] = None
    settlement_date: Optional[date] = None
    contracted_rate: Optional[float] = None
    settlement_rate_option: Optional[str] = None
