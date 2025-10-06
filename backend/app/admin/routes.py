"""
Admin dashboard routes.
Provides system monitoring and management endpoints.
"""
from flask import jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func, desc, text
from datetime import datetime, timezone, timedelta
import psutil
import os

from . import admin_bp
from .. import db
from ..models import User, Project, Report, ComplianceResult, UserRole
from ..utils.decorators import require_role
from ..utils.metrics import MetricsCollector

# Initialize metrics collector
metrics = MetricsCollector()


@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_dashboard():
    """
    Get admin dashboard overview.
    
    Returns system statistics and health information.
    """
    try:
        # Get user statistics
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        users_by_role = db.session.query(
            User.role,
            func.count(User.id)
        ).group_by(User.role).all()
        
        # Get project statistics
        total_projects = Project.query.count()
        projects_by_status = db.session.query(
            Project.status,
            func.count(Project.id)
        ).group_by(Project.status).all()
        
        # Get report statistics
        total_reports = Report.query.count()
        reports_by_status = db.session.query(
            Report.status,
            func.count(Report.id)
        ).group_by(Report.status).all()
        
        # Get compliance statistics
        total_results = ComplianceResult.query.count()
        recent_analyses = ComplianceResult.query.order_by(
            desc(ComplianceResult.created_at)
        ).limit(10).all()
        
        # Get system metrics
        system_metrics = {
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_percent': psutil.disk_usage('/').percent,
            'process_count': len(psutil.pids())
        }
        
        return jsonify({
            'users': {
                'total': total_users,
                'active': active_users,
                'by_role': {role: count for role, count in users_by_role}
            },
            'projects': {
                'total': total_projects,
                'by_status': {str(status): count for status, count in projects_by_status}
            },
            'reports': {
                'total': total_reports,
                'by_status': {str(status): count for status, count in reports_by_status}
            },
            'compliance': {
                'total_results': total_results,
                'recent_analyses': len(recent_analyses)
            },
            'system': system_metrics,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Dashboard fetch failed',
            'message': str(e)
        }), 500


