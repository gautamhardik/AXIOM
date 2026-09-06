from abc import ABC, abstractmethod
from backend.models.agent_response import AgentResponse

class ILLMAgent(ABC):
    @abstractmethod
    async def query(self, prompt: str, context: dict) -> AgentResponse:
        """
        Executes a natural language query and returns a structured AgentResponse.
        """
        pass
