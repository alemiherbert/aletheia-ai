"""
Caching layer for Aletheia AI.
Implements Redis-based caching for repeated analyses and expensive operations.
"""
import os
import json
import hashlib
import logging
from typing import Any, Optional, Callable
from functools import wraps

from flask import request
from flask_caching import Cache

logger = logging.getLogger(__name__)


# Cache configuration
cache_config = {
    'CACHE_TYPE': 'redis',
    'CACHE_REDIS_URL': os.environ.get('REDIS_URL', 'redis://localhost:6379/1'),
    'CACHE_DEFAULT_TIMEOUT': 3600,  # 1 hour default
    'CACHE_KEY_PREFIX': 'aletheia:',
    'CACHE_OPTIONS': {
        'socket_connect_timeout': 5,
        'socket_timeout': 5
    }
}

# Create cache instance
cache = Cache(config=cache_config)


def init_cache(app):
    """
    Initialize cache with Flask app.
    
    Args:
        app: Flask application instance
    """
    cache.init_app(app, config=cache_config)
    app.logger.info("Cache initialized successfully with Redis backend")


def generate_cache_key(prefix: str, *args, **kwargs) -> str:
    """
    Generate a unique cache key based on function arguments.
    
    Args:
        prefix: Key prefix (usually function name)
        *args: Function arguments
        **kwargs: Function keyword arguments
        
    Returns:
        Unique cache key string
    """
    # Create a string representation of arguments
    key_parts = [prefix]
    
    # Add positional arguments
    for arg in args:
        if isinstance(arg, (str, int, float, bool)):
            key_parts.append(str(arg))
        else:
            # For complex objects, use JSON representation
            try:
                key_parts.append(json.dumps(arg, sort_keys=True))
            except (TypeError, ValueError):
                key_parts.append(str(arg))
    
    # Add keyword arguments
    for k, v in sorted(kwargs.items()):
        if isinstance(v, (str, int, float, bool)):
            key_parts.append(f"{k}={v}")
        else:
            try:
                key_parts.append(f"{k}={json.dumps(v, sort_keys=True)}")
            except (TypeError, ValueError):
                key_parts.append(f"{k}={str(v)}")
    
    # Create hash of the key
    key_string = ":".join(key_parts)
    key_hash = hashlib.sha256(key_string.encode()).hexdigest()[:16]
    
    return f"{prefix}:{key_hash}"


def cache_analysis_result(timeout: int = 3600):
    """
    Decorator to cache analysis results.
    
    Args:
        timeout: Cache timeout in seconds (default 1 hour)
        
    Returns:
        Decorator function
        
    Example:
        @cache_analysis_result(timeout=7200)
        def analyze_document(document_content):
            # Expensive analysis
            return results
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key = generate_cache_key(func.__name__, *args, **kwargs)
            
            # Try to get from cache
            try:
                cached_result = cache.get(cache_key)
                if cached_result is not None:
                    logger.info(f"Cache hit for {func.__name__}: {cache_key}")
                    return cached_result
            except Exception as e:
                logger.warning(f"Cache get error: {str(e)}")
            
            # Cache miss - execute function
            logger.info(f"Cache miss for {func.__name__}: {cache_key}")
            result = func(*args, **kwargs)
            
            # Store in cache
            try:
                cache.set(cache_key, result, timeout=timeout)
                logger.info(f"Cached result for {func.__name__}: {cache_key}")
            except Exception as e:
                logger.warning(f"Cache set error: {str(e)}")
            
            return result
        
        return wrapper
    return decorator


def cache_document_hash(timeout: int = 86400):
    """
    Decorator to cache results based on document hash.
    Use for caching analysis results by document content.
    
    Args:
        timeout: Cache timeout in seconds (default 24 hours)
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(document_content: str, *args, **kwargs):
            # Generate hash of document content
            doc_hash = hashlib.sha256(document_content.encode()).hexdigest()
            cache_key = f"{func.__name__}:doc:{doc_hash}"
            
            # Include other args in key
            if args or kwargs:
                extra_key = generate_cache_key("", *args, **kwargs)
                cache_key = f"{cache_key}:{extra_key}"
            
            # Try to get from cache
            try:
                cached_result = cache.get(cache_key)
                if cached_result is not None:
                    logger.info(f"Cache hit for document analysis: {doc_hash[:16]}...")
                    return cached_result
            except Exception as e:
                logger.warning(f"Cache get error: {str(e)}")
            
            # Cache miss - execute function
            logger.info(f"Cache miss for document analysis: {doc_hash[:16]}...")
            result = func(document_content, *args, **kwargs)
            
            # Store in cache
            try:
                cache.set(cache_key, result, timeout=timeout)
                logger.info(f"Cached document analysis: {doc_hash[:16]}...")
            except Exception as e:
                logger.warning(f"Cache set error: {str(e)}")
            
            return result
        
        return wrapper
    return decorator


def invalidate_cache(pattern: str = None) -> int:
    """
    Invalidate cache entries matching a pattern.
    
    Args:
        pattern: Redis key pattern (e.g., "analyze_*")
        
    Returns:
        Number of keys deleted
    """
    try:
        if pattern:
            # Get all matching keys
            keys = cache.cache._read_client.keys(f"{cache.config['CACHE_KEY_PREFIX']}{pattern}")
            if keys:
                deleted = cache.cache._write_client.delete(*keys)
                logger.info(f"Invalidated {deleted} cache entries matching {pattern}")
                return deleted
        else:
            # Clear all cache
            cache.clear()
            logger.info("Cleared all cache")
            return -1
    except Exception as e:
        logger.error(f"Cache invalidation error: {str(e)}")
        return 0


def cache_parc_rules(timeout: int = 86400):
    """
    Decorator to cache PARC rules loading.
    Rules don't change often, so cache for 24 hours.
    
    Args:
        timeout: Cache timeout in seconds (default 24 hours)
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(version: str, *args, **kwargs):
            cache_key = f"parc_rules:{version}"
            
            # Try to get from cache
            try:
                cached_result = cache.get(cache_key)
                if cached_result is not None:
                    logger.info(f"Cache hit for PARC rules version {version}")
                    return cached_result
            except Exception as e:
                logger.warning(f"Cache get error: {str(e)}")
            
            # Cache miss - load rules
            logger.info(f"Cache miss for PARC rules version {version}")
            result = func(version, *args, **kwargs)
            
            # Store in cache
            try:
                cache.set(cache_key, result, timeout=timeout)
                logger.info(f"Cached PARC rules version {version}")
            except Exception as e:
                logger.warning(f"Cache set error: {str(e)}")
            
            return result
        
        return wrapper
    return decorator


def get_cache_stats() -> dict:
    """
    Get cache statistics.
    
    Returns:
        Dict with cache statistics
    """
    try:
        info = cache.cache._read_client.info()
        return {
            'connected': True,
            'used_memory': info.get('used_memory_human', 'N/A'),
            'total_keys': info.get('db0', {}).get('keys', 0) if 'db0' in info else 0,
            'hits': info.get('keyspace_hits', 0),
            'misses': info.get('keyspace_misses', 0),
            'hit_rate': (
                info.get('keyspace_hits', 0) / 
                (info.get('keyspace_hits', 0) + info.get('keyspace_misses', 1))
            ) * 100
        }
    except Exception as e:
        logger.error(f"Error getting cache stats: {str(e)}")
        return {
            'connected': False,
            'error': str(e)
        }