@admin_bp.route('/system/metrics', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_system_metrics():
    """
    Get detailed system metrics.
    
    Returns CPU, memory, disk, and network statistics.
    """
    try:
        # CPU metrics
        cpu_metrics = {
            'percent': psutil.cpu_percent(interval=1),
            'count': psutil.cpu_count(),
            'count_logical': psutil.cpu_count(logical=True),
            'freq': psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None
        }
        
        # Memory metrics
        memory = psutil.virtual_memory()
        memory_metrics = {
            'total': memory.total,
            'available': memory.available,
            'used': memory.used,
            'percent': memory.percent
        }
        
        # Disk metrics
        disk = psutil.disk_usage('/')
        disk_metrics = {
            'total': disk.total,
            'used': disk.used,
            'free': disk.free,
            'percent': disk.percent
        }
        
        # Network metrics
        network = psutil.net_io_counters()
        network_metrics = {
            'bytes_sent': network.bytes_sent,
            'bytes_recv': network.bytes_recv,
            'packets_sent': network.packets_sent,
            'packets_recv': network.packets_recv
        }
        
        # Process metrics
        process = psutil.Process(os.getpid())
        process_metrics = {
            'cpu_percent': process.cpu_percent(),
            'memory_percent': process.memory_percent(),
            'num_threads': process.num_threads(),
            'num_fds': process.num_fds() if hasattr(process, 'num_fds') else None,
            'create_time': datetime.fromtimestamp(process.create_time()).isoformat()
        }
        
        return jsonify({
            'cpu': cpu_metrics,
            'memory': memory_metrics,
            'disk': disk_metrics,
            'network': network_metrics,
            'process': process_metrics,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Metrics fetch failed',
            'message': str(e)
        }), 500


@admin_bp.route('/tasks/status', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_task_status():
    """
    Get Celery task status and queue information.
    
    Returns active tasks, queue lengths, and worker status.
    """
    try:
        from ..celery_config import celery
        
        # Get Celery inspector
        inspect = celery.control.inspect()
        
        # Get active tasks
        active_tasks = inspect.active()
        
        # Get scheduled tasks
        scheduled_tasks = inspect.scheduled()
        
        # Get registered tasks
        registered_tasks = inspect.registered()
        
        # Get worker stats
        stats = inspect.stats()
        
        return jsonify({
            'active_tasks': active_tasks or {},
            'scheduled_tasks': scheduled_tasks or {},
            'registered_tasks': registered_tasks or {},
            'worker_stats': stats or {},
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Task status fetch failed',
            'message': str(e),
            'note': 'Celery workers may not be running'
        }), 500


@admin_bp.route('/database/stats', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_database_stats():
    """
    Get database statistics.
    
    Returns table sizes, row counts, and connection information.
    """
    try:
        # Get table row counts
        tables = {
            'users': User.query.count(),
            'projects': Project.query.count(),
            'reports': Report.query.count(),
            'compliance_results': ComplianceResult.query.count()
        }
        
        # Get database size (PostgreSQL specific)
        try:
            db_size_query = text("SELECT pg_database_size(current_database())")
            db_size = db.session.execute(db_size_query).scalar()
        except Exception:
            db_size = None
        
        # Get active connections (PostgreSQL specific)
        try:
            connections_query = text("""
                SELECT count(*) 
                FROM pg_stat_activity 
                WHERE datname = current_database()
            """)
            active_connections = db.session.execute(connections_query).scalar()
        except Exception:
            active_connections = None
        
        return jsonify({
            'tables': tables,
            'database_size': db_size,
            'active_connections': active_connections,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Database stats fetch failed',
            'message': str(e)
        }), 500


@admin_bp.route('/logs/recent', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_recent_logs():
    """
    Get recent application logs.
    
    Query parameters:
    - lines: Number of log lines to return (default: 100, max: 1000)
    - level: Filter by log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    try:
        lines = min(int(request.args.get('lines', 100)), 1000)
        level = request.args.get('level', '').upper()
        
        # Read log file
        log_file = 'logs/aletheia.log'
        if not os.path.exists(log_file):
            return jsonify({
                'logs': [],
                'message': 'Log file not found'
            }), 200
        
        # Read last N lines
        with open(log_file, 'r') as f:
            all_lines = f.readlines()
            recent_lines = all_lines[-lines:]
        
        # Filter by level if specified
        if level:
            recent_lines = [line for line in recent_lines if level in line]
        
        return jsonify({
            'logs': recent_lines,
            'count': len(recent_lines),
            'level_filter': level if level else 'all',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Log fetch failed',
            'message': str(e)
        }), 500


@admin_bp.route('/cache/stats', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_cache_stats():
    """
    Get cache statistics.
    
    Returns Redis connection info and cache metrics.
    """
    try:
        from ..utils.caching import cache, get_cache_stats
        
        cache_stats = get_cache_stats()
        
        return jsonify({
            'stats': cache_stats,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Cache stats fetch failed',
            'message': str(e)
        }), 500


@admin_bp.route('/cache/clear', methods=['POST'])
@jwt_required()
@require_role(UserRole.ADMIN)
def clear_cache():
    """
    Clear application cache.
    
    Request body:
    - pattern: Optional pattern to match keys (e.g., "analysis:*")
    """
    try:
        from ..utils.caching import cache, invalidate_cache
        
        data = request.get_json() or {}
        pattern = data.get('pattern', '*')
        
        # Clear cache
        cleared = invalidate_cache(pattern)
        
        return jsonify({
            'message': 'Cache cleared successfully',
            'pattern': pattern,
            'keys_cleared': cleared,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Cache clear failed',
            'message': str(e)
        }), 500


@admin_bp.route('/circuit-breakers', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_circuit_breakers():
    """
    Get circuit breaker status.
    
    Returns status of all registered circuit breakers.
    """
    try:
        from ..utils.circuit_breaker import get_all_circuit_breakers_status
        
        breakers = get_all_circuit_breakers_status()
        
        return jsonify({
            'circuit_breakers': breakers,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Circuit breaker status fetch failed',
            'message': str(e)
        }), 500


@admin_bp.route('/circuit-breakers/<name>/reset', methods=['POST'])
@jwt_required()
@require_role(UserRole.ADMIN)
def reset_circuit_breaker(name):
    """
    Reset a specific circuit breaker.
    
    Forces the circuit breaker back to closed state.
    """
    try:
        from ..utils.circuit_breaker import reset_circuit_breaker
        
        success = reset_circuit_breaker(name)
        
        if success:
            return jsonify({
                'message': f'Circuit breaker {name} reset successfully',
                'timestamp': datetime.now(timezone.utc).isoformat()
            }), 200
        else:
            return jsonify({
                'error': 'Circuit breaker not found',
                'message': f'No circuit breaker found with name: {name}'
            }), 404
            
    except Exception as e:
        return jsonify({
            'error': 'Circuit breaker reset failed',
            'message': str(e)
        }), 500


@admin_bp.route('/activity/recent', methods=['GET'])
@jwt_required()
@require_role(UserRole.ADMIN)
def get_recent_activity():
    """
    Get recent system activity.
    
    Query parameters:
    - hours: Number of hours to look back (default: 24)
    - limit: Maximum number of activities (default: 50, max: 200)
    """
    try:
        hours = int(request.args.get('hours', 24))
        limit = min(int(request.args.get('limit', 50)), 200)
        
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)
        
        # Get recent projects
        recent_projects = Project.query.filter(
            Project.created_at >= cutoff_time
        ).order_by(desc(Project.created_at)).limit(limit).all()
        
        # Get recent reports
        recent_reports = Report.query.filter(
            Report.created_at >= cutoff_time
        ).order_by(desc(Report.created_at)).limit(limit).all()
        
        # Get recent analyses
        recent_analyses = ComplianceResult.query.filter(
            ComplianceResult.created_at >= cutoff_time
        ).order_by(desc(ComplianceResult.created_at)).limit(limit).all()
        
        # Get recent user logins
        recent_logins = User.query.filter(
            User.last_login >= cutoff_time
        ).order_by(desc(User.last_login)).limit(limit).all()
        
        return jsonify({
            'activity': {
                'projects_created': len(recent_projects),
                'reports_uploaded': len(recent_reports),
                'analyses_performed': len(recent_analyses),
                'user_logins': len(recent_logins)
            },
            'recent_projects': [p.to_dict() for p in recent_projects[:10]],
            'recent_reports': [r.to_dict() for r in recent_reports[:10]],
            'recent_analyses': [a.to_dict() for a in recent_analyses[:10]],
            'timeframe_hours': hours,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Activity fetch failed',
            'message': str(e)
        }), 500
