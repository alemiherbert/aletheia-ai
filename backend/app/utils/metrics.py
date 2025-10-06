"""
Metrics collection and monitoring for Aletheia AI.
Provides Prometheus-compatible metrics for monitoring.
"""
import time
import logging
from functools import wraps
from typing import Callable

from prometheus_client import Counter, Histogram, Gauge, Info, generate_latest, CONTENT_TYPE_LATEST
from prometheus_flask_exporter import PrometheusMetrics
from flask import Response, request

logger = logging.getLogger(__name__)


# Define custom metrics
# Request metrics
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint']
)

# Analysis metrics
analysis_tasks_total = Counter(
    'analysis_tasks_total',
    'Total number of analysis tasks',
    ['status']
)

analysis_duration_seconds = Histogram(
    'analysis_duration_seconds',
    'Analysis task duration in seconds',
    ['parc_version']
)

analysis_queue_size = Gauge(
    'analysis_queue_size',
    'Number of tasks waiting in analysis queue'
)

# Document metrics
documents_processed_total = Counter(
    'documents_processed_total',
    'Total documents processed',
    ['document_type']
)

document_size_bytes = Histogram(
    'document_size_bytes',
    'Size of uploaded documents in bytes'
)

# Compliance metrics
compliance_score_histogram = Histogram(
    'compliance_score',
    'Distribution of compliance scores',
    buckets=[0, 20, 40, 60, 80, 90, 95, 100]
)

rules_checked_total = Counter(
    'rules_checked_total',
    'Total PARC rules checked',
    ['rule_section', 'status']
)

# AI Service metrics
ai_api_calls_total = Counter(
    'ai_api_calls_total',
    'Total AI API calls',
    ['service', 'status']
)

ai_api_duration_seconds = Histogram(
    'ai_api_duration_seconds',
    'AI API call duration in seconds',
    ['service']
)

ai_api_errors_total = Counter(
    'ai_api_errors_total',
    'Total AI API errors',
    ['service', 'error_type']
)

# Database metrics
db_connections = Gauge(
    'db_connections',
    'Number of database connections'
)

db_query_duration_seconds = Histogram(
    'db_query_duration_seconds',
    'Database query duration in seconds',
    ['query_type']
)

# Cache metrics
cache_hits_total = Counter(
    'cache_hits_total',
    'Total cache hits'
)

cache_misses_total = Counter(
    'cache_misses_total',
    'Total cache misses'
)

cache_size_bytes = Gauge(
    'cache_size_bytes',
    'Current cache size in bytes'
)

# Circuit breaker metrics
circuit_breaker_state = Gauge(
    'circuit_breaker_state',
    'Circuit breaker state (0=closed, 1=half-open, 2=open)',
    ['service']
)

circuit_breaker_failures = Counter(
    'circuit_breaker_failures_total',
    'Total circuit breaker failures',
    ['service']
)

# Webhook metrics
webhook_deliveries_total = Counter(
    'webhook_deliveries_total',
    'Total webhook deliveries',
    ['status']
)

# Active users metric
active_users = Gauge(
    'active_users',
    'Number of currently active users'
)

# Application info
app_info = Info('app', 'Application information')
app_info.info({
    'name': 'Aletheia AI',
    'version': '1.0.0',
    'description': 'Mining Exploration Report Compliance Checker'
})


