"""Tests for agent module."""
import pytest
from unittest.mock import AsyncMock

from src.agent import build_prompt, test_code, generate_until_success
from src.llm_client import LLMClient


def test_build_prompt_basic():
    """Test basic prompt building."""
    prompt = build_prompt("나무위키", "키워드 검색")
    assert "나무위키" in prompt
    assert "키워드 검색" in prompt
    assert "async def scrape(query: str) -> str" in prompt


def test_build_prompt_with_error():
    """Test prompt building with error feedback."""
    prompt = build_prompt("나무위키", "키워드 검색", "TimeoutError: exceeded 10s")
    assert "TimeoutError" in prompt
    assert "수정해서" in prompt


@pytest.mark.asyncio
async def test_test_code_syntax_error():
    """Test code testing with syntax error."""
    bad_code = "def scrape(:\n    pass"
    success, error = await test_code(bad_code, "test")

    assert success is False
    assert "Syntax error" in error


@pytest.mark.asyncio
async def test_test_code_dangerous_pattern():
    """Test code testing with dangerous patterns."""
    dangerous_code = """
async def scrape(query: str) -> str:
    eval("malicious code")
    return "test"
"""
    success, error = await test_code(dangerous_code, "test")

    assert success is False
    assert "Dangerous pattern" in error


@pytest.mark.asyncio
async def test_test_code_missing_function():
    """Test code testing without required function."""
    code = """
def wrong_name(query: str) -> str:
    return "test"
"""
    success, error = await test_code(code, "test")

    assert success is False
    assert "Function signature" in error


@pytest.mark.asyncio
async def test_test_code_success():
    """Test code testing with valid code."""
    valid_code = """
import httpx

async def scrape(query: str) -> str:
    return f"<html>Mock result for {query}</html>"
"""
    success, error = await test_code(valid_code, "test", timeout=5.0)

    assert success is True
    assert error is None


@pytest.mark.asyncio
async def test_test_code_wrong_return_type():
    """Test code testing with wrong return type."""
    code = """
async def scrape(query: str) -> str:
    return 123  # Should return str
"""
    success, error = await test_code(code, "test")

    assert success is False
    assert "must return str" in error


@pytest.mark.asyncio
async def test_test_code_empty_result():
    """Test code testing with empty result."""
    code = """
async def scrape(query: str) -> str:
    return ""  # Empty string
"""
    success, error = await test_code(code, "test")

    assert success is False
    assert "empty string" in error


@pytest.mark.asyncio
async def test_generate_until_success():
    """Test generate_until_success with mock LLM."""
    # Mock LLM that fails once then succeeds
    mock_llm = AsyncMock(spec=LLMClient)

    bad_code = "def scrape(: pass"  # Syntax error
    good_code = """
async def scrape(query: str) -> str:
    return "<html>Success</html>"
"""

    mock_llm.generate.side_effect = [bad_code, good_code]

    # Test
    result = await generate_until_success(
        llm=mock_llm,
        target="test",
        description="test scraper",
        test_query="test",
        max_attempts=5
    )

    assert "async def scrape" in result
    assert "Success" in result
    assert mock_llm.generate.call_count == 2


@pytest.mark.asyncio
async def test_generate_until_success_max_attempts():
    """Test generate_until_success hitting max attempts."""
    # Mock LLM that always fails
    mock_llm = AsyncMock(spec=LLMClient)
    mock_llm.generate.return_value = "def scrape(: pass"  # Always syntax error

    # Test
    with pytest.raises(RuntimeError, match="Failed to generate working code"):
        await generate_until_success(
            llm=mock_llm,
            target="test",
            description="test scraper",
            test_query="test",
            max_attempts=3
        )

    assert mock_llm.generate.call_count == 3
