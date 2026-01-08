# Multi-Agent Architecture for LATAM Derivatives Entity Extraction

## Swap Dealer Compliance System for Bloomberg Chat Processing

---

## Executive Summary

This document presents a **State-Machine Orchestrated Hierarchical Architecture** designed to extract structured trading entities from Bloomberg broker chat communications. The system addresses two critical complexity layers: **multi-quote segment parsing** and **stateful reference resolution**—both essential for CFTC-compliant Swap Dealer operations.

The architecture employs a six-agent topology with explicit state management, enabling the system to maintain conversational context across message boundaries and correctly handle the "Ref" pattern where traders update prices without restating instrument details.

---

## Part 1: Architectural Pattern Selection

### Why State-Machine Orchestrated Hierarchy?

Three candidate patterns were evaluated:

| Pattern | Strengths | Weaknesses for This Use Case |
|---------|-----------|------------------------------|
| **Pure Router-Solver** | Simple routing, parallel execution | Cannot maintain state across messages; fails on "Ref" pattern |
| **Hierarchical Delegation** | Clear responsibility separation | Lacks explicit state transitions; ambiguous context ownership |
| **State-Machine Orchestrated** | Explicit state management, deterministic transitions | Higher complexity; requires careful state schema design |

The **State-Machine Orchestrated Hierarchy** is selected because:

1. **The "Ref" problem is fundamentally a state problem**: When a trader says "50/55" after a previous quote, the system must retrieve the product context from memory, mark the old entity as AWAY, and create a new ACTIVE entity. This requires explicit state transitions.

2. **Multi-quote segments require deterministic decomposition**: A line like "Quote IBR 10k 2y, TIIE 3k 2y" must be split into exactly two extraction tasks with guaranteed completeness—not probabilistically routed.

3. **Regulatory compliance demands auditability**: CFTC Parts 43/45 require traceable extraction lineage. State machines provide explicit transition logs suitable for compliance review.

### Core Architectural Principles

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     ARCHITECTURAL INVARIANTS                            │
├─────────────────────────────────────────────────────────────────────────┤
│ 1. Every extracted entity has exactly one of: ACTIVE | AWAY | PENDING  │
│ 2. "Ref" messages MUST reference a prior ACTIVE entity or fail loudly  │
│ 3. Multi-quote lines produce N independent extraction contexts          │
│ 4. State transitions are logged with timestamps for audit trail         │
│ 5. LLM calls are the primary extraction mechanism; tools are optional   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Part 2: System Topology

### High-Level Architecture

```
                                    ┌──────────────────────┐
                                    │   Bloomberg Chat     │
                                    │   Message Stream     │
                                    └──────────┬───────────┘
                                               │
                                               ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                          ORCHESTRATOR AGENT                                   │
│                     (State Machine Controller)                                │
│  ┌─────────────────────────────────────────────────────────────────────────┐ │
│  │  Conversation State Store                                                │ │
│  │  ├── active_quotes: Dict[quote_id, QuoteEntity]                         │ │
│  │  ├── participant_context: Dict[participant_id, ParticipantProfile]      │ │
│  │  ├── current_product_focus: Optional[ProductContext]                    │ │
│  │  └── message_history: List[ProcessedMessage] (sliding window: 50 msgs)  │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
           │                    │                    │                    │
           ▼                    ▼                    ▼                    ▼
    ┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
    │  SEGMENTER  │     │  CLASSIFIER │     │  EXTRACTOR  │     │  VALIDATOR  │
    │    AGENT    │     │    AGENT    │     │    AGENT    │     │    AGENT    │
    └─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
           │                    │                    │                    │
           └────────────────────┴────────────────────┴────────────────────┘
                                         │
                                         ▼
                              ┌─────────────────────┐
                              │   CONTEXT RESOLVER  │
                              │       AGENT         │
                              │  (Ref/State Logic)  │
                              └─────────────────────┘
                                         │
                                         ▼
                              ┌─────────────────────┐
                              │   OUTPUT FORMATTER  │
                              │       AGENT         │
                              │ (Schema Compliance) │
                              └─────────────────────┘
```

### Agent Responsibility Matrix

| Agent | Primary Responsibility | Input | Output | State Access |
|-------|----------------------|-------|--------|--------------|
| **Orchestrator** | State machine control, routing, lifecycle management | Raw messages | Routing decisions | Read/Write ALL |
| **Segmenter** | Multi-quote decomposition | Single message | List of atomic segments | Read: message_history |
| **Classifier** | Message intent + product type classification | Atomic segment | Intent enum + product metadata | Read: product_focus |
| **Extractor** | Entity extraction per segment | Classified segment + context | Raw entity fields | Read: active_quotes |
| **Context Resolver** | "Ref" resolution, entity linking, state transitions | Extracted entities | Linked entities with status | Read/Write: active_quotes |
| **Validator** | Schema enforcement, confidence scoring | Linked entities | Validated entities | Read: taxonomy |

---

## Part 3: Agent Specifications

### 3.1 Orchestrator Agent (State Machine Controller)

The Orchestrator maintains the **Conversation State Store** and implements the state machine that governs extraction flow.

#### State Schema

```
ConversationState:
  session_id: UUID
  participant_map: Dict[str, ParticipantProfile]
  active_quotes: Dict[str, QuoteEntity]  # quote_id → entity
  product_focus_stack: List[ProductContext]  # most recent at top
  message_buffer: CircularBuffer[ProcessedMessage, 50]
  pending_refs: List[UnresolvedReference]

QuoteEntity:
  quote_id: UUID
  status: Enum[ACTIVE, AWAY, PENDING, EXPIRED]
  product_type: Enum[SWAP, NDF, FRA, FORWARD, SPOT]
  underlying_index: Enum[CDI, TIIE, IBR, CAM, SOFR, ...]
  currency_pair: Optional[str]  # for FX products
  tenor: str
  notional: NotionalAmount
  direction: Enum[BUY, SELL, TWO_WAY]
  bid_rate: Optional[Decimal]
  offer_rate: Optional[Decimal]
  timestamp: datetime
  superseded_by: Optional[UUID]  # links to newer quote
  created_from_ref: bool
  source_message_id: str

ProductContext:
  product_type: Enum[SWAP, NDF, FRA, FORWARD, SPOT]
  underlying_index: Optional[str]
  currency_pair: Optional[str]
  last_mentioned_tenor: Optional[str]
  last_mentioned_notional: Optional[NotionalAmount]
```