class MetricsCollector:
    """Centralized metrics collection."""
    
    @staticmethod
    def track_request(method: str, endpoint: str, status_code: int, duration: float):
        """Track HTTP request metrics."""
        http_requests_total.labels(
            method=method,
            endpoint=endpoint,
            status=status_code
        ).inc()
        
        http_request_duration_seconds.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)
    
    @staticmethod
    def track_analysis(status: str, duration: float, parc_version: str = '2023'):
        """Track analysis task metrics."""
        analysis_tasks_total.labels(status=status).inc()
        analysis_duration_seconds.labels(parc_version=parc_version).observe(duration)
    
    @staticmethod
    def track_document(doc_type: str, size_bytes: int):
        """Track document processing metrics."""
        documents_processed_total.labels(document_type=doc_type).inc()
        document_size_bytes.observe(size_bytes)
    
    @staticmethod
    def track_compliance_score(score: float):
        """Track compliance score distribution."""
        compliance_score_histogram.observe(score)
    
    @staticmethod
    def track_rule_check(rule_section: str, status: str):
        """Track individual rule checks."""
        rules_checked_total.labels(
            rule_section=rule_section,
            status=status
        ).inc()
    
    @staticmethod
    def track_ai_call(service: str, status: str, duration: float):
        """Track AI API call metrics."""
        ai_api_calls_total.labels(service=service, status=status).inc()
        ai_api_duration_seconds.labels(service=service).observe(duration)
    
    @staticmethod
    def track_ai_error(service: str, error_type: str):
        """Track AI API errors."""
        ai_api_errors_total.labels(service=service, error_type=error_type).inc()
    
    @staticmethod
    def track_cache_hit():
        """Track cache hit."""
        cache_hits_total.inc()
    
    @staticmethod
    def track_cache_miss():
        """Track cache miss."""
        cache_misses_total.inc()
    
    @staticmethod
    def update_cache_size(size_bytes: int):
        """Update cache size gauge."""
        cache_size_bytes.set(size_bytes)
    
    @staticmethod
    def update_circuit_breaker(service: str, state: int, failure_count: int = 0):
        """
        Update circuit breaker metrics.
        
        Args:
            service: Service name
            state: 0=closed, 1=half-open, 2=open
            failure_count: Number of failures
        """
        circuit_breaker_state.labels(service=service).set(state)
        if failure_count > 0:
            circuit_breaker_failures.labels(service=service).inc(failure_count)


def track_execution_time(metric_name: str, labels: dict = None):
    """
    Decorator to track function execution time.
    
    Args:
        metric_name: Name of the metric
        labels: Additional labels for the metric
        
    Returns:
        Decorator function
        
    Example:
        @track_execution_time('analysis_duration', {'type': 'full'})
        def analyze_document(doc):
            # Analysis logic
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                
                # Log duration
                logger.debug(f"{func.__name__} completed in {duration:.2f}s")
                
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger.error(f"{func.__name__} failed after {duration:.2f}s: {str(e)}")
                raise
        
        return wrapper
    return decorator


def init_metrics(app):
    """
    Initialize Prometheus metrics with Flask app.
    
    Args:
        app: Flask application instance
    """
    # Initialize PrometheusMetrics for automatic request tracking
    metrics = PrometheusMetrics(app)
    
    # Add custom metrics endpoint
    @app.route('/metrics')
    def metrics_endpoint():
        """Prometheus metrics endpoint."""
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
    
    # Add middleware to track requests
    @app.before_request
    def before_request():
        """Record request start time."""
        request._start_time = time.time()
    
    @app.after_request
    def after_request(response):
        """Record request metrics."""
        if hasattr(request, '_start_time'):
            duration = time.time() - request._start_time
            
            # Only track API endpoints (exclude static files)
            if request.path.startswith('/api'):
                MetricsCollector.track_request(
                    method=request.method,
                    endpoint=request.endpoint or 'unknown',
                    status_code=response.status_code,
                    duration=duration
                )
        
        return response
    
    app.logger.info("Metrics collection initialized with Prometheus exporter")


# Convenience functions for common metric patterns
def record_analysis_start():
    """Record analysis task start."""
    analysis_queue_size.inc()


def record_analysis_complete(success: bool, duration: float, parc_version: str = '2023'):
    """Record analysis task completion."""
    analysis_queue_size.dec()
    status = 'success' if success else 'failure'
    MetricsCollector.track_analysis(status, duration, parc_version)


def record_document_upload(doc_type: str, size_bytes: int):
    """Record document upload."""
    MetricsCollector.track_document(doc_type, size_bytes)


def record_compliance_score(score: float):
    """Record compliance score."""
    MetricsCollector.track_compliance_score(score)


def record_ai_call(service: str, success: bool, duration: float, error_type: str = None):
    """Record AI API call."""
    status = 'success' if success else 'failure'
    MetricsCollector.track_ai_call(service, status, duration)
    
    if not success and error_type:
        MetricsCollector.track_ai_error(service, error_type)
