"""
Circuit breaker implementation for external service calls.
Provides fault tolerance and prevents cascading failures.
"""
import time
import logging
from typing import Callable, Any, Optional
from functools import wraps
from enum import Enum
from datetime import datetime, timezone, timedelta

from ..exceptions import CircuitBreakerOpen, ExternalServiceError

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, rejecting requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """
    Circuit breaker pattern implementation for external service calls.
    
    Prevents repeated calls to a failing service and allows time for recovery.
    """
    
    def __init__(
        self,
        service_name: str,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type = Exception,
        success_threshold: int = 2
    ):
        """
        Initialize circuit breaker.
        
        Args:
            service_name: Name of the service being protected
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
            expected_exception: Exception type to catch
            success_threshold: Successful calls needed in half-open before closing
        """
        self.service_name = service_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.success_threshold = success_threshold
        
        # State tracking
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[datetime] = None
        self._last_state_change: datetime = datetime.now(timezone.utc)
        
        logger.info(
            f"Circuit breaker initialized for {service_name}: "
            f"threshold={failure_threshold}, timeout={recovery_timeout}s"
        )
    
    @property
    def state(self) -> CircuitState:
        """Get current circuit state, considering recovery timeout."""
        if self._state == CircuitState.OPEN:
            # Check if we should transition to half-open
            if self._should_attempt_recovery():
                self._transition_to_half_open()
        
        return self._state
    
    def _should_attempt_recovery(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if not self._last_failure_time:
            return False
        
        elapsed = (datetime.now(timezone.utc) - self._last_failure_time).total_seconds()
        return elapsed >= self.recovery_timeout
    
    def _transition_to_half_open(self) -> None:
        """Transition from OPEN to HALF_OPEN state."""
        logger.info(f"Circuit breaker {self.service_name}: transitioning to HALF_OPEN")
        self._state = CircuitState.HALF_OPEN
        self._success_count = 0
        self._last_state_change = datetime.now(timezone.utc)
    
    def _transition_to_open(self) -> None:
        """Transition to OPEN state (circuit is open, rejecting calls)."""
        logger.warning(
            f"Circuit breaker {self.service_name}: opening circuit after "
            f"{self._failure_count} failures"
        )
        self._state = CircuitState.OPEN
        self._last_failure_time = datetime.now(timezone.utc)
        self._last_state_change = datetime.now(timezone.utc)
    
    def _transition_to_closed(self) -> None:
        """Transition to CLOSED state (normal operation)."""
        logger.info(
            f"Circuit breaker {self.service_name}: closing circuit after "
            f"{self._success_count} successful calls"
        )
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_state_change = datetime.now(timezone.utc)
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute function with circuit breaker protection.
        
        Args:
            func: Function to call
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            CircuitBreakerOpen: If circuit is open
            Exception: Original exception from function
        """
        current_state = self.state
        
        if current_state == CircuitState.OPEN:
            raise CircuitBreakerOpen(self.service_name)
        
        try:
            # Attempt the call
            result = func(*args, **kwargs)
            
            # Call succeeded
            self._on_success()
            
            return result
            
        except self.expected_exception as e:
            # Call failed with expected exception
            self._on_failure()
            raise ExternalServiceError(
                f"{self.service_name} call failed: {str(e)}",
                service_name=self.service_name
            )
    
    def _on_success(self) -> None:
        """Handle successful call."""
        if self._state == CircuitState.HALF_OPEN:
            self._success_count += 1
            
            if self._success_count >= self.success_threshold:
                # Enough successes, close the circuit
                self._transition_to_closed()
        
        elif self._state == CircuitState.CLOSED:
            # Reset failure count on success
            self._failure_count = 0
    
    def _on_failure(self) -> None:
        """Handle failed call."""
        self._failure_count += 1
        self._last_failure_time = datetime.now(timezone.utc)
        
        if self._state == CircuitState.HALF_OPEN:
            # Failed during recovery attempt, reopen circuit
            self._transition_to_open()
        
        elif self._state == CircuitState.CLOSED:
            # Check if we've hit the failure threshold
            if self._failure_count >= self.failure_threshold:
                self._transition_to_open()
    
    def get_status(self) -> dict:
        """
        Get circuit breaker status information.
        
        Returns:
            Dict with status information
        """
        return {
            'service_name': self.service_name,
            'state': self.state.value,
            'failure_count': self._failure_count,
            'success_count': self._success_count,
            'last_failure_time': self._last_failure_time.isoformat() if self._last_failure_time else None,
            'last_state_change': self._last_state_change.isoformat(),
            'failure_threshold': self.failure_threshold,
            'recovery_timeout': self.recovery_timeout
        }


def circuit_breaker(
    service_name: str,
    failure_threshold: int = 5,
    recovery_timeout: int = 60,
    expected_exception: type = Exception
):
    """
    Decorator for applying circuit breaker to a function.
    
    Args:
        service_name: Name of the service
        failure_threshold: Failures before opening circuit
        recovery_timeout: Seconds before attempting recovery
        expected_exception: Exception type to catch
        
    Returns:
        Decorated function with circuit breaker protection
        
    Example:
        @circuit_breaker('gemini_api', failure_threshold=3, recovery_timeout=30)
        def call_gemini_api(data):
            # API call logic
            pass
    """
    # Create a circuit breaker instance for this service
    breaker = CircuitBreaker(
        service_name=service_name,
        failure_threshold=failure_threshold,
        recovery_timeout=recovery_timeout,
        expected_exception=expected_exception
    )
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            return breaker.call(func, *args, **kwargs)
        
        # Attach breaker to function for status inspection
        wrapper.circuit_breaker = breaker
        
        return wrapper
    
    return decorator


# Global circuit breakers for common services
_circuit_breakers = {}


def get_circuit_breaker(service_name: str) -> Optional[CircuitBreaker]:
    """
    Get or create a circuit breaker for a service.
    
    Args:
        service_name: Name of the service
        
    Returns:
        CircuitBreaker instance
    """
    if service_name not in _circuit_breakers:
        _circuit_breakers[service_name] = CircuitBreaker(
            service_name=service_name,
            failure_threshold=5,
            recovery_timeout=60
        )
    
    return _circuit_breakers[service_name]


def get_all_circuit_breakers_status() -> dict:
    """
    Get status of all circuit breakers.
    
    Returns:
        Dict with status of all circuit breakers
    """
    return {
        name: breaker.get_status()
        for name, breaker in _circuit_breakers.items()
    }


def reset_circuit_breaker(service_name: str) -> bool:
    """
    Manually reset a circuit breaker to closed state.
    
    Args:
        service_name: Name of the service
        
    Returns:
        True if reset successful
    """
    if service_name in _circuit_breakers:
        breaker = _circuit_breakers[service_name]
        breaker._transition_to_closed()
        logger.info(f"Manually reset circuit breaker for {service_name}")
        return True
    
    return False
