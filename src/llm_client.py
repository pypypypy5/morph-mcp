"""LLM client abstraction for OpenAI and Anthropic APIs."""
from abc import ABC, abstractmethod
from typing import Optional
import os


class LLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    async def generate(self, prompt: str) -> str:
        """Generate code from prompt.

        Args:
            prompt: The prompt to send to the LLM

        Returns:
            Generated code as string
        """
        pass


class OpenAIClient(LLMClient):
    """OpenAI API client."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize OpenAI client.

        Args:
            api_key: OpenAI API key. If None, reads from OPENAI_API_KEY env var.
        """
        from openai import AsyncOpenAI

        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key required")

        self.client = AsyncOpenAI(api_key=self.api_key)

    async def generate(self, prompt: str) -> str:
        """Generate code using GPT-4."""
        response = await self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are a Python web scraping expert. Generate only code, no explanations."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from OpenAI")

        # Extract code block if wrapped in markdown
        if "```python" in content:
            start = content.find("```python") + len("```python")
            end = content.rfind("```")
            content = content[start:end].strip()
        elif "```" in content:
            start = content.find("```") + len("```")
            end = content.rfind("```")
            content = content[start:end].strip()

        return content


class AnthropicClient(LLMClient):
    """Anthropic API client."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize Anthropic client.

        Args:
            api_key: Anthropic API key. If None, reads from ANTHROPIC_API_KEY env var.
        """
        from anthropic import AsyncAnthropic

        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Anthropic API key required")

        self.client = AsyncAnthropic(api_key=self.api_key)

    async def generate(self, prompt: str) -> str:
        """Generate code using Claude."""
        response = await self.client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4096,
            system="You are a Python web scraping expert. Generate only code, no explanations.",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
        )

        content = response.content[0].text
        if not content:
            raise ValueError("Empty response from Anthropic")

        # Extract code block if wrapped in markdown
        if "```python" in content:
            start = content.find("```python") + len("```python")
            end = content.rfind("```")
            content = content[start:end].strip()
        elif "```" in content:
            start = content.find("```") + len("```")
            end = content.rfind("```")
            content = content[start:end].strip()

        return content


def create_llm_client(provider: str = "openai", api_key: Optional[str] = None) -> LLMClient:
    """Factory function to create LLM client.

    Args:
        provider: Either "openai" or "anthropic"
        api_key: API key for the provider

    Returns:
        LLMClient instance
    """
    if provider == "openai":
        return OpenAIClient(api_key)
    elif provider == "anthropic":
        return AnthropicClient(api_key)
    else:
        raise ValueError(f"Unknown provider: {provider}")