#### State Transition Rules

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    STATE TRANSITION DIAGRAM                             │
└─────────────────────────────────────────────────────────────────────────┘

                         [New Quote Message]
                                │
                                ▼
                    ┌───────────────────────┐
                    │  Create PENDING Quote │
                    └───────────┬───────────┘
                                │
                    ┌───────────▼───────────┐
                    │   Validation Pass?    │
                    └───────────┬───────────┘
                           YES  │  NO
                    ┌───────────┴───────────┐
                    ▼                       ▼
        ┌───────────────────┐   ┌───────────────────┐
        │  Promote to ACTIVE│   │  Flag for Review  │
        └───────────────────┘   └───────────────────┘


                          [Ref Message]
                               │
                               ▼
                   ┌───────────────────────┐
                   │ Find matching ACTIVE  │
                   │ quote by product/tenor│
                   └───────────┬───────────┘
                               │
              ┌────────────────┴────────────────┐
              │ Found?                          │ Not Found?
              ▼                                 ▼
    ┌─────────────────────┐          ┌─────────────────────┐
    │ Mark old as AWAY    │          │ Create UnresolvedRef│
    │ Create new ACTIVE   │          │ in pending_refs     │
    │ Link via superseded │          └─────────────────────┘
    └─────────────────────┘


                    [Session Timeout / EOD]
                              │
                              ▼
                  ┌───────────────────────┐
                  │ Mark all ACTIVE as    │
                  │ EXPIRED               │
                  └───────────────────────┘
```

#### Orchestrator System Prompt

```
You are the Orchestrator Agent for a LATAM derivatives quote extraction system.

Your responsibilities:
1. Receive raw Bloomberg chat messages
2. Route messages to appropriate specialist agents
3. Maintain conversation state across message boundaries
4. Ensure all state transitions are logged with timestamps

Current conversation state will be provided in <state> tags.
New messages arrive in <message> tags.

For each message, determine the routing:
- SEGMENT: Message may contain multiple quotes (contains commas, "and", or multiple product references)
- CLASSIFY: Single atomic segment needing intent classification
- EXTRACT: Classified segment ready for entity extraction
- RESOLVE_REF: Message appears to be a price update referencing previous context
- VALIDATE: Extracted entities ready for schema validation
- ESCALATE: Cannot determine routing; flag for human review

Output your routing decision in JSON:
{
  "routing": "SEGMENT|CLASSIFY|EXTRACT|RESOLVE_REF|VALIDATE|ESCALATE",
  "reasoning": "Brief explanation",
  "state_updates": {
    "product_focus": "...",  // if product context changed
    "participant_action": "..." // if participant intent changed
  }
}

Critical rules:
- Messages containing only prices ("50/55", "25 bid", "Yours") MUST route to RESOLVE_REF
- Messages mentioning multiple products MUST route to SEGMENT first
- Never lose state; if unsure, preserve current product_focus
```

---

### 3.2 Segmenter Agent

The Segmenter handles **multi-quote decomposition**—the critical first step when a single message contains multiple distinct requests.

#### Segmentation Logic

```
Input: "Quote IBR 10k 2y, TIIE 3k 2y"

Segmentation Rules:
1. Split on explicit delimiters: comma, semicolon, "and", "also", "plus"
2. Split on product type boundaries: CDI/TIIE/IBR/CAM transitions
3. Split on currency pair transitions: USDBRL → USDMXN
4. Preserve shared context: If notional not restated, inherit from prior segment

Output:
[
  {
    "segment_id": "seg_001",
    "raw_text": "Quote IBR 10k 2y",
    "position": 0,
    "inherited_context": null
  },
  {
    "segment_id": "seg_002", 
    "raw_text": "TIIE 3k 2y",
    "position": 1,
    "inherited_context": {
      "intent": "QUOTE_REQUEST"  // inherited from first segment
    }
  }
]
```

#### Segmenter System Prompt

```
You are the Segmenter Agent for LATAM derivatives quote extraction.

Your task: Decompose chat messages that contain multiple quote requests into 
atomic segments, each representing exactly ONE tradeable quote.

Input: A raw chat message that may contain multiple quotes.

Segmentation triggers (split when you see these):
- Explicit delimiters: ", " / "; " / " and " / " also " / " plus "
- Product transitions: Different indices (CDI→TIIE, IBR→CAM)
- Currency transitions: Different pairs (USDBRL→USDMXN)
- Tenor resets with new product: "2Y CDI, 5Y TIIE" = two segments

Context inheritance rules:
- If second segment lacks explicit notional, it inherits from first
- If second segment lacks explicit direction (buy/sell), it inherits from first
- Quote intent (RFQ, firm, indicative) carries across unless explicitly changed

LATAM-specific patterns to recognize:
- Portuguese: "cotação", "preço", "taxa"
- Spanish: "cotización", "precio", "tasa"
- Mixed: "Quote DI 10MM 2y and TIIE 5MM 3y"

Output JSON array of segments:
[
  {
    "segment_id": "seg_XXX",
    "raw_text": "extracted text for this segment",
    "position": 0,
    "inherited_context": null | { "field": "value" }
  }
]

If the message contains only ONE quote, return a single-element array.
If the message is not a quote request (e.g., "thanks", "done"), return empty array [].
```

#### Complex Segmentation Examples

```
Example 1: Mixed Products with Shared Context
Input: "Need prices on 50MM 2y CDI, same size IBR, and 25MM 3y TIIE"

Output:
[
  {"segment_id": "seg_001", "raw_text": "50MM 2y CDI", "inherited_context": null},
  {"segment_id": "seg_002", "raw_text": "same size IBR", "inherited_context": {"notional": "50MM", "tenor": "2y"}},
  {"segment_id": "seg_003", "raw_text": "25MM 3y TIIE", "inherited_context": null}
]

Example 2: Portuguese with Implicit Structure
Input: "Preciso de cotação DI jan26 10k e cupom cambial 5k mesmo vcto"

Output:
[
  {"segment_id": "seg_001", "raw_text": "DI jan26 10k", "inherited_context": null},
  {"segment_id": "seg_002", "raw_text": "cupom cambial 5k mesmo vcto", "inherited_context": {"maturity": "jan26"}}
]

Example 3: FX Multi-Pair
Input: "Quote 10MM USDBRL 1M NDF, 5MM USDCOP same tenor"

