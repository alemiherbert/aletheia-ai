"""
Tests for circuit breaker implementation.
"""
import pytest
import time
from unittest.mock import Mock
from app.utils.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
    circuit_breaker,
    get_circuit_breaker,
    get_all_circuit_breakers_status,
    reset_circuit_breaker
)
from app.exceptions import CircuitBreakerOpen, ExternalServiceError


class TestCircuitBreaker:
    """Test CircuitBreaker class."""
    
    def test_initial_state_closed(self):
        """Test circuit breaker starts in closed state."""
        breaker = CircuitBreaker('test_service')
        assert breaker.state == CircuitState.CLOSED
    
    def test_successful_call(self):
        """Test successful call through circuit breaker."""
        breaker = CircuitBreaker('test_service')
        
        def successful_func():
            return "success"
        
        result = breaker.call(successful_func)
        assert result == "success"
        assert breaker.state == CircuitState.CLOSED
    
    def test_failed_call(self):
        """Test failed call increments failure count."""
        breaker = CircuitBreaker('test_service', failure_threshold=3)
        
        def failing_func():
            raise Exception("Test error")
        
        # Should raise ExternalServiceError
        with pytest.raises(ExternalServiceError):
            breaker.call(failing_func)
        
        assert breaker._failure_count == 1
    
    def test_circuit_opens_after_threshold(self):
        """Test circuit opens after reaching failure threshold."""
        breaker = CircuitBreaker('test_service', failure_threshold=3)
        
        def failing_func():
            raise Exception("Test error")
        
        # Fail 3 times to open circuit
        for _ in range(3):
            with pytest.raises(ExternalServiceError):
                breaker.call(failing_func)
        
        assert breaker.state == CircuitState.OPEN
    
    def test_open_circuit_rejects_calls(self):
        """Test open circuit rejects calls immediately."""
        breaker = CircuitBreaker('test_service', failure_threshold=1)
        
        def failing_func():
            raise Exception("Test error")
        
        # Open the circuit
        with pytest.raises(ExternalServiceError):
            breaker.call(failing_func)
        
        # Next call should be rejected immediately
        with pytest.raises(CircuitBreakerOpen) as exc_info:
            breaker.call(failing_func)
        
        assert exc_info.value.service_name == 'test_service'
    
    def test_half_open_after_timeout(self):
        """Test circuit transitions to half-open after timeout."""
        breaker = CircuitBreaker(
            'test_service',
            failure_threshold=1,
            recovery_timeout=0.1  # 100ms for quick test
        )
        
        def failing_func():
            raise Exception("Test error")
        
        # Open the circuit
        with pytest.raises(ExternalServiceError):
            breaker.call(failing_func)
        
        assert breaker.state == CircuitState.OPEN
        
        # Wait for recovery timeout
        time.sleep(0.15)
        
        # Check state - should be half-open
        assert breaker.state == CircuitState.HALF_OPEN
    
    def test_half_open_success_closes_circuit(self):
        """Test successful calls in half-open state close circuit."""
        breaker = CircuitBreaker(
            'test_service',
            failure_threshold=1,
            recovery_timeout=0.1,
            success_threshold=2
        )
        
        call_count = [0]
        
        def sometimes_failing_func():
            call_count[0] += 1
            if call_count[0] == 1:
                raise Exception("First call fails")
            return "success"
        
        # Open the circuit
        with pytest.raises(ExternalServiceError):
            breaker.call(sometimes_failing_func)
        
        # Wait for recovery
        time.sleep(0.15)
        
        # Make successful calls to close circuit
        result1 = breaker.call(sometimes_failing_func)
        assert result1 == "success"
        assert breaker.state == CircuitState.HALF_OPEN
        
        result2 = breaker.call(sometimes_failing_func)
        assert result2 == "success"
        assert breaker.state == CircuitState.CLOSED
    
    def test_half_open_failure_reopens_circuit(self):
        """Test failure in half-open state reopens circuit."""
        breaker = CircuitBreaker(
            'test_service',
            failure_threshold=1,
            recovery_timeout=0.1
        )
        
        def failing_func():
            raise Exception("Test error")
        
        # Open the circuit
        with pytest.raises(ExternalServiceError):
            breaker.call(failing_func)
        
        # Wait for recovery
        time.sleep(0.15)
        
        assert breaker.state == CircuitState.HALF_OPEN
        
        # Fail again - should reopen
        with pytest.raises(ExternalServiceError):
            breaker.call(failing_func)
        
        assert breaker.state == CircuitState.OPEN
    
    def test_get_status(self):
        """Test getting circuit breaker status."""
        breaker = CircuitBreaker('test_service', failure_threshold=5)
        
        status = breaker.get_status()
        
        assert status['service_name'] == 'test_service'
        assert status['state'] == 'closed'
        assert status['failure_count'] == 0
        assert status['failure_threshold'] == 5


class TestCircuitBreakerDecorator:
    """Test circuit breaker decorator."""
    
    def test_decorator_on_function(self):
        """Test applying decorator to function."""
        
        @circuit_breaker('decorated_service', failure_threshold=2, recovery_timeout=0.1)
        def test_func():
            return "success"
        
        result = test_func()
        assert result == "success"
        
        # Check breaker is attached
        assert hasattr(test_func, 'circuit_breaker')
        assert isinstance(test_func.circuit_breaker, CircuitBreaker)
    
    def test_decorator_protects_function(self):
        """Test decorator protects function with circuit breaker."""
        
        @circuit_breaker('protected_service', failure_threshold=2)
        def failing_func():
            raise Exception("Test error")
        
        # Fail twice to open circuit
        for _ in range(2):
            with pytest.raises(ExternalServiceError):
                failing_func()
        
        # Third call should be rejected by circuit breaker
        with pytest.raises(CircuitBreakerOpen):
            failing_func()


class TestCircuitBreakerRegistry:
    """Test global circuit breaker registry."""
    
    def test_get_circuit_breaker_creates_new(self):
        """Test getting circuit breaker creates new one if not exists."""
        breaker = get_circuit_breaker('new_service')
        assert breaker is not None
        assert breaker.service_name == 'new_service'
    
    def test_get_circuit_breaker_returns_existing(self):
        """Test getting existing circuit breaker."""
        breaker1 = get_circuit_breaker('existing_service')
        breaker2 = get_circuit_breaker('existing_service')
        assert breaker1 is breaker2
    
    def test_get_all_statuses(self):
        """Test getting all circuit breaker statuses."""
        # Create some breakers
        get_circuit_breaker('service1')
        get_circuit_breaker('service2')
        
        statuses = get_all_circuit_breakers_status()
        
        assert 'service1' in statuses
        assert 'service2' in statuses
        assert statuses['service1']['state'] == 'closed'
    
    def test_reset_circuit_breaker(self):
        """Test manually resetting circuit breaker."""
        breaker = get_circuit_breaker('reset_test')
        
        # Open the circuit
        breaker._transition_to_open()
        assert breaker.state == CircuitState.OPEN
        
        # Reset it
        result = reset_circuit_breaker('reset_test')
        assert result is True
        assert breaker.state == CircuitState.CLOSED
    
    def test_reset_nonexistent_breaker(self):
        """Test resetting non-existent breaker."""
        result = reset_circuit_breaker('nonexistent')
        assert result is False
