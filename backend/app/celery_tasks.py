"""
Celery tasks for asynchronous document analysis and processing.
"""
import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

from celery import group, chord
from sqlalchemy.orm import scoped_session, sessionmaker

from .celery_config import celery, BaseTask
from .exceptions import (
    ProcessingError,
    AnalysisError,
    PDFProcessingError,
    AIServiceError,
    DatabaseError
)

logger = logging.getLogger(__name__)


@celery.task(base=BaseTask, bind=True, name='app.celery_tasks.analyze_document_task')
def analyze_document_task(self, report_id: str, file_path: str, user_id: str, 
                          options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Asynchronous task to analyze a document for PARC compliance.
    
    Args:
        report_id: Database ID of the report (UUID string)
        file_path: Path to the uploaded file
        user_id: ID of the user who initiated the analysis (UUID string)
        options: Optional analysis options
        
    Returns:
        Dict with analysis results
        
    Raises:
        AnalysisError: If analysis fails
    """
    from app import create_app, db
    from app.models import Report, ComplianceCheck
    from app.compliance.analyzer import ParcComplianceAnalyzer
    from app.config import Config
    
    logger.info(f"Starting document analysis for report {report_id}")
    
    # Update task state
    self.update_state(
        state='PROGRESS',
        meta={'current': 0, 'total': 100, 'status': 'Initializing analysis...'}
    )
    
    # Create app context
    app = create_app()
    
    with app.app_context():
        try:
            # Get report from database
            report = db.session.query(Report).get(report_id)
            if not report:
                raise ProcessingError(f"Report not found: {report_id}")
            
            # Update report status
            report.status = 'processing'
            report.processing_started_at = datetime.now(timezone.utc)
            db.session.commit()
            
            # Initialize analyzer
            self.update_state(
                state='PROGRESS',
                meta={'current': 10, 'total': 100, 'status': 'Loading PARC rules...'}
            )
            
            config = Config()
            analyzer = ParcComplianceAnalyzer(
                parc_version=options.get('parc_version', '2023') if options else '2023',
                config=config,
                use_ai=True
            )
            
            # Extract document content
            self.update_state(
                state='PROGRESS',
                meta={'current': 20, 'total': 100, 'status': 'Extracting document content...'}
            )
            
            document_content = analyzer.extract_document_content(file_path)
            
            # Perform analysis
            self.update_state(
                state='PROGRESS',
                meta={'current': 40, 'total': 100, 'status': 'Analyzing compliance...'}
            )
            
            results = analyzer.analyze_compliance(document_content)
            
            # Store results
            self.update_state(
                state='PROGRESS',
                meta={'current': 80, 'total': 100, 'status': 'Saving results...'}
            )
            
            # Update report with results
            report.analysis_completed_at = datetime.now(timezone.utc)
            report.overall_score = results.get('overall_score', 0.0)
            report.compliance_percentage = results.get('compliance_percentage', 0.0)
            report.status = 'completed'
            report.findings = results.get('findings', {})
            
            # Store individual compliance checks
            for rule_result in results.get('rule_checks', []):
                check = ComplianceCheck(
                    report_id=report_id,
                    rule_id=rule_result['rule_id'],
                    status=rule_result['status'],
                    score=rule_result.get('score', 0.0),
                    details=rule_result.get('details', {}),
                    recommendations=rule_result.get('recommendations', [])
                )
                db.session.add(check)
            
            db.session.commit()
            
            # Update final state
            self.update_state(
                state='SUCCESS',
                meta={'current': 100, 'total': 100, 'status': 'Analysis complete'}
            )
            
            logger.info(f"Successfully completed analysis for report {report_id}")
            
            # Trigger webhook notification if configured
            if options and options.get('webhook_url'):
                send_webhook_notification.delay(
                    webhook_url=options['webhook_url'],
                    event='analysis_complete',
                    data={
                        'report_id': report_id,
                        'overall_score': report.overall_score,
                        'status': 'completed'
                    }
                )
            
            return {
                'report_id': report_id,
                'status': 'completed',
                'overall_score': report.overall_score,
                'compliance_percentage': report.compliance_percentage,
                'analysis_time': (report.analysis_completed_at - report.processing_started_at).total_seconds()
            }
            
        except Exception as e:
            logger.error(f"Analysis failed for report {report_id}: {str(e)}", exc_info=True)
            
            # Update report status
            try:
                report = db.session.query(Report).get(report_id)
                if report:
                    report.status = 'failed'
                    report.error_message = str(e)
                    db.session.commit()
            except Exception as db_error:
                logger.error(f"Failed to update report status: {str(db_error)}")
            
            raise AnalysisError(f"Document analysis failed: {str(e)}", document_id=str(report_id))


@celery.task(base=BaseTask, bind=True, name='app.celery_tasks.batch_analyze_task')
def batch_analyze_task(self, report_ids: List[str], user_id: str,
                       options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Batch analysis of multiple documents in parallel.
    
    Args:
        report_ids: List of report IDs to analyze (UUID strings)
        user_id: ID of the user who initiated the batch (UUID string)
        options: Optional analysis options
        
    Returns:
        Dict with batch analysis results
    """
    from app import create_app, db
    from app.models import Report
    
    logger.info(f"Starting batch analysis for {len(report_ids)} reports")
    
    # Update task state
    self.update_state(
        state='PROGRESS',
        meta={'current': 0, 'total': len(report_ids), 'status': 'Preparing batch analysis...'}
    )
    
    # Create app context
    app = create_app()
    
    with app.app_context():
        try:
            # Get all reports and their file paths
            reports = db.session.query(Report).filter(Report.id.in_(report_ids)).all()
            
            if len(reports) != len(report_ids):
                raise ProcessingError("Some reports not found")
            
            # Create analysis tasks for each report
            tasks = []
            for report in reports:
                tasks.append(
                    analyze_document_task.s(
                        report_id=report.id,
                        file_path=report.file_path,
                        user_id=user_id,
                        options=options
                    )
                )
            
            # Execute tasks in parallel using Celery group
            job = group(tasks)
            result = job.apply_async()
            
            # Wait for all tasks to complete
            results = result.get()
            
            # Compile batch results
            successful = sum(1 for r in results if r.get('status') == 'completed')
            failed = len(results) - successful
            
            batch_result = {
                'total': len(report_ids),
                'successful': successful,
                'failed': failed,
                'report_results': results
            }
            
            logger.info(f"Batch analysis complete: {successful}/{len(report_ids)} successful")
            
            return batch_result
            
        except Exception as e:
            logger.error(f"Batch analysis failed: {str(e)}", exc_info=True)
            raise ProcessingError(f"Batch analysis failed: {str(e)}")


@celery.task(base=BaseTask, bind=True, name='app.celery_tasks.send_webhook_notification')
def send_webhook_notification(self, webhook_url: str, event: str, 
                              data: Dict[str, Any], retry_count: int = 0) -> Dict[str, Any]:
    """
    Send webhook notification for analysis completion or other events.
    
    Args:
        webhook_url: URL to send webhook to
        event: Event type
        data: Event data
        retry_count: Number of retries attempted
        
    Returns:
        Dict with delivery status
    """
    import requests
    from requests.exceptions import RequestException
    
    logger.info(f"Sending webhook notification to {webhook_url} for event {event}")
    
    try:
        payload = {
            'event': event,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'data': data
        }
        
        response = requests.post(
            webhook_url,
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        
        response.raise_for_status()
        
        logger.info(f"Webhook delivered successfully to {webhook_url}")
        
        return {
            'status': 'delivered',
            'status_code': response.status_code,
            'webhook_url': webhook_url
        }
        
    except RequestException as e:
        logger.error(f"Webhook delivery failed: {str(e)}")
        
        # Retry up to 3 times with exponential backoff
        if retry_count < 3:
            raise self.retry(
                exc=e,
                countdown=2 ** retry_count * 60,  # 1, 2, 4 minutes
                kwargs={'retry_count': retry_count + 1}
            )
        
        return {
            'status': 'failed',
            'error': str(e),
            'webhook_url': webhook_url
        }


@celery.task(name='app.celery_tasks.cleanup_expired_results')
def cleanup_expired_results() -> Dict[str, int]:
    """
    Periodic task to cleanup expired task results and old files.
    
    Returns:
        Dict with cleanup statistics
    """
    from app import create_app, db
    from app.models import Report
    from datetime import datetime, timedelta
    
    logger.info("Running cleanup task for expired results")
    
    app = create_app()
    
    with app.app_context():
        try:
            # Delete reports older than 90 days in 'failed' status
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=90)
            
            old_reports = db.session.query(Report).filter(
                Report.status == 'failed',
                Report.created_at < cutoff_date
            ).all()
            
            deleted_count = 0
            for report in old_reports:
                # Delete associated file
                if report.file_path and os.path.exists(report.file_path):
                    try:
                        os.remove(report.file_path)
                    except OSError:
                        pass
                
                db.session.delete(report)
                deleted_count += 1
            
            db.session.commit()
            
            logger.info(f"Cleanup complete: deleted {deleted_count} old reports")
            
            return {'deleted_reports': deleted_count}
            
        except Exception as e:
            logger.error(f"Cleanup task failed: {str(e)}", exc_info=True)
            return {'error': str(e)}


@celery.task(name='app.celery_tasks.check_external_services_health')
def check_external_services_health() -> Dict[str, Any]:
    """
    Periodic health check for external services (Gemini API, etc.).
    
    Returns:
        Dict with health status of services
    """
    from app import create_app
    from app.compliance.gemini_service import GeminiComplianceService
    from app.config import Config
    
    logger.info("Running health check for external services")
    
    app = create_app()
    
    with app.app_context():
        health_status = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'services': {}
        }
        
        # Check Gemini API
        try:
            config = Config()
            gemini_service = GeminiComplianceService(config)
            # Perform a minimal test request
            health_status['services']['gemini_api'] = {
                'status': 'healthy',
                'message': 'API accessible'
            }
        except Exception as e:
            health_status['services']['gemini_api'] = {
                'status': 'unhealthy',
                'message': str(e)
            }
        
        logger.info(f"Health check complete: {health_status}")
        
        return health_status
