"""Tests for llm_client module."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.llm_client import OpenAIClient, AnthropicClient, create_llm_client


@pytest.mark.asyncio
async def test_openai_client_generate():
    """Test OpenAI client code generation."""
    with patch('src.llm_client.AsyncOpenAI') as mock_openai:
        # Mock response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "```python\nasync def scrape(query: str) -> str:\n    return 'test'\n```"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        # Test
        client = OpenAIClient(api_key="test-key")
        result = await client.generate("test prompt")

        assert "async def scrape" in result
        assert "return 'test'" in result
        assert "```" not in result  # Should be extracted


@pytest.mark.asyncio
async def test_openai_client_missing_api_key():
    """Test OpenAI client without API key."""
    with patch.dict('os.environ', {}, clear=True):
        with pytest.raises(ValueError, match="OpenAI API key required"):
            OpenAIClient()


@pytest.mark.asyncio
async def test_anthropic_client_generate():
    """Test Anthropic client code generation."""
    with patch('src.llm_client.AsyncAnthropic') as mock_anthropic:
        # Mock response
        mock_response = MagicMock()
        mock_response.content = [MagicMock()]
        mock_response.content[0].text = "```python\nasync def scrape(query: str) -> str:\n    return 'test'\n```"

        mock_client = AsyncMock()
        mock_client.messages.create.return_value = mock_response
        mock_anthropic.return_value = mock_client

        # Test
        client = AnthropicClient(api_key="test-key")
        result = await client.generate("test prompt")

        assert "async def scrape" in result
        assert "return 'test'" in result
        assert "```" not in result


@pytest.mark.asyncio
async def test_anthropic_client_missing_api_key():
    """Test Anthropic client without API key."""
    with patch.dict('os.environ', {}, clear=True):
        with pytest.raises(ValueError, match="Anthropic API key required"):
            AnthropicClient()


def test_create_llm_client_openai():
    """Test factory function for OpenAI."""
    with patch('src.llm_client.AsyncOpenAI'):
        client = create_llm_client("openai", "test-key")
        assert isinstance(client, OpenAIClient)


def test_create_llm_client_anthropic():
    """Test factory function for Anthropic."""
    with patch('src.llm_client.AsyncAnthropic'):
        client = create_llm_client("anthropic", "test-key")
        assert isinstance(client, AnthropicClient)


def test_create_llm_client_unknown():
    """Test factory function with unknown provider."""
    with pytest.raises(ValueError, match="Unknown provider"):
        create_llm_client("unknown")
