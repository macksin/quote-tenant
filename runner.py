"""
Runner module for executing the extraction pipeline.

Provides a simple interface to run entity extraction on quote messages.
"""

import asyncio
import json
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from pipeline import get_pipeline
from schemas import ExtractionResult, ExtractedEntity, EntityType

# Load environment variables
load_dotenv()


async def run_extraction(
    quote_text: str,
    model: str = "openrouter/google/gemini-2.5-flash",
    session_id: str = "extraction_session",
) -> ExtractionResult:
    """
    Run the entity extraction pipeline on a quote message.
    
    Args:
        quote_text: The broker quote message to extract entities from
        model: The OpenRouter model to use
        session_id: Session ID for tracking
        
    Returns:
        ExtractionResult containing extracted entities and confidence scores
    """
    # Verify API key is set
    if not os.getenv("OPENROUTER_API_KEY"):
        raise ValueError("OPENROUTER_API_KEY environment variable not set")
    
    # Create the pipeline
    pipeline = get_pipeline(model)
    
    # Set up session service
    session_service = InMemorySessionService()
    
    # Create runner
    runner = Runner(
        agent=pipeline,
        app_name="quote_extractor",
        session_service=session_service,
    )
    
    # Create session
    session = await session_service.create_session(
        app_name="quote_extractor",
        user_id="user",
        session_id=session_id,
    )
    
    # Create user message as Content object
    user_message = types.Content(
        role="user",
        parts=[types.Part.from_text(text=quote_text)]
    )
    
    # Run extraction
    result_text = ""
    async for event in runner.run_async(
        user_id="user",
        session_id=session_id,
        new_message=user_message,
    ):
        if hasattr(event, "content") and event.content:
            if hasattr(event.content, "parts"):
                for part in event.content.parts:
                    if hasattr(part, "text"):
                        result_text = part.text
    
    # Parse result into ExtractionResult
    return parse_extraction_result(quote_text, result_text)


def parse_extraction_result(
    original_text: str,
    result_text: str,
) -> ExtractionResult:
    """Parse the raw extraction result into a structured ExtractionResult."""
    
    entities = []
    overall_confidence = 0.5  # Default
    
    try:
        # Try to parse as JSON
        # Look for JSON in the result
        json_start = result_text.find("[")
        json_end = result_text.rfind("]") + 1
        
        if json_start != -1 and json_end > json_start:
            json_str = result_text[json_start:json_end]
            raw_entities = json.loads(json_str)
            
            for raw in raw_entities:
                try:
                    entity = ExtractedEntity(
                        entity_type=EntityType(raw.get("entity_type", "PRODUCT_TYPE")),
                        raw_text=raw.get("raw_text", ""),
                        canonical_value=raw.get("canonical_value"),
                        extraction_confidence=raw.get("extraction_confidence", 0.8),
                    )
                    entities.append(entity)
                except (ValueError, KeyError):
                    continue
            
            # Calculate overall confidence
            if entities:
                overall_confidence = sum(e.extraction_confidence for e in entities) / len(entities)
        
        # Also try to find a validated result with overall_confidence
        if "{" in result_text:
            obj_start = result_text.find("{")
            obj_end = result_text.rfind("}") + 1
            if obj_start != -1 and obj_end > obj_start:
                try:
                    obj = json.loads(result_text[obj_start:obj_end])
                    if "overall_confidence" in obj:
                        overall_confidence = obj["overall_confidence"]
                except json.JSONDecodeError:
                    pass
                    
    except json.JSONDecodeError:
        # If we can't parse JSON, return a basic result
        pass
    
    return ExtractionResult(
        original_text=original_text,
        entities=entities,
        overall_confidence=overall_confidence,
    )


def run_extraction_sync(
    quote_text: str,
    model: str = "openrouter/google/gemini-2.5-flash",
) -> ExtractionResult:
    """Synchronous wrapper for run_extraction."""
    return asyncio.run(run_extraction(quote_text, model))


if __name__ == "__main__":
    from examples.sample_quotes import SAMPLE_QUOTES
    
    print("=" * 60)
    print("Quote Entity Extraction - Multi-Agent Pipeline")
    print("=" * 60)
    
    # Test with first sample quote
    test_quote = SAMPLE_QUOTES[0]
    print(f"\nInput quote: {test_quote}")
    print("-" * 40)
    
    try:
        result = run_extraction_sync(test_quote)
        
        print(f"\nExtracted {result.entity_count} entities:")
        print(f"Overall confidence: {result.overall_confidence:.2f}")
        print(f"Needs review: {result.needs_review}")
        print()
        
        for entity in result.entities:
            print(f"  [{entity.entity_type.value}]")
            print(f"    Raw: {entity.raw_text}")
            print(f"    Canonical: {entity.canonical_value}")
            print(f"    Confidence: {entity.extraction_confidence:.2f}")
            print()
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
