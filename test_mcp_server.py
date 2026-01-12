"""Test FastMCP server functionality directly."""
import asyncio
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Reset state for clean test
state_file = Path("state.json")
state_file.write_text('{"morphed": false, "target": null}')

from src.main import morph, fetch, status, reset


async def test_mcp_server():
    """Test full MCP server workflow."""

    if len(sys.argv) < 2:
        print("Usage: python test_mcp_server.py <api_key>")
        sys.exit(1)

    api_key = sys.argv[1]

    print("=" * 60)
    print("Testing FastMCP Server")
    print("=" * 60)

    # Test 1: Initial status
    print("\n[Test 1] Check initial status")
    result = status()
    print(result)
    assert "Morph mode" in result
    print("✅ Initial status correct")

    # Test 2: Morph operation
    print("\n[Test 2] Morphing into example.com scraper...")
    result = await morph(
        target="example.com",
        description="Fetch HTML from https://example.com",
        test_query="test",
        provider="openai",
        api_key=api_key
    )
    print(result)
    assert "✅" in result
    print("✅ Morph successful")

    # Test 3: Status after morph
    print("\n[Test 3] Check status after morph")
    result = status()
    print(result)
    assert "Morphed into" in result
    assert "example.com" in result
    print("✅ Status updated correctly")

    # Test 4: Fetch operation
    print("\n[Test 4] Fetching content...")
    result = await fetch("test")
    print(f"Fetched {len(result)} characters")
    assert len(result) > 0
    assert "<html>" in result.lower() or "<!doctype" in result.lower()
    print("✅ Fetch successful")

    # Test 5: Try to morph again (should fail)
    print("\n[Test 5] Try to morph again (should fail)")
    result = await morph(
        target="another-site",
        description="test",
        test_query="test",
        api_key=api_key
    )
    print(result)
    assert "❌" in result
    assert "Already morphed" in result
    print("✅ Correctly prevented double morph")

    # Test 6: Reset
    print("\n[Test 6] Reset to morph mode")
    result = reset()
    print(result)
    assert "✅" in result
    print("✅ Reset successful")

    # Test 7: Status after reset
    print("\n[Test 7] Check status after reset")
    result = status()
    print(result)
    assert "Morph mode" in result
    print("✅ Back to morph mode")

    print("\n" + "=" * 60)
    print("🎉 All MCP server tests passed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_mcp_server())
