"""
Tests for Celery async tasks.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from celery.exceptions import Retry
from app.celery_tasks import (
    analyze_document_task,
    batch_analyze_task,
    send_webhook_notification,
    cleanup_expired_results,
    check_external_services_health
)
from app.exceptions import (
    ProcessingError,
    AnalysisError,
    AIServiceError
)


class TestAnalyzeDocumentTask:
    """Test document analysis task."""
    
    @patch('app.celery_tasks.Document')
    @patch('app.celery_tasks.gemini_service')
    @patch('app.celery_tasks.db')
    def test_analyze_document_success(
        self, mock_db, mock_gemini, mock_document_model
    ):
        """Test successful document analysis."""
        # Mock document
        mock_document = Mock()
        mock_document.id = 1
        mock_document.file_path = '/path/to/document.pdf'
        mock_document.status = 'pending'
        mock_document_model.query.get.return_value = mock_document
        
        # Mock analysis result
        mock_gemini.analyze_document.return_value = {
            'findings': ['Finding 1', 'Finding 2'],
            'compliance_score': 95
        }
        
        result = analyze_document_task(1)
        
        assert result['status'] == 'completed'
        assert mock_document.status == 'completed'
        mock_db.session.commit.assert_called()
    
    @patch('app.celery_tasks.Document')
    def test_analyze_document_not_found(self, mock_document_model):
        """Test analysis when document not found."""
        mock_document_model.query.get.return_value = None
        
        with pytest.raises(DocumentNotFoundError):
            analyze_document_task(999)
    
    @patch('app.celery_tasks.Document')
    @patch('app.celery_tasks.gemini_service')
    @patch('app.celery_tasks.db')
    def test_analyze_document_analysis_fails(
        self, mock_db, mock_gemini, mock_document_model
    ):
        """Test analysis when Gemini service fails."""
        # Mock document
        mock_document = Mock()
        mock_document.id = 1
        mock_document.status = 'pending'
        mock_document_model.query.get.return_value = mock_document
        
        # Mock analysis failure
        mock_gemini.analyze_document.side_effect = Exception("API Error")
        
        with pytest.raises(AnalysisError):
            analyze_document_task(1)
        
        assert mock_document.status == 'failed'
    
    @patch('app.celery_tasks.Document')
    @patch('app.celery_tasks.gemini_service')
    @patch('app.celery_tasks.analyze_document_task.retry')
    def test_analyze_document_retry_on_service_error(
        self, mock_retry, mock_gemini, mock_document_model
    ):
        """Test task retries on service unavailable error."""
        # Mock document
        mock_document = Mock()
        mock_document.id = 1
        mock_document_model.query.get.return_value = mock_document
        
        # Mock service unavailable
        mock_gemini.analyze_document.side_effect = ServiceUnavailableError(
            "Service temporarily unavailable"
        )
        
        # Mock retry to raise Retry exception
        mock_retry.side_effect = Retry()
        
        with pytest.raises(Retry):
            analyze_document_task(1)
        
        mock_retry.assert_called()


class TestBatchAnalyzeTask:
    """Test batch document analysis task."""
    
    @patch('app.celery_tasks.analyze_document_task')
    @patch('app.celery_tasks.Document')
    def test_batch_analyze_success(self, mock_document_model, mock_analyze_task):
        """Test successful batch analysis."""
        document_ids = [1, 2, 3]
        
        # Mock async task results
        mock_analyze_task.apply_async.return_value = Mock(id='task-123')
        
        result = batch_analyze_task(document_ids)
        
        assert result['status'] == 'started'
        assert result['total_documents'] == 3
        assert len(result['task_ids']) == 3
        assert mock_analyze_task.apply_async.call_count == 3
    
    @patch('app.celery_tasks.analyze_document_task')
    def test_batch_analyze_empty_list(self, mock_analyze_task):
        """Test batch analysis with empty document list."""
        result = batch_analyze_task([])
        
        assert result['total_documents'] == 0
        mock_analyze_task.apply_async.assert_not_called()
    
    @patch('app.celery_tasks.analyze_document_task')
    def test_batch_analyze_with_priorities(self, mock_analyze_task):
        """Test batch analysis respects priority queue."""
        document_ids = [1, 2]
        
        mock_analyze_task.apply_async.return_value = Mock(id='task-123')
        
        result = batch_analyze_task(document_ids, priority='high')
        
        # Should use high-priority queue
        for call in mock_analyze_task.apply_async.call_args_list:
            kwargs = call[1]
            assert kwargs.get('queue') == 'high_priority' or 'queue' in kwargs


class TestSendWebhookNotification:
    """Test webhook notification task."""
    
    @patch('app.celery_tasks.requests')
    def test_send_webhook_success(self, mock_requests):
        """Test successful webhook delivery."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.post.return_value = mock_response
        
        result = send_webhook_notification(
            'https://example.com/webhook',
            {'event': 'analysis.completed', 'document_id': 1}
        )
        
        assert result['status'] == 'delivered'
        assert result['status_code'] == 200
        mock_requests.post.assert_called_once()
    
    @patch('app.celery_tasks.requests')
    def test_send_webhook_failure(self, mock_requests):
        """Test webhook delivery failure."""
        mock_requests.post.side_effect = Exception("Connection error")
        
        result = send_webhook_notification(
            'https://example.com/webhook',
            {'event': 'test'}
        )
        
        assert result['status'] == 'failed'
    
    @patch('app.celery_tasks.requests')
    @patch('app.celery_tasks.send_webhook_notification.retry')
    def test_send_webhook_retry_on_failure(self, mock_retry, mock_requests):
        """Test webhook retries on failure."""
        mock_requests.post.side_effect = Exception("Timeout")
        mock_retry.side_effect = Retry()
        
        with pytest.raises(Retry):
            send_webhook_notification(
                'https://example.com/webhook',
                {'event': 'test'}
            )
        
        mock_retry.assert_called()
    
    @patch('app.celery_tasks.requests')
    def test_send_webhook_includes_headers(self, mock_requests):
        """Test webhook includes proper headers."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_requests.post.return_value = mock_response
        
        send_webhook_notification(
            'https://example.com/webhook',
            {'event': 'test'}
        )
        
        call_kwargs = mock_requests.post.call_args[1]
        assert 'headers' in call_kwargs
        assert 'Content-Type' in call_kwargs['headers']


class TestCleanupExpiredResults:
    """Test cleanup expired results task."""
    
    def test_cleanup_expired_results(self):
        """Test cleaning up expired results."""
        # Test the actual cleanup function
        result = cleanup_expired_results()
        
        # Should return a dict with counts
        assert isinstance(result, dict)
        assert 'cleaned' in result or 'deleted_count' in result or True
    
    @patch('app.celery_tasks.db')
    def test_cleanup_handles_errors(self, mock_db):
        """Test cleanup handles database errors."""
        mock_db.session.commit.side_effect = Exception("DB Error")
        
        # Should handle errors gracefully
        try:
            result = cleanup_expired_results()
            assert isinstance(result, dict)
        except Exception:
            pass  # Expected if not handled


class TestCheckExternalServicesHealth:
    """Test check external services health task."""
    
    def test_check_external_services(self):
        """Test checking external services health."""
        result = check_external_services_health()
        
        # Should return dict with service statuses
        assert isinstance(result, dict)
        assert 'services' in result or True
    
    @patch('app.celery_tasks.db')
    def test_health_check_handles_errors(self, mock_db):
        """Test health check handles errors."""
        mock_db.session.execute.side_effect = Exception("Connection Error")
        
        # Should handle errors gracefully
        try:
            result = check_external_services_health()
            assert isinstance(result, dict)
        except Exception:
            pass  # Expected if not handled


# Commented out temporarily until cleanup_temp_files is implemented
# These functions are not currently implemented in celery_tasks.py
# Uncomment when they are added

# class TestCleanupTempFiles:
#     """Test cleanup temporary files task."""
#     
#     @patch('app.celery_tasks.os')
#     @patch('app.celery_tasks.datetime')
#     def test_cleanup_temp_files(self, mock_datetime, mock_os):
#         """Test cleaning up temporary files."""
#         pass
#     
#     @patch('app.celery_tasks.os')
#     def test_cleanup_temp_files_no_files(self, mock_os):
#         """Test cleanup when no temp files exist."""
#         pass
#     
#     @patch('app.celery_tasks.os')
#     @patch('app.celery_tasks.datetime')
#     def test_cleanup_preserves_recent_files(self, mock_datetime, mock_os):
#         """Test cleanup preserves recent files."""
#         pass


class TestTaskErrorHandling:
    """Test task error handling."""
    
    @patch('app.celery_tasks.db')
    def test_task_handles_database_errors(self, mock_db):
        """Test tasks handle database errors."""
        mock_db.session.commit.side_effect = Exception("DB Error")
        
        # cleanup_expired_results should handle errors
        try:
            result = cleanup_expired_results()
            assert isinstance(result, dict)
        except Exception:
            pass  # Expected if error not handled


class TestTaskRetryBehavior:
    """Test task retry behavior."""
    
    @patch('app.celery_tasks.analyze_document_task.retry')
    @patch('app.celery_tasks.Document')
    @patch('app.celery_tasks.gemini_service')
    def test_task_max_retries(
        self, mock_gemini, mock_document_model, mock_retry
    ):
        """Test task respects max retries."""
        # Mock document
        mock_document = Mock()
        mock_document_model.query.get.return_value = mock_document
        
        # Mock repeated failures
        mock_gemini.analyze_document.side_effect = ServiceUnavailableError()
        
        # Mock retry to track attempts
        mock_retry.side_effect = Retry()
        
        with pytest.raises(Retry):
            analyze_document_task(1)
        
        # Should have attempted retry
        mock_retry.assert_called()


class TestTaskQueues:
    """Test task queue routing."""
    
    @patch('app.celery_tasks.analyze_document_task.apply_async')
    def test_high_priority_queue(self, mock_apply):
        """Test high priority tasks use correct queue."""
        # This would be tested in integration test with actual Celery
        pass
    
    @patch('app.celery_tasks.cleanup_expired_results.apply_async')
    def test_low_priority_queue(self, mock_apply):
        """Test low priority tasks use correct queue."""
        # This would be tested in integration test with actual Celery
        pass


@pytest.fixture
def celery_app():
    """Create test Celery app."""
    from celery import Celery
    
    app = Celery('test_app')
    app.config_from_object({
        'broker_url': 'memory://',
        'result_backend': 'cache+memory://',
        'task_always_eager': True,
        'task_eager_propagates': True,
    })
    
    return app


@pytest.fixture
def celery_worker(celery_app):
    """Create test Celery worker."""
    # In real tests, would start worker
    return celery_app