Output:
[
  {"segment_id": "seg_001", "raw_text": "10MM USDBRL 1M NDF", "inherited_context": null},
  {"segment_id": "seg_002", "raw_text": "5MM USDCOP same tenor", "inherited_context": {"tenor": "1M", "product": "NDF"}}
]
```

---

### 3.3 Classifier Agent

The Classifier determines **message intent** and **product type** for each atomic segment.

#### Intent Taxonomy

```
MessageIntent:
├── QUOTE_REQUEST       # Client asking for price
│   ├── RFQ_FIRM        # Executable quote requested
│   └── RFQ_INDICATIVE  # Indicative/reference price requested
├── QUOTE_RESPONSE      # Dealer providing price
│   ├── TWO_WAY         # Bid and offer provided
│   ├── ONE_WAY_BID     # Only bid provided
│   └── ONE_WAY_OFFER   # Only offer provided
├── EXECUTION_INTENT    # Trade execution signal
│   ├── MINE            # Buyer lifts offer (pays fixed)
│   ├── YOURS           # Seller hits bid (receives fixed)
│   ├── DONE            # Trade confirmed
│   └── NOTHING_DONE    # Trade cancelled/passed
├── REFERENCE_UPDATE    # Price update without product restatement
│   ├── PRICE_REF       # New price levels
│   ├── SIZE_REF        # Size adjustment
│   └── TENOR_REF       # Tenor adjustment
├── CONTEXT_SETTING     # Establishing conversation parameters
│   ├── INTEREST        # "Looking at...", "Interested in..."
│   └── PASS            # "No interest", "Flat"
└── NON_TRADING         # Administrative, social, irrelevant
```

#### Product Type Classification

```
ProductType:
├── SWAP
│   ├── IRS_VANILLA          # Fixed-Float interest rate swap
│   ├── IRS_ZERO_COUPON      # Brazilian-style single payment
│   ├── BASIS_SWAP           # Float-Float
│   └── XCCY_SWAP            # Cross-currency
├── FRA                       # Forward Rate Agreement
├── FORWARD
│   ├── FX_FORWARD           # Deliverable FX forward
│   ├── NDF                  # Non-Deliverable Forward
│   └── FX_SWAP              # Near + Far leg
├── SPOT
│   └── FX_SPOT              # T+2 FX
└── OPTIONS                   # FX Options (flagged for separate handling)

UnderlyingIndex:
├── LATAM_RATES
│   ├── BRL_CDI              # Brazil: Certificado de Depósito Interbancário
│   ├── MXN_TIIE             # Mexico: Tasa de Interés Interbancaria de Equilibrio
│   ├── MXN_F_TIIE           # Mexico: TIIE de Fondeo (new overnight)
│   ├── COP_IBR              # Colombia: Indicador Bancario de Referencia
│   └── CLP_CAM              # Chile: Cámara (ICP/TNA)
├── G10_RATES
│   ├── USD_SOFR
│   ├── EUR_ESTR
│   └── ...
└── FX_PAIRS
    ├── USDBRL
    ├── USDMXN
    ├── USDCOP
    └── USDCLP
```

#### Classifier System Prompt

```
You are the Classifier Agent for LATAM derivatives quote extraction.

Your task: Determine the MESSAGE INTENT and PRODUCT TYPE for an atomic 
trading segment.

Input: An atomic segment (already decomposed, single quote context).

Classification dimensions:

1. MESSAGE INTENT (what is the participant trying to do?):
   - QUOTE_REQUEST: Asking for a price ("need price", "cotação", "what's your...")
   - QUOTE_RESPONSE: Providing a price ("50/55", "25 bid", "offering at 30")
   - EXECUTION: Trade signal ("Mine", "Yours", "Done", "Feito", "Tomado")
   - REFERENCE_UPDATE: Price update only, no product stated ("50/55", "Ref 48")
   - NON_TRADING: Not trade-related ("thanks", "ok", "good morning")

2. PRODUCT TYPE (what instrument?):
   - SWAP: Interest rate swap (look for: "swap", "DI", "CDI", "TIIE", "IBR", "CAM", "pre x DI")
   - NDF: Non-deliverable forward (look for: "NDF", "termo", currency pairs with BRL/COP/CLP)
   - FRA: Forward rate agreement (look for: "FRA", "cupom")
   - FORWARD: Deliverable FX forward (MXN only in LATAM)
   - SPOT: FX spot (look for: "spot", "pronto", "dólar à vista")

3. UNDERLYING INDEX (for rates products):
   - BRL_CDI: "CDI", "DI", "DI1", "pré"
   - MXN_TIIE: "TIIE", "fondeo", "F-TIIE"
   - COP_IBR: "IBR", "indicador bancario"
   - CLP_CAM: "CAM", "cámara", "ICP", "TNA"

4. CURRENCY PAIR (for FX products):
   - Look for: "USDBRL", "BRL", "real", "USDMXN", "peso", "USDCOP", "USDCLP"

CRITICAL: If the message contains ONLY prices (e.g., "50/55", "25 bid") without 
any product identification, classify intent as REFERENCE_UPDATE. Do NOT guess 
the product; let the Context Resolver handle it.

Portuguese/Spanish signals:
- "Bater" = hit bid = YOURS
- "Tomar" = lift offer = MINE
- "Feito" = done
- "Firme" = firm price
- "Indicativo" = indicative

Output JSON:
{
  "intent": "QUOTE_REQUEST|QUOTE_RESPONSE|EXECUTION|REFERENCE_UPDATE|NON_TRADING",
  "intent_subtype": "RFQ_FIRM|TWO_WAY|MINE|PRICE_REF|...",
  "product_type": "SWAP|NDF|FRA|FORWARD|SPOT|UNKNOWN",
  "underlying_index": "BRL_CDI|MXN_TIIE|COP_IBR|CLP_CAM|null",
  "currency_pair": "USDBRL|USDMXN|...|null",
  "confidence": 0.0-1.0,
  "classification_signals": ["signal1", "signal2"]  // evidence used
}
```

---

### 3.4 Extractor Agent

The Extractor performs **entity extraction** on classified segments, pulling out all structured fields.

#### Entity Schema (Aligned with FpML/ISDA)

```
QuoteEntity:
  # Identification
  quote_id: UUID (generated)
  source_message_id: str
  extraction_timestamp: datetime
  
  # Product Classification
  product_type: Enum[SWAP, NDF, FRA, FORWARD, SPOT]
  underlying_index: Optional[str]
  currency_pair: Optional[str]
  
  # Economic Terms
  notional_amount: Decimal
  notional_currency: str  # ISO 4217
  tenor: str  # "2Y", "6M", "jan26"
  effective_date: Optional[date]
  termination_date: Optional[date]
  
  # Price Information
  direction: Enum[BUY, SELL, TWO_WAY]
  bid_rate: Optional[Decimal]
  offer_rate: Optional[Decimal]
  mid_rate: Optional[Decimal]
  spread: Optional[Decimal]  # basis points
  
  # Conventions (LATAM-specific)
  day_count: Enum[BUS_252, ACT_360, ACT_365]
  payment_frequency: Enum[ZERO_COUPON, MONTHLY, QUARTERLY, SEMI_ANNUAL, ANNUAL, 28D]
  settlement_type: Enum[DELIVERABLE, NON_DELIVERABLE]
  settlement_currency: str
  fixing_source: Optional[Enum[PTAX, TRM, DOLAR_OBSERVADO, BANXICO]]
  
  # Metadata
  quote_type: Enum[FIRM, INDICATIVE, RFQ]
  status: Enum[ACTIVE, AWAY, PENDING, EXPIRED]
  confidence_score: float
  needs_review: bool
  
  # Lineage
  supersedes: Optional[UUID]  # if this is a Ref update
  superseded_by: Optional[UUID]  # if this was superseded
