from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, Optional

class IntentChannel(str, Enum):
    CONVERSATIONAL = "CONVERSATIONAL"
    META_EXPLANATION = "META_EXPLANATION"
    STRUCTURED_ANALYTICS = "STRUCTURED_ANALYTICS"
    CLARIFICATION_NEEDED = "CLARIFICATION_NEEDED"
    UNSUPPORTED = "UNSUPPORTED"

@dataclass
class IntentClassification:
    channel: IntentChannel
    confidence: float
    reason: str
    context: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def safe_fallback(cls) -> "IntentClassification":
        """
        If everything fails (LLM timeout, etc.), default to STRUCTURED_ANALYTICS 
        with 0.0 confidence, which will let the downstream ClarificationEngine / 
        CatalogGuard safely catch unhandled or unclear queries.
        """
        return cls(
            channel=IntentChannel.STRUCTURED_ANALYTICS,
            confidence=0.0,
            reason="Fallback due to classification failure.",
            context={"fallback": True}
        )
