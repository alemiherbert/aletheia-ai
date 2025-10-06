"""
Database models for the Aletheia AI application.
"""
from datetime import datetime, timezone
from enum import Enum
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

from . import db


class UserRole(Enum):
    """User role enumeration."""
    ADMIN = "admin"
    COMPLIANCE_OFFICER = "compliance_officer"
    PROJECT_MANAGER = "project_manager"
    AUDITOR = "auditor"
    VIEWER = "viewer"


class ProjectStatus(Enum):
    """Project status enumeration."""
    DRAFT = "draft"
    ACTIVE = "active"
    UNDER_REVIEW = "under_review"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ReportStatus(Enum):
    """Report processing status enumeration."""
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    ANALYZED = "analyzed"
    FAILED = "failed"


class ComplianceLevel(Enum):
    """Compliance level enumeration."""
    COMPLIANT = "compliant"
    PARTIALLY_COMPLIANT = "partially_compliant"
    NON_COMPLIANT = "non_compliant"
    PENDING = "pending"


class User(db.Model):
    """User model for authentication and authorization."""
    
    __tablename__ = 'users'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    password_history = db.Column(db.JSON, default=list)  # Store last 5 password hashes
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    role = db.Column(db.Enum(UserRole), nullable=False, default=UserRole.VIEWER)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_login = db.Column(db.DateTime)
    
    # Relationships
    projects = db.relationship('Project', backref='owner', lazy='dynamic', cascade='all, delete-orphan')
    audit_logs = db.relationship('AuditLog', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        """
        Hash and set user password with password reuse prevention.
        
        Raises:
            ValueError: If password is being reused from history
        """
        # Check against password history (last 5 passwords)
        history = self.password_history or []
        for old_hash in history[-5:]:
            if check_password_hash(old_hash, password):
                raise ValueError("Cannot reuse recent passwords. Please choose a different password.")
        
        # Save current password to history before updating
        if self.password_hash:
            history = list(history)  # Ensure it's a list
            history.append(self.password_hash)
            self.password_history = history[-5:]  # Keep only last 5
        
        # Set new password
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check if provided password matches hash."""
        if password is None:
            return False
        return check_password_hash(self.password_hash, password)
    
    @property
    def full_name(self):
        """Get user's full name."""
        return f"{self.first_name} {self.last_name}"
    
    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary."""
        data = {
            'id': self.id,
            'email': self.email,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': self.full_name,
            'role': self.role.value,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }
        return data
    
    def __repr__(self):
        return f'<User {self.username}>'


class Project(db.Model):
    """Project model for mining exploration projects."""
    
    __tablename__ = 'projects'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    project_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    status = db.Column(db.Enum(ProjectStatus), nullable=False, default=ProjectStatus.DRAFT)
    mineral_type = db.Column(db.String(100))  # e.g., "gold", "copper", "diamond"
    location = db.Column(db.String(200))  # Geographic location
    owner_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    reports = db.relationship('Report', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    compliance_results = db.relationship('ComplianceResult', backref='project', lazy='dynamic')
    
    # Composite indexes for common query patterns
    __table_args__ = (
        db.Index('idx_project_status_created', 'status', 'created_at'),
        db.Index('idx_project_owner_status', 'owner_id', 'status'),
    )
    
    def to_dict(self):
        """Convert project to dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'project_code': self.project_code,
            'status': self.status.value,
            'mineral_type': self.mineral_type,
            'location': self.location,
            'owner_id': self.owner_id,
            'owner_name': self.owner.full_name if self.owner else None,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'report_count': self.reports.count(),
            'latest_compliance': self.get_latest_compliance_status()
        }
    
    def get_latest_compliance_status(self):
        """Get the latest compliance result for this project."""
        latest = self.compliance_results.order_by(ComplianceResult.created_at.desc()).first()
        if latest:
            return {
                'level': latest.compliance_level.value,
                'score': latest.overall_score,
                'date': latest.created_at.isoformat()
            }
        return None
    
    def __repr__(self):
        return f'<Project {self.project_code}>'


class Report(db.Model):
    """Report model for uploaded mining reports."""
    
    __tablename__ = 'reports'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = db.Column(db.String(200), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)  # Size in bytes
    mime_type = db.Column(db.String(100))
    status = db.Column(db.Enum(ReportStatus), nullable=False, default=ReportStatus.UPLOADED)
    project_id = db.Column(db.String(36), db.ForeignKey('projects.id'), nullable=False)
    uploaded_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    processed_at = db.Column(db.DateTime)
    
    # Text extraction and processing
    extracted_text = db.Column(db.Text)
    page_count = db.Column(db.Integer)
    processing_notes = db.Column(db.Text)
    
    # Relationships
    uploader = db.relationship('User', backref='uploaded_reports')
    
    # Composite indexes for common query patterns
    __table_args__ = (
        db.Index('idx_report_project_status', 'project_id', 'status'),
        db.Index('idx_report_created_at', 'created_at'),
        db.Index('idx_report_status_created', 'status', 'created_at'),
    )
    compliance_results = db.relationship('ComplianceResult', backref='report', lazy='dynamic')
    
    def to_dict(self):
        """Convert report to dictionary."""
        return {
            'id': self.id,
            'title': self.title,
            'filename': self.filename,
            'file_size': self.file_size,
            'mime_type': self.mime_type,
            'status': self.status.value,
            'project_id': self.project_id,
            'project_name': self.project.name if self.project else None,
            'uploaded_by': self.uploaded_by,
            'uploader_name': self.uploader.full_name if self.uploader else None,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None,
            'page_count': self.page_count,
            'processing_notes': self.processing_notes,
            'latest_compliance': self.get_latest_compliance()
        }
    
    def get_latest_compliance(self):
        """Get the latest compliance result for this report."""
        latest = self.compliance_results.order_by(ComplianceResult.created_at.desc()).first()
        if latest:
            return {
                'level': latest.compliance_level.value,
                'score': latest.overall_score,
                'date': latest.created_at.isoformat()
            }
        return None
    
    def __repr__(self):
        return f'<Report {self.filename}>'


