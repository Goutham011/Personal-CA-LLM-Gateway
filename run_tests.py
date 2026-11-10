#!/usr/bin/env python3
"""Test runner for AI-Project."""
import asyncio
import sys
sys.path.insert(0, '/Users/gouthamsai/opencode_1/AI-Project')

from tests.test_router import (
    test_route_simple, test_route_complex_keyword, test_route_long_prompt,
    test_route_code_detected, test_route_multi_tool_indicator, test_route_tools_override,
    test_session_sticky, test_session_not_shared, test_session_count, test_classification_details
)
from tests.test_circuit_breaker import (
    test_circuit_breaker_closed_to_open, test_circuit_breaker_half_open_recovery,
    test_circuit_breaker_concurrent_failures, test_concurrent_allow_request,
    test_half_open_only_allows_one_probe, test_get_state_returns_metadata
)


def run_sync_tests():
    """Run synchronous tests."""
    print("Running router tests...")
    test_route_simple()
    print('PASS: test_route_simple')
    test_route_complex_keyword()
    print('PASS: test_route_complex_keyword')
    test_route_long_prompt()
    print('PASS: test_route_long_prompt')
    test_route_code_detected()
    print('PASS: test_route_code_detected')
    test_route_multi_tool_indicator()
    print('PASS: test_route_multi_tool_indicator')
    test_route_tools_override()
    print('PASS: test_route_tools_override')
    test_session_sticky()
    print('PASS: test_session_sticky')
    test_session_not_shared()
    print('PASS: test_session_not_shared')
    test_session_count()
    print('PASS: test_session_count')
    test_classification_details()
    print('PASS: test_classification_details')
    
    print("\nRunning circuit breaker sync tests...")
    test_circuit_breaker_closed_to_open()
    print('PASS: test_circuit_breaker_closed_to_open')
    test_circuit_breaker_half_open_recovery()
    print('PASS: test_circuit_breaker_half_open_recovery')
    test_concurrent_allow_request()
    print('PASS: test_concurrent_allow_request')
    test_get_state_returns_metadata()
    print('PASS: test_get_state_returns_metadata')


async def run_async_tests():
    """Run asynchronous tests."""
    print("\nRunning circuit breaker async tests...")
    await test_circuit_breaker_concurrent_failures()
    print('PASS: test_circuit_breaker_concurrent_failures')
    await test_half_open_only_allows_one_probe()
    print('PASS: test_half_open_only_allows_one_probe')


if __name__ == "__main__":
    print("=" * 50)
    print("Running all tests...")
    print("=" * 50)
    
    run_sync_tests()
    asyncio.run(run_async_tests())
    
    print()
    print("=" * 50)
    print("ALL TESTS PASSED!")
    print("=" * 50)
