"""
Celery configuration for asynchronous task processing in Aletheia AI.
Handles document analysis, batch processing, and long-running operations.
"""
import os
from celery import Celery
from kombu import Queue, Exchange


def make_celery(app_name=__name__):
    """
    Create and configure Celery instance.
    
    Args:
        app_name: Application name for Celery
        
    Returns:
        Configured Celery instance
    """
    # Redis connection URL
    redis_url = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    
    celery_app = Celery(
        app_name,
        broker=redis_url,
        backend=redis_url,
        include=['app.celery_tasks']
    )
    
    # Celery configuration
    celery_app.conf.update(
        # Task settings
        task_serializer='json',
        accept_content=['json'],
        result_serializer='json',
        timezone='UTC',
        enable_utc=True,
        
        # Task execution settings
        task_acks_late=True,  # Acknowledge task after completion
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,  # Get one task at a time
        worker_max_tasks_per_child=1000,  # Restart worker after 1000 tasks
        
        # Task result settings
        result_expires=3600,  # Results expire after 1 hour
        result_persistent=True,
        
        # Task routing
        task_default_queue='default',
        task_default_exchange='default',
        task_default_routing_key='default',
        
        # Define queues
        task_queues=(
            Queue('default', Exchange('default'), routing_key='default'),
            Queue('analysis', Exchange('analysis'), routing_key='analysis.#'),
            Queue('batch', Exchange('batch'), routing_key='batch.#'),
            Queue('notifications', Exchange('notifications'), routing_key='notifications.#'),
        ),
        
        # Task routes
        task_routes={
            'app.celery_tasks.analyze_document_task': {
                'queue': 'analysis',
                'routing_key': 'analysis.document'
            },
            'app.celery_tasks.batch_analyze_task': {
                'queue': 'batch',
                'routing_key': 'batch.analysis'
            },
            'app.celery_tasks.send_webhook_notification': {
                'queue': 'notifications',
                'routing_key': 'notifications.webhook'
            },
        },
        
        # Monitoring and logging
        worker_send_task_events=True,
        task_send_sent_event=True,
        
        # Retry settings
        task_annotations={
            '*': {
                'rate_limit': '100/m',  # Max 100 tasks per minute by default
                'time_limit': 600,  # 10 minutes hard limit
                'soft_time_limit': 540,  # 9 minutes soft limit
            },
            'app.celery_tasks.analyze_document_task': {
                'rate_limit': '50/m',
                'time_limit': 900,  # 15 minutes for analysis
                'soft_time_limit': 840,
            }
        },
        
        # Beat scheduler settings (for periodic tasks)
        beat_schedule={
            'cleanup-expired-results': {
                'task': 'app.celery_tasks.cleanup_expired_results',
                'schedule': 3600.0,  # Run every hour
            },
            'health-check-external-services': {
                'task': 'app.celery_tasks.check_external_services_health',
                'schedule': 300.0,  # Run every 5 minutes
            },
        },
    )
    
    return celery_app


# Create the Celery app instance
celery = make_celery('aletheia')


# Task base class with error handling
class BaseTask(celery.Task):
    """Base task class with exponential backoff retry logic."""
    
    autoretry_for = (Exception,)
    max_retries = 3
    retry_backoff = True  # Enable exponential backoff
    retry_backoff_max = 600  # Max 10 minutes between retries
    retry_jitter = True  # Add random jitter to prevent thundering herd
    
    def retry(self, args=None, kwargs=None, exc=None, **options):
        """
        Retry with exponential backoff: 2^retry_count * 5 seconds.
        Includes jitter to prevent thundering herd problem.
        """
        import logging
        logger = logging.getLogger(__name__)
        
        retry_count = self.request.retries
        # Calculate exponential backoff: 2^retry * 5 seconds, capped at max
        countdown = min((2 ** retry_count) * 5, self.retry_backoff_max)
        
        logger.warning(
            f"Task {self.name} retry {retry_count + 1}/{self.max_retries}, "
            f"waiting {countdown}s. Error: {exc}"
        )
        
        return super().retry(
            args=args,
            kwargs=kwargs,
            exc=exc,
            countdown=countdown,
            **options
        )
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure."""
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f'Task {task_id} ({self.name}) failed permanently: {exc}')
        # Log to monitoring system, send alert, etc.
        
    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success."""
        print(f'Task {task_id} succeeded')
        # Log to monitoring system, update metrics, etc.
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Handle task retry."""
        print(f'Task {task_id} retrying: {exc}')
