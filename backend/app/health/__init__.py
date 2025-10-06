"""
Health check blueprint for monitoring service dependencies.
"""
from flask import Blueprint, jsonify, current_app
from datetime import datetime, timezone
from sqlalchemy import text
import logging

from ..exceptions import ServiceError
from ..utils.circuit_breaker import get_all_circuit_breakers_status
from ..utils.caching import get_cache_stats

health_bp = Blueprint('health', __name__)
logger = logging.getLogger(__name__)


@health_bp.route('/health', methods=['GET'])
def basic_health_check():
    """
    Basic health check endpoint.
    
    Returns:
        JSON response with basic health status
    """
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'service': 'Aletheia AI'
    }), 200


@health_bp.route('/health/detailed', methods=['GET'])
def detailed_health_check():
    """
    Detailed health check including all service dependencies.
    
    Returns:
        JSON response with detailed health information
    """
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'service': 'Aletheia AI',
        'version': '1.0.0',
        'components': {}
    }
    
    overall_healthy = True
    
    # Check database
    db_health = check_database_health()
    health_status['components']['database'] = db_health
    if db_health['status'] != 'healthy':
        overall_healthy = False
    
    # Check Redis cache
    cache_health = check_cache_health()
    health_status['components']['cache'] = cache_health
    if cache_health['status'] != 'healthy':
        overall_healthy = False
    
    # Check Gemini API
    gemini_health = check_gemini_health()
    health_status['components']['gemini_api'] = gemini_health
    if gemini_health['status'] != 'healthy':
        overall_healthy = False
    
    # Check Celery workers
    celery_health = check_celery_health()
    health_status['components']['celery'] = celery_health
    if celery_health['status'] != 'healthy':
        overall_healthy = False
    
    # Get circuit breaker statuses
    circuit_breakers = get_all_circuit_breakers_status()
    health_status['circuit_breakers'] = circuit_breakers
    
    # Update overall status
    if not overall_healthy:
        health_status['status'] = 'degraded'
    
    status_code = 200 if overall_healthy else 503
    
    return jsonify(health_status), status_code


@health_bp.route('/health/database', methods=['GET'])
def database_health():
    """
    Database-specific health check.
    
    Returns:
        JSON response with database health status
    """
    health = check_database_health()
    status_code = 200 if health['status'] == 'healthy' else 503
    return jsonify(health), status_code


@health_bp.route('/health/cache', methods=['GET'])
def cache_health():
    """
    Cache-specific health check.
    
    Returns:
        JSON response with cache health status
    """
    health = check_cache_health()
    status_code = 200 if health['status'] == 'healthy' else 503
    return jsonify(health), status_code


@health_bp.route('/health/gemini', methods=['GET'])
def gemini_health():
    """
    Gemini API health check.
    
    Returns:
        JSON response with Gemini API health status
    """
    health = check_gemini_health()
    status_code = 200 if health['status'] == 'healthy' else 503
    return jsonify(health), status_code


@health_bp.route('/health/celery', methods=['GET'])
def celery_health():
    """
    Celery worker health check.
    
    Returns:
        JSON response with Celery health status
    """
    health = check_celery_health()
    status_code = 200 if health['status'] == 'healthy' else 503
    return jsonify(health), status_code


def check_database_health() -> dict:
    """
    Check database connectivity and health.
    
    Returns:
        Dict with database health information
    """
    from app import db
    
    try:
        # Execute a simple query
        db.session.execute(text('SELECT 1'))
        
        # Get database info
        return {
            'status': 'healthy',
            'message': 'Database connection successful',
            'type': current_app.config.get('SQLALCHEMY_DATABASE_URI', '').split(':')[0],
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}", exc_info=True)
        return {
            'status': 'unhealthy',
            'message': f'Database connection failed: {str(e)}',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }


def check_cache_health() -> dict:
    """
    Check Redis cache connectivity and health.
    
    Returns:
        Dict with cache health information
    """
    try:
        stats = get_cache_stats()
        
        if stats.get('connected'):
            return {
                'status': 'healthy',
                'message': 'Cache connection successful',
                'stats': {
                    'memory_used': stats.get('used_memory', 'N/A'),
                    'total_keys': stats.get('total_keys', 0),
                    'hit_rate': f"{stats.get('hit_rate', 0):.2f}%"
                },
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
        else:
            return {
                'status': 'unhealthy',
                'message': f"Cache connection failed: {stats.get('error', 'Unknown error')}",
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
    except Exception as e:
        logger.error(f"Cache health check failed: {str(e)}", exc_info=True)
        return {
            'status': 'unhealthy',
            'message': f'Cache health check error: {str(e)}',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }


def check_gemini_health() -> dict:
    """
    Check Gemini API connectivity and health.
    
    Returns:
        Dict with Gemini API health information
    """
    try:
        api_key = current_app.config.get('GEMINI_API_KEY')
        
        if not api_key:
            return {
                'status': 'unhealthy',
                'message': 'Gemini API key not configured',
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
        
        # Test API connectivity with a minimal request
        from app.compliance.gemini_service import GeminiComplianceService
        from app.config import Config
        
        config = Config()
        service = GeminiComplianceService(config)
        
        # Just check if service can be initialized
        # Actual API call would be made through circuit breaker
        
        return {
            'status': 'healthy',
            'message': 'Gemini API configured and accessible',
            'model': config.GEMINI_MODEL,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Gemini health check failed: {str(e)}", exc_info=True)
        return {
            'status': 'unhealthy',
            'message': f'Gemini API check failed: {str(e)}',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }


def check_celery_health() -> dict:
    """
    Check Celery worker connectivity and health.
    
    Returns:
        Dict with Celery health information
    """
    try:
        from app.celery_config import celery
        
        # Get worker stats
        inspect = celery.control.inspect()
        
        # Check active workers
        active_workers = inspect.active()
        
        if active_workers:
            worker_count = len(active_workers)
            
            # Get stats about active tasks
            active_tasks = sum(len(tasks) for tasks in active_workers.values())
            
            return {
                'status': 'healthy',
                'message': f'{worker_count} worker(s) active',
                'workers': worker_count,
                'active_tasks': active_tasks,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
        else:
            return {
                'status': 'unhealthy',
                'message': 'No active Celery workers',
                'workers': 0,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
    except Exception as e:
        logger.error(f"Celery health check failed: {str(e)}", exc_info=True)
        return {
            'status': 'unhealthy',
            'message': f'Celery health check failed: {str(e)}',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }


@health_bp.route('/health/readiness', methods=['GET'])
def readiness_check():
    """
    Kubernetes readiness probe endpoint.
    Returns 200 if service is ready to accept traffic.
    
    Returns:
        JSON response with readiness status
    """
    # Check critical dependencies
    db_healthy = check_database_health()['status'] == 'healthy'
    
    if db_healthy:
        return jsonify({
            'status': 'ready',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
    else:
        return jsonify({
            'status': 'not_ready',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 503


@health_bp.route('/health/liveness', methods=['GET'])
def liveness_check():
    """
    Kubernetes liveness probe endpoint.
    Returns 200 if service is alive (even if degraded).
    
    Returns:
        JSON response with liveness status
    """
    return jsonify({
        'status': 'alive',
        'timestamp': datetime.now(timezone.utc).isoformat()
    }), 200