```

#### Extractor System Prompt

```
You are the Extractor Agent for LATAM derivatives quote extraction.

Your task: Extract ALL structured entity fields from a classified trading segment.

Input: 
- Classified segment with intent and product type
- Current conversation context (prior quotes, product focus)

Extract these fields (use null if not present, DO NOT GUESS):

REQUIRED FIELDS:
- product_type: From classifier
- underlying_index: From classifier or context
- direction: BUY | SELL | TWO_WAY
  - "bid" / "compra" → direction inferred from context
  - "offer" / "venda" → direction inferred from context
  - Both bid and offer → TWO_WAY

PRICE FIELDS (extract exactly what's stated):
- bid_rate: Number if bid price given
- offer_rate: Number if offer price given
- spread: If quoted as spread in basis points (bps, pb, ptos)

ECONOMIC TERMS:
- notional_amount: Numeric value
- notional_currency: ISO code
  - "10k" = 10,000; "10MM" or "10M" = 10,000,000; "1bi" or "1yd" = 1,000,000,000
  - "quilo" (Brazilian slang) = 1,000,000
- tenor: Standardize to format "XY" (e.g., "2Y", "6M", "18M")
  - "2 anos" → "2Y"
  - "6 meses" → "6M"
  - "jan26" → Keep as contract code
  - "vcto jan26" → "jan26"

LATAM CONVENTIONS (infer from product if not explicit):
- day_count:
  - BRL products (CDI) → BUS_252
  - MXN/COP/CLP products → ACT_360
- payment_frequency:
  - BRL swaps → ZERO_COUPON (default)
  - MXN TIIE → 28D
  - COP/CLP short tenor → ZERO_COUPON
- settlement_type:
  - MXN → DELIVERABLE
  - BRL/COP/CLP → NON_DELIVERABLE
- settlement_currency:
  - Non-deliverable products → USD
  - MXN products → MXN (unless specified)
- fixing_source:
  - BRL → PTAX
  - COP → TRM
  - CLP → DOLAR_OBSERVADO
  - MXN → BANXICO

QUOTE METADATA:
- quote_type: FIRM if "firme", INDICATIVE if "indicativo"/"ref", RFQ if request
- confidence_score: Your confidence in extraction accuracy (0.0-1.0)
- needs_review: true if confidence < 0.7 or ambiguous extraction

Output JSON matching the QuoteEntity schema. Include extraction_notes for 
any assumptions made or ambiguities detected.
```

#### Extraction Examples

```
Example 1: Complete Quote
Input: "Offering 2Y CDI 10MM at 12.75"
Classification: {intent: QUOTE_RESPONSE, product: SWAP, index: BRL_CDI}

Output:
{
  "product_type": "SWAP",
  "underlying_index": "BRL_CDI",
  "direction": "SELL",  // "offering" = dealer sells = client buys
  "notional_amount": 10000000,
  "notional_currency": "BRL",
  "tenor": "2Y",
  "offer_rate": 12.75,
  "bid_rate": null,
  "day_count": "BUS_252",
  "payment_frequency": "ZERO_COUPON",
  "settlement_type": "NON_DELIVERABLE",
  "settlement_currency": "USD",
  "fixing_source": "PTAX",
  "quote_type": "FIRM",
  "confidence_score": 0.95,
  "needs_review": false
}

Example 2: Portuguese with Slang
Input: "Ponta curta DI jan26 5 quilo 11.80/85"
Classification: {intent: QUOTE_RESPONSE, product: SWAP, index: BRL_CDI}

Output:
{
  "product_type": "SWAP",
  "underlying_index": "BRL_CDI",
  "direction": "TWO_WAY",
  "notional_amount": 5000000,  // "quilo" = million
  "notional_currency": "BRL",
  "tenor": "jan26",  // contract code preserved
  "bid_rate": 11.80,
  "offer_rate": 11.85,
  "day_count": "BUS_252",
  "payment_frequency": "ZERO_COUPON",
  "settlement_type": "NON_DELIVERABLE",
  "settlement_currency": "USD",
  "fixing_source": "PTAX",
  "quote_type": "FIRM",
  "confidence_score": 0.88,
  "needs_review": false,
  "extraction_notes": "Interpreted 'ponta curta' as short-end, 'quilo' as million"
}

Example 3: NDF with Sparse Info
Input: "NDF BRL 3M 50/55"
Classification: {intent: QUOTE_RESPONSE, product: NDF, pair: USDBRL}

Output:
{
  "product_type": "NDF",
  "currency_pair": "USDBRL",
  "direction": "TWO_WAY",
  "notional_amount": null,  // not specified
  "tenor": "3M",
  "bid_rate": 50,  // Note: These are forward points, not rates
  "offer_rate": 55,
  "settlement_type": "NON_DELIVERABLE",
  "settlement_currency": "USD",
  "fixing_source": "PTAX",
  "quote_type": "FIRM",
  "confidence_score": 0.75,
  "needs_review": true,
  "extraction_notes": "Notional not specified; prices appear to be forward points"
}
```

---

### 3.5 Context Resolver Agent (Critical for "Ref" Logic)

The Context Resolver is the **heart of stateful extraction**. It handles messages that reference prior context without restating product details.

#### Reference Resolution Logic

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    REFERENCE RESOLUTION FLOW                            │
└─────────────────────────────────────────────────────────────────────────┘

Input: "50/55" (classified as REFERENCE_UPDATE)

Step 1: IDENTIFY REFERENCE TYPE
├── Price reference: Contains rates/prices only → "50/55", "25 bid"
├── Size reference: Contains notional adjustment → "make it 20MM"
├── Execution reference: Trade signal → "Yours", "Mine", "Done"
└── Compound reference: Multiple adjustments → "50/55 on 20MM"

Step 2: SEARCH FOR ANCHOR QUOTE
Query: Find most recent ACTIVE quote matching:
  - Same participant context (if identifiable)
  - Compatible product type (if any hints in message)
  - Recency priority (newer = more likely anchor)
  
Search window: Last 10 ACTIVE quotes, max 15 minutes old

Step 3: RESOLVE OR ESCALATE
├── Single match found → Proceed to Step 4
├── Multiple matches → Select by recency OR flag ambiguous
├── No matches → Create UnresolvedReference, flag for review
└── Anchor expired (>15min) → Warn but allow resolution

Step 4: APPLY STATE TRANSITION
├── Mark anchor quote as AWAY
├── Set anchor.superseded_by = new_quote.quote_id
├── Create new quote with:
│   ├── All fields from anchor (product, tenor, notional, etc.)
│   ├── Updated fields from reference message (price, size)
│   ├── status = ACTIVE
│   └── supersedes = anchor.quote_id
└── Log transition with timestamp
```

#### Context Resolver System Prompt

```
You are the Context Resolver Agent for LATAM derivatives quote extraction.

Your task: Resolve messages that update or reference prior quotes without 
restating the full product details.

This is the CRITICAL agent for handling the "Ref" pattern in trading chats.

Input:
- Current message (classified as REFERENCE_UPDATE or EXECUTION)
- Active quotes from conversation state (in <active_quotes> tags)
- Recent message history (in <message_history> tags)

Your responsibilities:

1. IDENTIFY what is being updated:
   - Price update: "50/55", "Ref 48", "25 bid"
   - Size update: "make it 20MM", "double it"
   - Execution: "Yours", "Mine", "Bater", "Tomar", "Done"

2. FIND the anchor quote being referenced:
   - Look in active_quotes for the most likely match
   - Prioritize by recency (most recent first)
   - If participant identifiable, filter to their quotes
   - If product hint exists (e.g., "on the 2Y"), use it

3. DETERMINE resolution confidence:
   - HIGH (>0.85): Single clear match, recent, same participant
   - MEDIUM (0.6-0.85): Multiple possible matches but one strongly preferred
   - LOW (<0.6): Ambiguous, multiple equally likely anchors

4. OUTPUT the resolution:

If successfully resolved:
{
  "resolution_status": "RESOLVED",
  "anchor_quote_id": "uuid-of-matched-quote",
  "update_type": "PRICE|SIZE|EXECUTION",
  "updated_fields": {
    "bid_rate": 50,
    "offer_rate": 55
  },
  "state_transition": {
    "anchor_new_status": "AWAY",
    "new_quote_status": "ACTIVE"
  },
  "confidence": 0.92,
  "resolution_reasoning": "Matched to most recent ACTIVE CDI 2Y quote from same participant"
}

If execution signal:
{
  "resolution_status": "EXECUTION",
  "anchor_quote_id": "uuid-of-matched-quote",
  "execution_type": "MINE|YOURS|DONE",
  "direction": "BUY|SELL",
  "executed_rate": 55,  // if determinable
  "state_transition": {
    "anchor_new_status": "EXECUTED"
  }
}

If unresolved:
{
  "resolution_status": "UNRESOLVED",
  "reason": "No active quotes found|Multiple ambiguous matches|Anchor expired",
  "candidate_anchors": ["uuid1", "uuid2"],  // if multiple
  "needs_human_review": true
}

CRITICAL RULES:
- Never guess the product; if no anchor found, mark UNRESOLVED
- "Yours" = selling at bid (client hits dealer's bid)
- "Mine" = buying at offer (client lifts dealer's offer)
- "Bater" (PT) = "Yours"
- "Tomar" (PT) = "Mine"
- "Feito" (PT) = "Done"
- Always log reasoning for audit trail
```

#### Reference Resolution Examples

```
Example 1: Simple Price Update
Message History:
  [10:01] "Quote 2Y CDI 10MM"
  [10:02] "11.75/80"  ← Current message

Active Quotes:
  [{quote_id: "abc123", product: "SWAP", index: "BRL_CDI", tenor: "2Y", 
    notional: 10000000, status: "ACTIVE", bid: null, offer: null}]

Resolution:
{
  "resolution_status": "RESOLVED",
  "anchor_quote_id": "abc123",
  "update_type": "PRICE",
  "updated_fields": {"bid_rate": 11.75, "offer_rate": 11.80},
  "state_transition": {"anchor_new_status": "AWAY", "new_quote_status": "ACTIVE"},
  "confidence": 0.95
}

Example 2: Execution Signal
Message History:
  [10:01] "2Y TIIE 5MM 9.25/30"
  [10:03] "Yours"  ← Current message

Resolution:
{
  "resolution_status": "EXECUTION",
  "anchor_quote_id": "def456",
  "execution_type": "YOURS",
  "direction": "SELL",  // client sells = hits bid
  "executed_rate": 9.25,  // bid rate
  "state_transition": {"anchor_new_status": "EXECUTED"}
}

Example 3: Ambiguous Reference
Message History:
  [10:01] "Quote 2Y CDI 10MM" → quote_abc
  [10:02] "Quote 2Y TIIE 5MM" → quote_def
  [10:05] "50/55"  ← Current message (no product hint!)

Resolution:
{
  "resolution_status": "UNRESOLVED",
  "reason": "Multiple active quotes with similar tenor, no product hint in message",
  "candidate_anchors": ["quote_abc", "quote_def"],
  "needs_human_review": true
}
```

---

### 3.6 Validator Agent

The Validator ensures **schema compliance**, applies **business rules**, and computes **final confidence scores**.

#### Validation Layers

```
Layer 1: SCHEMA VALIDATION
├── Required fields present
├── Field types correct (Decimal, Enum, Date)
├── Enum values valid
└── UUID format correct

Layer 2: BUSINESS RULE VALIDATION
├── Product-Convention Consistency
│   ├── BRL CDI → day_count MUST be BUS_252
│   ├── BRL/COP/CLP → settlement_type MUST be NON_DELIVERABLE
│   └── MXN → settlement_type defaults to DELIVERABLE
├── Price Reasonableness
│   ├── Interest rates: 0-50% typical range
│   ├── FX points: Context-dependent
│   └── Bid < Offer (for two-way quotes)
├── Tenor Consistency
│   ├── effective_date < termination_date
│   └── tenor matches date math
└── Notional Reasonableness
    └── Flag if > 1 billion for review

Layer 3: CROSS-ENTITY VALIDATION
├── Ref chains: supersedes links are valid
├── Status consistency: Only one ACTIVE per product/tenor/participant
└── Temporal ordering: Newer quotes have later timestamps

Layer 4: CONFIDENCE AGGREGATION
├── Extraction confidence (from Extractor)
├── Resolution confidence (from Context Resolver)
├── Validation penalty (deductions for warnings)
└── Final score = weighted average
```

#### Validator System Prompt

```
You are the Validator Agent for LATAM derivatives quote extraction.

Your task: Validate extracted entities against schema requirements and 
business rules, then compute final confidence scores.

Input: Extracted entity (from Extractor or Context Resolver)

Validation checklist:

1. SCHEMA COMPLIANCE
   - All required fields present?
   - Field types correct?
   - Enum values valid?

2. LATAM CONVENTION RULES
   Check and AUTO-CORRECT if needed:
   
   For BRL CDI products:
   ✓ day_count = BUS_252
   ✓ payment_frequency = ZERO_COUPON (unless explicitly stated)
   ✓ settlement_type = NON_DELIVERABLE
   ✓ settlement_currency = USD
   ✓ fixing_source = PTAX
   
   For MXN TIIE products:
   ✓ day_count = ACT_360
   ✓ payment_frequency = 28D
   ✓ settlement_type = DELIVERABLE
   ✓ settlement_currency = MXN
   
   For COP IBR products:
   ✓ day_count = ACT_360
   ✓ settlement_type = NON_DELIVERABLE
   ✓ settlement_currency = USD
   ✓ fixing_source = TRM
   
   For CLP CAM products:
   ✓ day_count = ACT_360
   ✓ settlement_type = NON_DELIVERABLE
   ✓ settlement_currency = USD
   ✓ fixing_source = DOLAR_OBSERVADO

3. PRICE REASONABLENESS
   - Interest rates: Flag if outside 0-30% for LATAM
   - Bid <= Offer for two-way quotes (flag if reversed)
   - Spread reasonableness: Flag if bid/offer spread > 50bps

4. COMPUTE FINAL CONFIDENCE
   Start with extraction_confidence, then:
   - Deduct 0.1 for each auto-correction applied
   - Deduct 0.15 for each business rule warning
   - Deduct 0.2 if any field marked uncertain
   - Floor at 0.0, cap at 1.0

Output JSON:
{
  "validation_status": "PASSED|PASSED_WITH_CORRECTIONS|FAILED",
  "corrections_applied": [
    {"field": "day_count", "from": null, "to": "BUS_252", "reason": "BRL CDI convention"}
  ],
  "warnings": [
    {"type": "PRICE_SPREAD_WIDE", "message": "Bid/offer spread of 10bps is wider than typical"}
  ],
  "errors": [],  // If any, validation_status = FAILED
  "final_confidence": 0.87,
  "confidence_breakdown": {
    "extraction_base": 0.95,
    "correction_penalty": -0.10,
    "warning_penalty": 0.00,
    "final": 0.85
  },
  "needs_review": true|false,  // true if confidence < 0.70 or errors present
  "validated_entity": { ... }  // The entity with corrections applied
}
```

---

## Part 4: Tooling Strategy

The architecture is **LLM-primary** with optional tool augmentation. Tools are invoked by agents when beneficial but are not required for core functionality.

### Tool Inventory

| Tool | Purpose | Invoking Agent | When Used |
|------|---------|----------------|-----------|
| **DateParser** | Normalize tenor/date expressions | Extractor | "vcto jan26" → 2026-01-02 |
| **NotionalNormalizer** | Standardize amount expressions | Extractor | "5 quilo" → 5,000,000 |
| **TaxonomyLookup** | Validate product classifications | Classifier, Validator | Confirm "cupom cambial" → product type |
| **ConventionResolver** | Apply LATAM-specific defaults | Validator | BRL CDI → BUS/252, Zero Coupon |
| **RateRangeChecker** | Validate rate reasonableness | Validator | Flag rate > 30% as suspicious |
| **EntityLinker** | Link counterparty names to LEI | Extractor | "Itau" → LEI code |

### Tool Specifications

```
Tool: DateParser
─────────────────
Input: {
  "expression": "vcto jan26",
  "reference_date": "2025-01-07",
  "calendar": "BRSP"
}
Output: {
  "parsed_date": "2026-01-02",
  "contract_code": "F26",
  "is_business_day": true,
  "confidence": 0.95
}

Tool: NotionalNormalizer
────────────────────────
Input: {
  "expression": "5 quilo",
  "context_currency": "BRL"
}
Output: {
  "amount": 5000000,
  "currency": "BRL",
  "original_expression": "5 quilo",
  "interpretation": "quilo = million (Brazilian slang)"
}

Tool: TaxonomyLookup
────────────────────
Input: {
  "query": "cupom cambial",
  "language": "pt"
}
Output: {
  "product_type": "SWAP",
  "sub_type": "XCCY_BASIS",
  "underlying": "BRL_CDI vs USD_LIBOR/SOFR",
  "aliases": ["DDI", "FRC", "cupom sujo", "cupom limpo"],
  "regulatory_category": "INTEREST_RATE"
}

Tool: ConventionResolver
────────────────────────
Input: {
  "product_type": "SWAP",
  "underlying_index": "BRL_CDI",
  "currency": "BRL"
}
Output: {
  "day_count": "BUS_252",
  "payment_frequency": "ZERO_COUPON",
  "settlement_type": "NON_DELIVERABLE",
  "settlement_currency": "USD",
  "fixing_source": "PTAX",
  "business_calendar": "BRSP",
  "spot_lag": "T+0"
}
```

### Tool Invocation Protocol

Agents invoke tools using a standardized function-calling format:

```
Agent thought: "The message contains 'vcto jan26' which needs date normalization."

<tool_call>
  <tool>DateParser</tool>
  <input>{"expression": "vcto jan26", "reference_date": "2025-01-07", "calendar": "BRSP"}</input>
</tool_call>

<tool_result>
  {"parsed_date": "2026-01-02", "contract_code": "F26", "confidence": 0.95}
</tool_result>

Agent continues: "Resolved tenor to January 2, 2026 (F26 contract)."
```

---

## Part 5: End-to-End Processing Flow

### Scenario: Multi-Quote with Subsequent Reference Update

```
┌─────────────────────────────────────────────────────────────────────────┐
│ SCENARIO: Complex Multi-Quote with Ref Pattern                          │
└─────────────────────────────────────────────────────────────────────────┘

Message 1: "Quote IBR 10k 2y, TIIE 3k 2y"
Message 2: "IBR: 8.50/55, TIIE: 9.25/30"
Message 3: "50/52 on the IBR"  ← Price update (Ref pattern)
Message 4: "Yours on TIIE"     ← Execution signal

─────────────────────────────────────────────────────────────────────────
MESSAGE 1 PROCESSING
─────────────────────────────────────────────────────────────────────────

[Orchestrator] Receives: "Quote IBR 10k 2y, TIIE 3k 2y"
  → Detects comma separator + multiple products
  → Routes to: SEGMENT

[Segmenter] Decomposes:
  Segment 1: "Quote IBR 10k 2y"
  Segment 2: "TIIE 3k 2y" (inherits: intent=QUOTE_REQUEST)

[Classifier] Classifies Segment 1:
  → intent: QUOTE_REQUEST
  → product_type: SWAP
  → underlying_index: COP_IBR

[Classifier] Classifies Segment 2:
  → intent: QUOTE_REQUEST (inherited)
  → product_type: SWAP
  → underlying_index: MXN_TIIE

[Extractor] Extracts Segment 1:
  → quote_id: "q001"
  → product: SWAP, index: COP_IBR
  → tenor: 2Y, notional: 10,000,000 COP
  → status: PENDING (awaiting price)

[Extractor] Extracts Segment 2:
  → quote_id: "q002"
  → product: SWAP, index: MXN_TIIE
  → tenor: 2Y, notional: 3,000,000 MXN
  → status: PENDING (awaiting price)

[Validator] Validates both entities
  → q001: PASSED, confidence 0.90
  → q002: PASSED, confidence 0.90

[Orchestrator] Updates state:
  active_quotes: {q001: PENDING, q002: PENDING}
  product_focus: [IBR, TIIE]

─────────────────────────────────────────────────────────────────────────
MESSAGE 2 PROCESSING
─────────────────────────────────────────────────────────────────────────

[Orchestrator] Receives: "IBR: 8.50/55, TIIE: 9.25/30"
  → Contains explicit product labels
  → Routes to: SEGMENT (comma separator)

[Segmenter] Decomposes:
  Segment 1: "IBR: 8.50/55"
  Segment 2: "TIIE: 9.25/30"

[Classifier] → Both are QUOTE_RESPONSE (prices provided)

[Extractor] Segment 1:
  → Matches q001 (IBR), adds: bid=8.50, offer=8.55

[Extractor] Segment 2:
  → Matches q002 (TIIE), adds: bid=9.25, offer=9.30

[Context Resolver] Links updates to existing quotes:
  → q001: PENDING → ACTIVE (price added)
  → q002: PENDING → ACTIVE (price added)

[Orchestrator] Updates state:
  active_quotes: {
    q001: ACTIVE {IBR 2Y 10k, 8.50/55}
    q002: ACTIVE {TIIE 2Y 3k, 9.25/30}
  }

─────────────────────────────────────────────────────────────────────────
MESSAGE 3 PROCESSING (REF PATTERN)
─────────────────────────────────────────────────────────────────────────

[Orchestrator] Receives: "50/52 on the IBR"
  → Price with product hint
  → Routes to: RESOLVE_REF

[Context Resolver] 
  Query: Find ACTIVE quote where index contains "IBR"
  Match: q001 {IBR 2Y 10k, 8.50/55}
  
  Resolution:
  {
    "anchor_quote_id": "q001",
    "update_type": "PRICE",
    "updated_fields": {"bid_rate": 8.50, "offer_rate": 8.52},
    "state_transition": {
      "q001": ACTIVE → AWAY,
      "q003": new ACTIVE (supersedes q001)
    }
  }

[Orchestrator] Updates state:
  active_quotes: {
    q001: AWAY {superseded_by: q003}
    q002: ACTIVE {TIIE 2Y 3k, 9.25/30}
    q003: ACTIVE {IBR 2Y 10k, 8.50/52, supersedes: q001}
  }

─────────────────────────────────────────────────────────────────────────
MESSAGE 4 PROCESSING (EXECUTION)
─────────────────────────────────────────────────────────────────────────

[Orchestrator] Receives: "Yours on TIIE"
  → Execution signal with product reference
  → Routes to: RESOLVE_REF

[Context Resolver]
  Query: Find ACTIVE quote where index = "TIIE"
  Match: q002 {TIIE 2Y 3k, 9.25/30}
  
  Resolution:
  {
    "resolution_status": "EXECUTION",
    "anchor_quote_id": "q002",
    "execution_type": "YOURS",
    "direction": "SELL",  // client hits bid
    "executed_rate": 9.25,
    "state_transition": {"q002": ACTIVE → EXECUTED}
  }

[Orchestrator] Final state:
  active_quotes: {
    q001: AWAY
    q002: EXECUTED {rate: 9.25, direction: SELL}
    q003: ACTIVE {IBR 2Y 10k, 8.50/52}
  }
```

---

## Part 6: Output Schemas for Regulatory Compliance

### CFTC Parts 43/45 Aligned Entity

```
FinalExtractedEntity:
  # Trade Identification (Part 45)
  unique_swap_identifier: Optional[str]  # USI if available
  unique_product_identifier: str  # UPI code
  
  # Counterparty Data (Part 45)
  reporting_party_lei: str
  non_reporting_party_lei: Optional[str]
  
  # Product Classification (Part 43/45)
  asset_class: Enum[INTEREST_RATE, FOREIGN_EXCHANGE]
  product_type: str  # Mapped to UPI taxonomy
  underlying_asset: str
  
  # Economic Terms
  notional_amount: Decimal
  notional_currency: str
  effective_date: date
  termination_date: date
  
  # Price Data (Part 43 real-time reporting)
  execution_price: Decimal
  price_notation: Enum[RATE, SPREAD, POINTS]
  
  # LATAM-Specific
  day_count_convention: str
  payment_frequency: str
  settlement_type: str
  settlement_currency: str
  fixing_source: Optional[str]
  
  # Extraction Metadata
  extraction_timestamp: datetime
  source_message_ids: List[str]
  confidence_score: float
  status: Enum[ACTIVE, AWAY, EXECUTED, EXPIRED]
  lineage: EntityLineage

EntityLineage:
  created_at: datetime
  created_from: str  # source message ID
  supersedes: Optional[str]  # prior entity ID if Ref update
  superseded_by: Optional[str]
  state_transitions: List[StateTransition]

StateTransition:
  timestamp: datetime
  from_status: str
  to_status: str
  trigger_message_id: str
  trigger_type: Enum[NEW_QUOTE, PRICE_UPDATE, EXECUTION, EXPIRY]
```

### NASDAQ/Smart Surveillance Export Format

```
SurveillanceRecord:
  record_id: str
  timestamp: datetime
  participant_id: str
  action_type: Enum[QUOTE, EXECUTION, CANCEL]
  
  instrument:
    type: str
    underlying: str
    currency_pair: Optional[str]
    tenor: str
    maturity_date: date
  
  quote_details:
    bid: Optional[Decimal]
    offer: Optional[Decimal]
    notional: Decimal
    notional_ccy: str
  
  execution_details:
    direction: Optional[Enum[BUY, SELL]]
    price: Optional[Decimal]
    counterparty: Optional[str]
  
  extraction_metadata:
    confidence: float
    source_messages: List[str]
    processing_timestamp: datetime
```

---

## Part 7: Implementation Recommendations

### Technology Stack

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    RECOMMENDED TECHNOLOGY STACK                         │
├─────────────────────────────────────────────────────────────────────────┤
│ ORCHESTRATION LAYER                                                     │
│ ├── Google Agent Development Kit (ADK)                                  │
│ │   └── SupervisorAgent for orchestration                              │
│ │   └── SequentialAgent for extraction pipeline                        │
│ │   └── LoopAgent for validation retry                                 │
│ └── State Store: Redis (low-latency) or PostgreSQL (durability)        │
│                                                                         │
│ LLM LAYER                                                               │
│ ├── Primary: Claude 3.5 Sonnet or GPT-4o (extraction quality)          │
│ ├── Fast path: Claude 3 Haiku or GPT-4o-mini (classification)          │
│ └── Fallback: Open-source (Llama 3.1 70B) for cost optimization        │
│                                                                         │
│ VALIDATION LAYER                                                        │
│ ├── Pydantic v2 for schema enforcement                                 │
│ ├── Instructor library for structured output                           │
│ └── Custom validators for LATAM business rules                         │
│                                                                         │
│ TOOLING LAYER                                                           │
│ ├── DateParser: Python dateutil + custom LATAM calendar               │
│ ├── NotionalNormalizer: Regex + LLM fallback                          │
│ └── TaxonomyLookup: In-memory dictionary + fuzzy matching             │
│                                                                         │
│ OUTPUT LAYER                                                            │
│ ├── Lambda aggregation (existing infrastructure)                       │
│ └── NASDAQ/Smart template formatter                                    │
└─────────────────────────────────────────────────────────────────────────┘
```

### Deployment Topology

```
                     ┌─────────────────────┐
                     │  Bloomberg Chat     │
                     │  Message Queue      │
                     └─────────┬───────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                      EXTRACTION SERVICE                                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │
│  │ Orchestrator│→ │  Segmenter  │→ │ Classifier  │→ │  Extractor  │     │
│  │   Agent     │  │   Agent     │  │   Agent     │  │   Agent     │     │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘     │
│         │                                                │               │
│         ▼                                                ▼               │
│  ┌─────────────┐                                  ┌─────────────┐       │
│  │   Context   │← ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ →│  Validator  │       │
│  │  Resolver   │                                  │   Agent     │       │
│  └─────────────┘                                  └─────────────┘       │
│         │                                                │               │
│         └────────────────────┬───────────────────────────┘               │
│                              ▼                                           │
│                     ┌─────────────────┐                                  │
│                     │  State Store    │                                  │
│                     │  (Redis/PG)     │                                  │
│                     └─────────────────┘                                  │
└──────────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  Lambda Aggregator  │
                    │  (existing infra)   │
                    └─────────┬───────────┘
                              │
              ┌───────────────┴───────────────┐
              ▼                               ▼
    ┌─────────────────┐             ┌─────────────────┐
    │  CFTC Reporting │             │ NASDAQ/Smart    │
    │  (Parts 43/45)  │             │ Surveillance    │
    └─────────────────┘             └─────────────────┘
```

### Performance Targets

| Metric | Target | Rationale |
|--------|--------|-----------|
| Latency (single message) | < 2 seconds | Real-time surveillance requirement |
| Latency (multi-quote) | < 5 seconds | Complex segmentation + parallel extraction |
| Extraction accuracy | > 95% | Regulatory compliance threshold |
| Ref resolution accuracy | > 90% | Critical for state management |
| Confidence threshold (auto-accept) | ≥ 0.85 | Balance automation vs. review |
| Human review rate | < 15% | Operational efficiency target |

### Error Handling Matrix

| Error Type | Detection Point | Handling Strategy |
|------------|-----------------|-------------------|
| Unparseable message | Segmenter | Log + skip + alert |
| Unknown product | Classifier | Flag UNKNOWN + human review |
| Missing required field | Extractor | Attempt inference; if fail → PENDING |
| Unresolvable Ref | Context Resolver | Create UnresolvedRef + human review |
| Schema validation failure | Validator | Retry with corrections; max 3 attempts |
| Confidence < threshold | Validator | Route to human review queue |
| State inconsistency | Orchestrator | Rollback transaction + alert |

---

## Part 8: Summary Decision Matrix

| Challenge | Solution Component | Why This Approach |
|-----------|-------------------|-------------------|
| Multi-quote segments | Segmenter Agent with delimiter detection | Deterministic decomposition ensures no quotes are missed |
| Stateful "Ref" pattern | Context Resolver with State Store | Explicit state machine enables auditable transitions |
| LATAM conventions | Validator with Convention Rules | Automated correction ensures regulatory compliance |
| Multilingual input | Classification with language-aware prompts | LLM handles code-switching natively |
| Confidence scoring | Multi-signal aggregation | Token prob + validation + resolution confidence |
| Regulatory compliance | FpML-aligned schemas | Direct mapping to CFTC reporting requirements |
| Audit trail | State transition logging | Every change tracked with timestamp and trigger |

---

## Conclusion

This architecture solves the two core challenges—**multi-quote segmentation** and **stateful reference resolution**—through a State-Machine Orchestrated Hierarchy with six specialized agents. The design prioritizes:

1. **Deterministic decomposition**: The Segmenter guarantees no quote is lost in multi-product messages
2. **Explicit state management**: The Context Resolver maintains conversation memory with clear ACTIVE/AWAY/EXECUTED transitions
3. **Regulatory alignment**: Output schemas map directly to CFTC Parts 43/45 and UPI requirements
4. **LLM-primary extraction**: Tools augment but do not replace LLM reasoning for financial entity extraction
5. **Auditability**: Every state transition is logged with timestamp and trigger for compliance review

The architecture is designed to integrate with existing infrastructure (Lambda aggregation, NASDAQ/Smart templates) while providing the semantic understanding necessary for messy, multilingual broker communications.