class ComplianceResult(db.Model):
    """Compliance analysis results model."""
    
    __tablename__ = 'compliance_results'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = db.Column(db.String(36), db.ForeignKey('projects.id'), nullable=False)
    report_id = db.Column(db.String(36), db.ForeignKey('reports.id'), nullable=False)
    parc_version = db.Column(db.String(10), nullable=False, default='2023')
    
    # Overall compliance metrics
    overall_score = db.Column(db.Float, nullable=False)  # 0-100 score
    compliance_level = db.Column(db.Enum(ComplianceLevel), nullable=False)
    total_rules_checked = db.Column(db.Integer, nullable=False)
    rules_passed = db.Column(db.Integer, nullable=False)
    rules_failed = db.Column(db.Integer, nullable=False)
    critical_failures = db.Column(db.Integer, default=0)
    
    # Analysis metadata
    analysis_duration = db.Column(db.Float)  # Time in seconds
    ai_model_version = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    analyzed_by = db.Column(db.String(36), db.ForeignKey('users.id'))
    
    # Detailed results (JSON)
    detailed_results = db.Column(db.JSON)  # Store detailed rule-by-rule results
    recommendations = db.Column(db.JSON)  # AI-generated recommendations
    
    # Relationships
    analyzer = db.relationship('User')
    rule_results = db.relationship('RuleResult', backref='compliance_result', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        """Convert compliance result to dictionary."""
        return {
            'id': self.id,
            'project_id': self.project_id,
            'report_id': self.report_id,
            'parc_version': self.parc_version,
            'overall_score': self.overall_score,
            'compliance_level': self.compliance_level.value,
            'total_rules_checked': self.total_rules_checked,
            'rules_passed': self.rules_passed,
            'rules_failed': self.rules_failed,
            'critical_failures': self.critical_failures,
            'analysis_duration': self.analysis_duration,
            'ai_model_version': self.ai_model_version,
            'created_at': self.created_at.isoformat(),
            'analyzed_by': self.analyzed_by,
            'analyzer_name': self.analyzer.full_name if self.analyzer else 'System',
            'detailed_results': self.detailed_results,
            'recommendations': self.recommendations
        }
    
    def __repr__(self):
        return f'<ComplianceResult {self.overall_score}% - {self.compliance_level.value}>'


class RuleResult(db.Model):
    """Individual PARC rule compliance results."""
    
    __tablename__ = 'rule_results'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    compliance_result_id = db.Column(db.String(36), db.ForeignKey('compliance_results.id'), nullable=False)
    rule_id = db.Column(db.String(50), nullable=False)  # e.g., "PARC-COMP-001"
    rule_description = db.Column(db.Text, nullable=False)
    
    # Rule evaluation results
    passed = db.Column(db.Boolean, nullable=False)
    score = db.Column(db.Float, nullable=False)  # Individual rule score
    weight = db.Column(db.Integer, nullable=False)  # Rule importance weight
    criticality = db.Column(db.String(20), nullable=False)  # critical, major, minor
    
    # Evidence and analysis
    evidence_found = db.Column(db.Text)  # Text snippets that support/contradict compliance
    evidence_location = db.Column(db.String(200))  # Page/section where evidence was found
    ai_confidence = db.Column(db.Float)  # AI confidence in the result (0-1)
    failure_reason = db.Column(db.Text)  # Why the rule failed (if it did)
    recommendations = db.Column(db.Text)  # Specific recommendations for this rule
    
    def to_dict(self):
        """Convert rule result to dictionary."""
        return {
            'id': self.id,
            'rule_id': self.rule_id,
            'rule_description': self.rule_description,
            'passed': self.passed,
            'score': self.score,
            'weight': self.weight,
            'criticality': self.criticality,
            'evidence_found': self.evidence_found,
            'evidence_location': self.evidence_location,
            'ai_confidence': self.ai_confidence,
            'failure_reason': self.failure_reason,
            'recommendations': self.recommendations
        }
    
    def __repr__(self):
        return f'<RuleResult {self.rule_id}: {"PASS" if self.passed else "FAIL"}>'


class AuditLog(db.Model):
    """Audit log for tracking system activities."""
    
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'))
    action = db.Column(db.String(100), nullable=False)  # e.g., "upload_report", "run_compliance_check"
    resource_type = db.Column(db.String(50))  # e.g., "project", "report", "user"
    resource_id = db.Column(db.String(36))  # ID of the affected resource
    details = db.Column(db.JSON)  # Additional details about the action
    ip_address = db.Column(db.String(45))  # IPv4/IPv6 address
    user_agent = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    def to_dict(self):
        """Convert audit log to dictionary."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'username': self.user.username if self.user else 'System',
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'details': self.details,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'created_at': self.created_at.isoformat()
        }
    
    def __repr__(self):
        return f'<AuditLog {self.action} by {self.user.username if self.user else "System"}>'