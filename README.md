# quote-tenant

Multi-agent pipeline for extracting structured entities from unstructured LATAM derivatives broker communications using Google ADK.

## Architecture

```mermaid
flowchart TB
    subgraph Input
        MSG[📧 Broker Quote Message]
    end

    subgraph Full Pipeline
        direction TB
        
        SUP[🎯 Supervisor Agent]
        NORM[📝 Normalizer Agent]
        
        subgraph Refinement Loop
            direction TB
            
            subgraph Extraction Pipeline
                DET[🔍 Detector Agent]
                ENR[✨ Enricher Agent]
                VAL[✅ Validator Agent]
            end
            
            CRIT[🔄 Critic Agent]
            REF[🛠️ Refiner Agent]
        end
    end

    subgraph Output
        ENT[📦 Extracted Entities]
    end

    MSG --> SUP
    SUP -->|"routing decision"| NORM
    NORM -->|"normalized text"| DET
    DET -->|"raw entities"| ENR
    ENR -->|"enriched entities"| VAL
    VAL -->|"validated entities"| CRIT
    CRIT -->|"feedback"| REF
    REF -->|"iterate if needed"| DET
    CRIT -->|"approved"| ENT
```

## Agent Responsibilities

| Agent | Role |
|-------|------|
| **Supervisor** | Routes messages based on complexity (simple/complex/update) |
| **Normalizer** | Expands abbreviations and standardizes format |
| **Detector** | Identifies entity spans in text |
| **Enricher** | Adds canonical values and metadata |
| **Validator** | Validates entities against domain rules |
| **Critic** | Evaluates extraction quality |
| **Refiner** | Applies critic feedback to improve results |

## Entity Types

- `PRODUCT_TYPE` — NDF, CDI swap, FX forward
- `CURRENCY_PAIR` — USD/BRL, EUR/USD
- `NOTIONAL` — Trade amount
- `RATE` — Price/spread
- `TENOR` — Duration (1Y, 6M)
- `DATE` — Settlement/fixing dates
- `DIRECTION` — Buy/Sell
- `COUNTERPARTY` — Bank/institution
- `BROKER` — Broker name

## Setup

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Add your OPENROUTER_API_KEY to .env
```

## Usage

```python
from pipeline import get_pipeline
from google.adk.runners import Runner

pipeline = get_pipeline()
runner = Runner(agent=pipeline, app_name="quote-extractor")

# Extract entities from a quote message
result = await runner.run("USD/BRL NDF 1M 5.10 10MM ofr JPM")
```
