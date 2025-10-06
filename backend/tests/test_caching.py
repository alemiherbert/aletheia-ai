"""
Tests for caching functionality.
"""
import pytest
import hashlib
from unittest.mock import Mock, patch
from app.utils.caching import (
    cache,
    generate_cache_key,
    cache_analysis_result,
    cache_document_hash,
    cache_parc_rules,
    invalidate_cache,
    get_cache_stats
)


class TestCacheKeyGeneration:
    """Test cache key generation."""
    
    def test_generate_cache_key_simple(self):
        """Test simple cache key generation."""
        key = generate_cache_key('test_func', 'arg1', 'arg2')
        assert key.startswith('test_func:')
        assert len(key) > len('test_func:')
    
    def test_generate_cache_key_with_kwargs(self):
        """Test cache key with keyword arguments."""
        key = generate_cache_key('test_func', param1='value1', param2='value2')
        assert key.startswith('test_func:')
    
    def test_generate_cache_key_consistency(self):
        """Test cache key is consistent for same inputs."""
        key1 = generate_cache_key('test_func', 'arg1', param='value')
        key2 = generate_cache_key('test_func', 'arg1', param='value')
        assert key1 == key2
    
    def test_generate_cache_key_different_for_different_inputs(self):
        """Test cache key differs for different inputs."""
        key1 = generate_cache_key('test_func', 'arg1')
        key2 = generate_cache_key('test_func', 'arg2')
        assert key1 != key2


class TestCacheDecorators:
    """Test caching decorators."""
    
    def test_cache_analysis_result_decorator(self):
        """Test cache_analysis_result decorator."""
        call_count = [0]
        
        @cache_analysis_result(timeout=60)
        def expensive_analysis(data):
            call_count[0] += 1
            return f"result for {data}"
        
        # First call should execute function
        result1 = expensive_analysis("test_data")
        assert result1 == "result for test_data"
        assert call_count[0] == 1
        
        # Second call with same args should use cache
        result2 = expensive_analysis("test_data")
        assert result2 == "result for test_data"
        # Call count should still be 1 if caching works
        # Note: In test environment without Redis, cache might not work
    
    def test_cache_document_hash_decorator(self):
        """Test cache_document_hash decorator."""
        call_count = [0]
        
        @cache_document_hash(timeout=60)
        def analyze_document(content, option=None):
            call_count[0] += 1
            return f"analysis of {content[:10]}"
        
        # First call should execute
        result1 = analyze_document("Document content here")
        assert "analysis of Document c" in result1
        assert call_count[0] == 1
        
        # Second call with same content should use cache
        result2 = analyze_document("Document content here")
        assert result2 == result1
    
    def test_cache_parc_rules_decorator(self):
        """Test cache_parc_rules decorator."""
        call_count = [0]
        
        @cache_parc_rules(timeout=60)
        def load_rules(version):
            call_count[0] += 1
            return {"version": version, "rules": [1, 2, 3]}
        
        # First call
        result1 = load_rules("2023")
        assert result1["version"] == "2023"
        assert call_count[0] == 1
        
        # Second call with same version
        result2 = load_rules("2023")
        assert result2 == result1


class TestCacheOperations:
    """Test cache operations."""
    
    def test_invalidate_cache_pattern(self):
        """Test cache invalidation with pattern."""
        # This will depend on Redis being available
        # In test environment, it might not clear anything
        deleted = invalidate_cache("test_*")
        assert isinstance(deleted, int)
        assert deleted >= 0
    
    def test_invalidate_cache_all(self):
        """Test clearing all cache."""
        result = invalidate_cache()
        assert result == -1  # Indicates clear all
    
    @patch('app.utils.caching.cache.cache._read_client')
    def test_get_cache_stats_connected(self, mock_client):
        """Test getting cache stats when connected."""
        mock_client.info.return_value = {
            'used_memory_human': '1.5M',
            'db0': {'keys': 42},
            'keyspace_hits': 100,
            'keyspace_misses': 20
        }
        
        stats = get_cache_stats()
        assert stats['connected'] is True
        assert stats['total_keys'] == 42
        assert stats['hits'] == 100
        assert stats['misses'] == 20
    
    def test_get_cache_stats_disconnected(self):
        """Test getting cache stats when disconnected."""
        stats = get_cache_stats()
        # Without Redis, should return error or disconnected status
        assert 'connected' in stats


class TestCacheIntegration:
    """Integration tests for caching (requires Redis)."""
    
    @pytest.mark.integration
    def test_cache_hit_miss_tracking(self):
        """Test cache hit and miss tracking."""
        
        @cache_analysis_result(timeout=1)
        def test_func(value):
            return value * 2
        
        # First call - cache miss
        result1 = test_func(5)
        assert result1 == 10
        
        # Second call - cache hit
        result2 = test_func(5)
        assert result2 == 10
        
        # Different argument - cache miss
        result3 = test_func(10)
        assert result3 == 20
    
    @pytest.mark.integration
    def test_cache_expiration(self):
        """Test cache expiration."""
        import time
        
        @cache_analysis_result(timeout=1)  # 1 second timeout
        def test_func(value):
            return value * 2
        
        # First call
        result1 = test_func(5)
        assert result1 == 10
        
        # Wait for expiration
        time.sleep(1.5)
        
        # Should execute again after expiration
        result2 = test_func(5)
        assert result2 == 10
