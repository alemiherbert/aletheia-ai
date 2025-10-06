"""
Comprehensive unit tests for all database models.
"""
import pytest
from datetime import datetime, timedelta
import uuid
from sqlalchemy.exc import IntegrityError
from app.models import User, Project, Report, ComplianceResult, RuleResult, AuditLog
from app.models import UserRole, ProjectStatus, ReportStatus, ComplianceLevel
from tests.conftest import create_test_user, create_test_project, create_test_report


@pytest.mark.models
class TestUser:
    """Comprehensive test cases for User model."""
    
    def test_create_user_with_all_fields(self, clean_db):
        """Test user creation with all valid fields."""
        user = User(
            email='test@example.com',
            username='testuser',
            first_name='Test',
            last_name='User',
            role=UserRole.COMPLIANCE_OFFICER
        )
        user.set_password('password123')
        
        clean_db.session.add(user)
        clean_db.session.commit()
        
        assert user.id is not None
        assert isinstance(user.id, str)  # UUID string
        assert user.email == 'test@example.com'
        assert user.username == 'testuser'
        assert user.first_name == 'Test'
        assert user.last_name == 'User'
        assert user.role == UserRole.COMPLIANCE_OFFICER
        assert user.is_active is True
        assert user.created_at is not None
        assert isinstance(user.created_at, datetime)
        assert user.updated_at is not None
        assert user.last_login is None
        
    def test_user_defaults(self, clean_db):
        """Test user model default values."""
        user = User(
            email='test@example.com',
            username='testuser',
            first_name='Test',
            last_name='User'
        )
        user.set_password('password123')
        
        clean_db.session.add(user)
        clean_db.session.commit()
        
        assert user.role == UserRole.VIEWER  # Default role
        assert user.is_active is True  # Default active status
        
    def test_user_password_operations(self, clean_db):
        """Test comprehensive password operations."""
        user = create_test_user()
        original_hash = user.password_hash
        
        # Password should be hashed
        assert user.password_hash != 'TestPassword123!'
        assert len(user.password_hash) > 20
        
        # Password verification should work
        assert user.check_password('TestPassword123!') is True
        assert user.check_password('wrongpassword') is False
        assert user.check_password('') is False
        assert user.check_password(None) is False
        
        # Setting new password should change hash
        user.set_password('NewPassword456!')
        assert user.password_hash != original_hash
        assert user.check_password('NewPassword456!') is True
        assert user.check_password('TestPassword123!') is False
        
    def test_user_full_name_property(self, clean_db):
        """Test full name property with various inputs."""
        # Normal names
        user1 = create_test_user(first_name='John', last_name='Doe')
        assert user1.full_name == 'John Doe'
        
        # Names with spaces
        user2 = create_test_user(first_name='Mary Jane', last_name='Smith Watson')
        assert user2.full_name == 'Mary Jane Smith Watson'
        
        # Single character names
        user3 = create_test_user(first_name='A', last_name='B')
        assert user3.full_name == 'A B'
        
    def test_user_to_dict_serialization(self, clean_db):
        """Test comprehensive user serialization."""
        user = create_test_user(
            email='john.doe@example.com',
            username='johndoe',
            first_name='John',
            last_name='Doe',
            role=UserRole.ADMIN
        )
        user.last_login = datetime.utcnow()
        clean_db.session.commit()
        
        user_dict = user.to_dict()
        
        # Check all required fields are present
        required_fields = [
            'id', 'email', 'username', 'first_name', 'last_name',
            'full_name', 'role', 'is_active', 'created_at', 'updated_at'
        ]
        for field in required_fields:
            assert field in user_dict
            
        # Check field values
        assert user_dict['email'] == 'john.doe@example.com'
        assert user_dict['username'] == 'johndoe'
        assert user_dict['first_name'] == 'John'
        assert user_dict['last_name'] == 'Doe'
        assert user_dict['full_name'] == 'John Doe'
        assert user_dict['role'] == 'admin'
        assert user_dict['is_active'] is True
        
        # Check sensitive fields are not included
        assert 'password_hash' not in user_dict
        
        # Check datetime serialization
        assert isinstance(user_dict['created_at'], str)
        assert isinstance(user_dict['updated_at'], str)
        assert isinstance(user_dict['last_login'], str)
        
    def test_user_unique_email_constraint(self, clean_db):
        """Test email uniqueness constraint."""
        user1 = create_test_user(email='test@example.com', username='user1')
        
        # Try to create user with same email
        user2 = User(
            email='test@example.com',  # Duplicate email
            username='user2',
            first_name='Test',
            last_name='User2',
            role=UserRole.VIEWER
        )
        user2.set_password('password123')
        clean_db.session.add(user2)
        
        with pytest.raises(IntegrityError):
            clean_db.session.commit()
            
    def test_user_unique_username_constraint(self, clean_db):
        """Test username uniqueness constraint."""
        user1 = create_test_user(email='test1@example.com', username='testuser')
        
        # Try to create user with same username
        user2 = User(
            email='test2@example.com',
            username='testuser',  # Duplicate username
            first_name='Test',
            last_name='User2',
            role=UserRole.VIEWER
        )
        user2.set_password('password123')
        clean_db.session.add(user2)
        
        with pytest.raises(IntegrityError):
            clean_db.session.commit()
            
    def test_user_role_enum_values(self, clean_db):
        """Test all user role enum values."""
        roles_to_test = [
            UserRole.ADMIN,
            UserRole.COMPLIANCE_OFFICER,
            UserRole.PROJECT_MANAGER,
            UserRole.AUDITOR,
            UserRole.VIEWER
        ]
        
        for i, role in enumerate(roles_to_test):
            user = User(
                email=f'test{i}@example.com',
                username=f'testuser{i}',
                first_name='Test',
                last_name=f'User{i}',
                role=role
            )
            user.set_password('password123')
            clean_db.session.add(user)
            
        clean_db.session.commit()
        
        # Verify all users were created with correct roles
        users = User.query.all()
        assert len(users) == len(roles_to_test)
        
        for user in users:
            assert user.role in roles_to_test
            
    def test_user_relationships(self, clean_db):
        """Test user model relationships."""
        user = create_test_user()
        
        # Test projects relationship
        project1 = create_test_project(user.id, name='Project 1')
        project2 = create_test_project(user.id, name='Project 2')
        
        assert len(user.projects.all()) == 2
        assert project1 in user.projects.all()
        assert project2 in user.projects.all()
        
        # Test audit logs relationship (will be tested when audit log is created)
        assert len(user.audit_logs.all()) == 0
        
    def test_user_updated_at_timestamp(self, clean_db):
        """Test that updated_at timestamp changes on updates."""
        user = create_test_user()
        original_updated = user.updated_at
        
        # Wait a moment to ensure timestamp difference
        import time
        time.sleep(0.01)
        
        # Update user
        user.first_name = 'Updated'
        clean_db.session.commit()
        
        assert user.updated_at > original_updated
        
    def test_user_repr(self, clean_db):
        """Test user string representation."""
        user = create_test_user(username='johndoe')
        assert str(user) == '<User johndoe>'
        
    def test_user_deactivation(self, clean_db):
        """Test user deactivation functionality."""
        user = create_test_user()
        assert user.is_active is True
        
        user.is_active = False
        clean_db.session.commit()
        
        assert user.is_active is False
        
    def test_user_last_login_tracking(self, clean_db):
        """Test last login timestamp tracking."""
        user = create_test_user()
        assert user.last_login is None
        
        # Set last login
        login_time = datetime.utcnow()
        user.last_login = login_time
        clean_db.session.commit()
        
        assert user.last_login == login_time
        
        clean_db.session.rollback()
        
        # Try to create user with same username
        user3 = User(
            email='test3@example.com',
            username='user1',  # Duplicate username
            first_name='Test',
            last_name='User3'
        )
        clean_db.session.add(user3)
        
        with pytest.raises(Exception):  # Should raise integrity error
            clean_db.session.commit()


@pytest.mark.models
class TestProject:
    """Comprehensive test cases for Project model."""
    
    def test_create_project_with_all_fields(self, clean_db):
        """Test project creation with all fields."""
        user = create_test_user()
        project = Project(
            name='Gold Mining Project',
            description='Detailed exploration of gold deposits in the region',
            project_code='GOLD-2025-001',
            status=ProjectStatus.UNDER_REVIEW,
            mineral_type='gold',
            location='Northern Mining Region, Uganda',
            owner_id=user.id
        )
        
        clean_db.session.add(project)
        clean_db.session.commit()
        
        assert project.id is not None
        assert isinstance(project.id, str)  # UUID string
        assert project.name == 'Gold Mining Project'
        assert project.description == 'Detailed exploration of gold deposits in the region'
        assert project.project_code == 'GOLD-2025-001'
        assert project.status == ProjectStatus.UNDER_REVIEW
        assert project.mineral_type == 'gold'
        assert project.location == 'Northern Mining Region, Uganda'
        assert project.owner_id == user.id
        assert project.created_at is not None
        assert isinstance(project.created_at, datetime)
        assert project.updated_at is not None
        
    def test_project_minimal_fields(self, clean_db):
        """Test project creation with minimal required fields."""
        user = create_test_user()
        project = Project(
            name='Minimal Project',
            project_code='MIN-001',
            owner_id=user.id
        )
        
        clean_db.session.add(project)
        clean_db.session.commit()
        
        assert project.id is not None
        assert project.name == 'Minimal Project'
        assert project.project_code == 'MIN-001'
        assert project.status == ProjectStatus.DRAFT  # Default status
        assert project.owner_id == user.id
        assert project.description is None
        assert project.mineral_type is None
        assert project.location is None
        
    def test_project_status_enum_values(self, clean_db):
        """Test all project status enum values."""
        user = create_test_user()
        statuses = [
            ProjectStatus.DRAFT,
            ProjectStatus.ACTIVE,
            ProjectStatus.UNDER_REVIEW,
            ProjectStatus.COMPLETED,
            ProjectStatus.ARCHIVED
        ]
        
        for i, status in enumerate(statuses):
            project = Project(
                name=f'Project {i}',
                project_code=f'PROJ-{i:03d}',
                status=status,
                owner_id=user.id
            )
            clean_db.session.add(project)
            
        clean_db.session.commit()
        
        projects = Project.query.all()
        assert len(projects) == len(statuses)
        
        for project in projects:
            assert project.status in statuses
            
    def test_project_to_dict_comprehensive(self, clean_db):
        """Test comprehensive project serialization."""
        user = create_test_user(first_name='John', last_name='Doe')
        project = create_test_project(
            user.id,
            name='Copper Exploration',
            description='Large-scale copper exploration project',
            project_code='CU-2025-001',
            status=ProjectStatus.ACTIVE,
            mineral_type='copper',
            location='Southern Province'
        )
        
        project_dict = project.to_dict()
        
        # Check all required fields
        required_fields = [
            'id', 'name', 'description', 'project_code', 'status',
            'mineral_type', 'location', 'owner_id', 'owner_name',
            'created_at', 'updated_at', 'report_count', 'latest_compliance'
        ]
        
        for field in required_fields:
            assert field in project_dict
            
        # Check field values
        assert project_dict['name'] == 'Copper Exploration'
        assert project_dict['description'] == 'Large-scale copper exploration project'
        assert project_dict['project_code'] == 'CU-2025-001'
        assert project_dict['status'] == 'active'
        assert project_dict['mineral_type'] == 'copper'
        assert project_dict['location'] == 'Southern Province'
        assert project_dict['owner_id'] == user.id
        assert project_dict['owner_name'] == 'John Doe'
        assert project_dict['report_count'] == 0  # No reports yet
        assert project_dict['latest_compliance'] is None  # No compliance results
        
        # Check datetime serialization
        assert isinstance(project_dict['created_at'], str)
        assert isinstance(project_dict['updated_at'], str)
        
    def test_project_unique_code_constraint(self, clean_db):
        """Test unique constraint on project code."""
        user = create_test_user()
        project1 = create_test_project(user.id, project_code='UNIQUE-001')
        
        # Try to create project with same code
        project2 = Project(
            name='Another Project',
            project_code='UNIQUE-001',  # Duplicate code
            owner_id=user.id
        )
        clean_db.session.add(project2)
        
        with pytest.raises(IntegrityError):
            clean_db.session.commit()
            
    def test_project_owner_relationship(self, clean_db):
        """Test relationship between project and owner."""
        user = create_test_user()
        project1 = create_test_project(user.id, name='Project 1')
        project2 = create_test_project(user.id, name='Project 2')
        
        # Test project -> owner relationship
        assert project1.owner == user
        assert project2.owner == user
        
        # Test owner -> projects relationship
        assert len(user.projects.all()) == 2
        assert project1 in user.projects.all()
        assert project2 in user.projects.all()
        
    def test_project_reports_relationship(self, clean_db):
        """Test relationship between project and reports."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        # Initially no reports
        assert len(project.reports.all()) == 0
        
        # Add reports
        report1 = create_test_report(project.id, user.id, title='Report 1')
        report2 = create_test_report(project.id, user.id, title='Report 2')
        
        # Check relationship
        assert len(project.reports.all()) == 2
        assert report1 in project.reports.all()
        assert report2 in project.reports.all()
        assert report1.project == project
        assert report2.project == project
        
    def test_get_latest_compliance_status_empty(self, clean_db):
        """Test getting compliance status when no results exist."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        assert project.get_latest_compliance_status() is None
        
    def test_get_latest_compliance_status_with_results(self, clean_db):
        """Test getting latest compliance status with results."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        # Create compliance results
        older_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=75.5,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=10,
            rules_passed=8,
            rules_failed=2,
            analyzed_by=user.id,
            created_at=datetime.utcnow() - timedelta(days=1)
        )
        clean_db.session.add(older_result)
        
        newer_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=85.0,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=12,
            rules_passed=11,
            rules_failed=1,
            analyzed_by=user.id
        )
        clean_db.session.add(newer_result)
        clean_db.session.commit()
        
        # Should return the newer result
        latest = project.get_latest_compliance_status()
        assert latest is not None
        assert latest['level'] == 'compliant'
        assert latest['score'] == 85.0
        assert 'date' in latest
        
    def test_project_repr(self, clean_db):
        """Test project string representation."""
        user = create_test_user()
        project = create_test_project(user.id, project_code='GOLD-001')
        assert str(project) == '<Project GOLD-001>'
        
    def test_project_updated_at_timestamp(self, clean_db):
        """Test that updated_at timestamp changes on updates."""
        user = create_test_user()
        project = create_test_project(user.id)
        original_updated = project.updated_at
        
        # Wait a moment to ensure timestamp difference
        import time
        time.sleep(0.01)
        
        # Update project
        project.name = 'Updated Project Name'
        clean_db.session.commit()
        
        assert project.updated_at > original_updated
        
    def test_project_mineral_types(self, clean_db):
        """Test various mineral types."""
        user = create_test_user()
        minerals = ['gold', 'copper', 'diamond', 'iron ore', 'cobalt', 'lithium']
        
        for i, mineral in enumerate(minerals):
            project = Project(
                name=f'{mineral.title()} Project',
                project_code=f'{mineral.upper()[:3]}-{i:03d}',
                mineral_type=mineral,
                owner_id=user.id
            )
            clean_db.session.add(project)
            
        clean_db.session.commit()
        
        projects = Project.query.all()
        project_minerals = [p.mineral_type for p in projects]
        
        for mineral in minerals:
            assert mineral in project_minerals
            
    def test_project_cascade_delete(self, clean_db):
        """Test that deleting a user cascades to projects."""
        user = create_test_user()
        project = create_test_project(user.id)
        project_id = project.id
        
        # Delete user should cascade to projects
        clean_db.session.delete(user)
        clean_db.session.commit()
        
        # Project should be deleted
        assert Project.query.get(project_id) is None


@pytest.mark.models
class TestReport:
    """Comprehensive test cases for Report model."""
    
    def test_create_report_with_all_fields(self, clean_db):
        """Test report creation with all fields."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        report = Report(
            title='Mining Exploration Report 2025',
            filename='exploration_report_2025.pdf',
            file_path='/uploads/reports/exploration_report_2025.pdf',
            file_size=2048000,  # 2MB
            mime_type='application/pdf',
            status=ReportStatus.PROCESSING,
            project_id=project.id,
            uploaded_by=user.id,
            extracted_text='Sample extracted text from PDF...',
            page_count=25,
            processing_notes='Document processing completed successfully'
        )
        
        clean_db.session.add(report)
        clean_db.session.commit()
        
        assert report.id is not None
        assert isinstance(report.id, str)  # UUID string
        assert report.title == 'Mining Exploration Report 2025'
        assert report.filename == 'exploration_report_2025.pdf'
        assert report.file_path == '/uploads/reports/exploration_report_2025.pdf'
        assert report.file_size == 2048000
        assert report.mime_type == 'application/pdf'
        assert report.status == ReportStatus.PROCESSING
        assert report.project_id == project.id
        assert report.uploaded_by == user.id
        assert report.extracted_text == 'Sample extracted text from PDF...'
        assert report.page_count == 25
        assert report.processing_notes == 'Document processing completed successfully'
        assert report.created_at is not None
        assert report.updated_at is not None
        assert report.processed_at is None  # Not processed yet
        
    def test_report_minimal_fields(self, clean_db):
        """Test report creation with minimal required fields."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        report = Report(
            title='Minimal Report',
            filename='minimal.pdf',
            file_path='/uploads/minimal.pdf',
            project_id=project.id,
            uploaded_by=user.id
        )
        
        clean_db.session.add(report)
        clean_db.session.commit()
        
        assert report.id is not None
        assert report.title == 'Minimal Report'
        assert report.status == ReportStatus.UPLOADED  # Default status
        assert report.file_size is None
        assert report.mime_type is None
        assert report.extracted_text is None
        assert report.page_count is None
        
    def test_report_status_enum_values(self, clean_db):
        """Test all report status enum values."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        statuses = [
            ReportStatus.UPLOADED,
            ReportStatus.PROCESSING,
            ReportStatus.ANALYZED,
            ReportStatus.FAILED
        ]
        
        for i, status in enumerate(statuses):
            report = Report(
                title=f'Report {i}',
                filename=f'report_{i}.pdf',
                file_path=f'/uploads/report_{i}.pdf',
                status=status,
                project_id=project.id,
                uploaded_by=user.id
            )
            clean_db.session.add(report)
            
        clean_db.session.commit()
        
        reports = Report.query.all()
        assert len(reports) == len(statuses)
        
        for report in reports:
            assert report.status in statuses
            
    def test_report_to_dict_comprehensive(self, clean_db):
        """Test comprehensive report serialization."""
        user = create_test_user(first_name='Jane', last_name='Smith')
        project = create_test_project(user.id, name='Gold Exploration Project')
        
        report = create_test_report(
            project.id,
            user.id,
            title='Detailed Exploration Report',
            filename='detailed_report.pdf',
            file_size=1536000,
            mime_type='application/pdf',
            status=ReportStatus.ANALYZED,
            page_count=30,
            processing_notes='Analysis completed with AI enhancement'
        )
        
        # Set processed_at timestamp
        report.processed_at = datetime.utcnow()
        clean_db.session.commit()
        
        report_dict = report.to_dict()
        
        # Check all required fields
        required_fields = [
            'id', 'title', 'filename', 'file_size', 'mime_type', 'status',
            'project_id', 'project_name', 'uploaded_by', 'uploader_name',
            'created_at', 'updated_at', 'processed_at', 'page_count',
            'processing_notes', 'latest_compliance'
        ]
        
        for field in required_fields:
            assert field in report_dict
            
        # Check field values
        assert report_dict['title'] == 'Detailed Exploration Report'
        assert report_dict['filename'] == 'detailed_report.pdf'
        assert report_dict['file_size'] == 1536000
        assert report_dict['mime_type'] == 'application/pdf'
        assert report_dict['status'] == 'analyzed'
        assert report_dict['project_id'] == project.id
        assert report_dict['project_name'] == 'Gold Exploration Project'
        assert report_dict['uploaded_by'] == user.id
        assert report_dict['uploader_name'] == 'Jane Smith'
        assert report_dict['page_count'] == 30
        assert report_dict['processing_notes'] == 'Analysis completed with AI enhancement'
        assert report_dict['latest_compliance'] is None
        
        # Check datetime serialization
        assert isinstance(report_dict['created_at'], str)
        assert isinstance(report_dict['updated_at'], str)
        assert isinstance(report_dict['processed_at'], str)
        
    def test_report_relationships(self, clean_db):
        """Test report relationships with project and user."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        # Test report -> project relationship
        assert report.project == project
        assert report.project.name == project.name
        
        # Test report -> uploader relationship
        assert report.uploader == user
        assert report.uploader.full_name == user.full_name
        
        # Test reverse relationships
        assert report in project.reports
        assert report in user.uploaded_reports
        
    def test_report_compliance_results_relationship(self, clean_db):
        """Test relationship between report and compliance results."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        # Initially no compliance results
        assert len(report.compliance_results.all()) == 0
        
        # Add compliance result
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=88.5,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=20,
            rules_passed=18,
            rules_failed=2,
            analyzed_by=user.id
        )
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        # Check relationship
        assert len(report.compliance_results.all()) == 1
        assert compliance_result in report.compliance_results.all()
        assert compliance_result.report == report
        
    def test_get_latest_compliance_empty(self, clean_db):
        """Test getting compliance status when no results exist."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        assert report.get_latest_compliance() is None
        
    def test_get_latest_compliance_with_results(self, clean_db):
        """Test getting latest compliance status with multiple results."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        # Create multiple compliance results
        older_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=70.0,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=15,
            rules_passed=12,
            rules_failed=3,
            analyzed_by=user.id,
            created_at=datetime.utcnow() - timedelta(hours=2)
        )
        clean_db.session.add(older_result)
        
        newer_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=90.5,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=20,
            rules_passed=19,
            rules_failed=1,
            analyzed_by=user.id
        )
        clean_db.session.add(newer_result)
        clean_db.session.commit()
        
        # Should return the newer result
        latest = report.get_latest_compliance()
        assert latest is not None
        assert latest['level'] == 'compliant'
        assert latest['score'] == 90.5
        assert 'date' in latest
        
    def test_report_repr(self, clean_db):
        """Test report string representation."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id, filename='mining_report.pdf')
        assert str(report) == '<Report mining_report.pdf>'
        
    def test_report_updated_at_timestamp(self, clean_db):
        """Test that updated_at timestamp changes on updates."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        original_updated = report.updated_at
        
        # Wait a moment to ensure timestamp difference
        import time
        time.sleep(0.01)
        
        # Update report
        report.status = ReportStatus.PROCESSING
        clean_db.session.commit()
        
        assert report.updated_at > original_updated
        
    def test_report_file_size_validation(self, clean_db):
        """Test various file sizes."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        # Test different file sizes
        sizes = [1024, 1024*1024, 50*1024*1024, 0]  # 1KB, 1MB, 50MB, empty
        
        for i, size in enumerate(sizes):
            report = Report(
                title=f'Report {i}',
                filename=f'report_{size}.pdf',
                file_path=f'/uploads/report_{size}.pdf',
                file_size=size,
                project_id=project.id,
                uploaded_by=user.id
            )
            clean_db.session.add(report)
            
        clean_db.session.commit()
        
        reports = Report.query.all()
        report_sizes = [r.file_size for r in reports]
        
        for size in sizes:
            assert size in report_sizes
            
    def test_report_mime_types(self, clean_db):
        """Test various MIME types."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        mime_types = [
            'application/pdf',
            'application/msword',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        ]
        
        for i, mime_type in enumerate(mime_types):
            report = Report(
                title=f'Report {i}',
                filename=f'report_{i}',
                file_path=f'/uploads/report_{i}',
                mime_type=mime_type,
                project_id=project.id,
                uploaded_by=user.id
            )
            clean_db.session.add(report)
            
        clean_db.session.commit()
        
        reports = Report.query.all()
        report_mime_types = [r.mime_type for r in reports]
        
        for mime_type in mime_types:
            assert mime_type in report_mime_types
            
    def test_report_processing_workflow(self, clean_db):
        """Test typical report processing workflow."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        # Initial state
        assert report.status == ReportStatus.UPLOADED
        assert report.processed_at is None
        
        # Start processing
        report.status = ReportStatus.PROCESSING
        report.processing_notes = 'Starting PDF extraction...'
        clean_db.session.commit()
        
        assert report.status == ReportStatus.PROCESSING
        assert report.processing_notes == 'Starting PDF extraction...'
        
        # Complete processing
        report.status = ReportStatus.ANALYZED
        report.processed_at = datetime.utcnow()
        report.processing_notes = 'Analysis completed successfully'
        report.extracted_text = 'Extracted text content...'
        report.page_count = 15
        clean_db.session.commit()
        
        assert report.status == ReportStatus.ANALYZED
        assert report.processed_at is not None
        assert report.processing_notes == 'Analysis completed successfully'
        assert report.extracted_text == 'Extracted text content...'
        assert report.page_count == 15


@pytest.mark.models
class TestComplianceResult:
    """Test cases for ComplianceResult model."""
    
    def test_create_compliance_result(self, clean_db):
        """Test compliance result creation."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=85.5,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=50,
            rules_passed=40,
            rules_failed=10,
            critical_failures=2,
            analysis_duration=120.5,
            analyzed_by=user.id
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        assert compliance_result.id is not None
        assert compliance_result.overall_score == 85.5
        assert compliance_result.compliance_level == ComplianceLevel.PARTIALLY_COMPLIANT
        assert compliance_result.total_rules_checked == 50
        assert compliance_result.rules_passed == 40
        assert compliance_result.rules_failed == 10
        
    def test_compliance_result_to_dict(self, clean_db):
        """Test compliance result serialization."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=85.5,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=50,
            rules_passed=40,
            rules_failed=10,
            analyzed_by=user.id
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        result_dict = compliance_result.to_dict()
        
        assert 'id' in result_dict
        assert result_dict['overall_score'] == 85.5
        assert result_dict['compliance_level'] == ComplianceLevel.PARTIALLY_COMPLIANT.value
        assert result_dict['analyzer_name'] == user.full_name
        
    def test_compliance_result_relationships(self, clean_db):
        """Test compliance result relationships."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=85.5,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=50,
            rules_passed=40,
            rules_failed=10,
            analyzed_by=user.id
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        assert compliance_result.project == project
        assert compliance_result.report == report
        assert compliance_result.analyzer == user
        assert compliance_result in project.compliance_results
        assert compliance_result in report.compliance_results


@pytest.mark.models
class TestRuleResult:
    """Test cases for RuleResult model."""
    
    def test_create_rule_result(self, clean_db):
        """Test rule result creation."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=85.5,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=1,
            rules_passed=1,
            rules_failed=0,
            analyzed_by=user.id
        )
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        rule_result = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-COMP-001',
            rule_description='Test compliance rule',
            passed=True,
            score=95.0,
            weight=10,
            criticality='major',
            evidence_found='Found required information in section 2.1',
            ai_confidence=0.85
        )
        
        clean_db.session.add(rule_result)
        clean_db.session.commit()
        
        assert rule_result.id is not None
        assert rule_result.rule_id == 'PARC-COMP-001'
        assert rule_result.passed is True
        assert rule_result.score == 95.0
        assert rule_result.criticality == 'major'
        
    def test_rule_result_to_dict(self, clean_db):
        """Test rule result serialization."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=85.5,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=1,
            rules_passed=1,
            rules_failed=0,
            analyzed_by=user.id
        )
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        rule_result = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-COMP-001',
            rule_description='Test compliance rule',
            passed=True,
            score=95.0,
            weight=10,
            criticality='major'
        )
        
        clean_db.session.add(rule_result)
        clean_db.session.commit()
        
        result_dict = rule_result.to_dict()
        
        assert 'id' in result_dict
        assert result_dict['rule_id'] == 'PARC-COMP-001'
        assert result_dict['passed'] is True
        assert result_dict['score'] == 95.0
        assert result_dict['criticality'] == 'major'


@pytest.mark.models
class TestAuditLog:
    """Test cases for AuditLog model."""
    
    def test_create_audit_log(self, clean_db):
        """Test audit log creation."""
        user = create_test_user()
        
        audit_log = AuditLog(
            user_id=user.id,
            action='user_login',
            resource_type='auth',
            details={'endpoint': '/api/v1/auth/login'},
            ip_address='127.0.0.1'
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        assert audit_log.id is not None
        assert audit_log.action == 'user_login'
        assert audit_log.resource_type == 'auth'
        assert audit_log.ip_address == '127.0.0.1'
        assert audit_log.created_at is not None
        
    def test_audit_log_to_dict(self, clean_db):
        """Test audit log serialization."""
        user = create_test_user()
        
        audit_log = AuditLog(
            user_id=user.id,
            action='user_login',
            resource_type='auth',
            ip_address='127.0.0.1'
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        log_dict = audit_log.to_dict()
        
        assert 'id' in log_dict
        assert log_dict['action'] == 'user_login'
        assert log_dict['username'] == user.username
        assert log_dict['ip_address'] == '127.0.0.1'
        
    def test_audit_log_system_action(self, clean_db):
        """Test audit log for system actions (no user)."""
        audit_log = AuditLog(
            action='system_startup',
            resource_type='system',
            ip_address='127.0.0.1'
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        log_dict = audit_log.to_dict()
        assert log_dict['username'] == 'System'
        assert log_dict['user_id'] is None


@pytest.mark.models 
class TestComplianceResult:
    """Comprehensive test cases for ComplianceResult model."""
    
    def test_create_compliance_result_with_all_fields(self, clean_db):
        """Test compliance result creation with all fields."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=85.5,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=25,
            rules_passed=22,
            rules_failed=3,
            critical_failures=0,
            analysis_duration=120.5,
            ai_model_version='gemini-2.5-flash',
            analyzed_by=user.id,
            detailed_results={'batch_scores': {'batch_1': 90.0, 'batch_2': 80.0}},
            recommendations=['Improve documentation', 'Add competent person details']
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        assert compliance_result.id is not None
        assert isinstance(compliance_result.id, str)  # UUID string
        assert compliance_result.project_id == project.id
        assert compliance_result.report_id == report.id
        assert compliance_result.parc_version == '2023'
        assert compliance_result.overall_score == 85.5
        assert compliance_result.compliance_level == ComplianceLevel.COMPLIANT
        assert compliance_result.total_rules_checked == 25
        assert compliance_result.rules_passed == 22
        assert compliance_result.rules_failed == 3
        assert compliance_result.critical_failures == 0
        assert compliance_result.analysis_duration == 120.5
        assert compliance_result.ai_model_version == 'gemini-2.5-flash'
        assert compliance_result.analyzed_by == user.id
        assert compliance_result.detailed_results == {'batch_scores': {'batch_1': 90.0, 'batch_2': 80.0}}
        assert compliance_result.recommendations == ['Improve documentation', 'Add competent person details']
        assert compliance_result.created_at is not None
        
    def test_compliance_result_minimal_fields(self, clean_db):
        """Test compliance result with minimal required fields."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=75.0,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=10,
            rules_passed=8,
            rules_failed=2
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        assert compliance_result.id is not None
        assert compliance_result.parc_version == '2023'  # Default value
        assert compliance_result.critical_failures == 0  # Default value
        assert compliance_result.analysis_duration is None
        assert compliance_result.ai_model_version is None
        assert compliance_result.analyzed_by is None
        
    def test_compliance_level_enum_values(self, clean_db):
        """Test all compliance level enum values."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        levels = [
            ComplianceLevel.COMPLIANT,
            ComplianceLevel.PARTIALLY_COMPLIANT,
            ComplianceLevel.NON_COMPLIANT,
            ComplianceLevel.PENDING
        ]
        
        for i, level in enumerate(levels):
            result = ComplianceResult(
                project_id=project.id,
                report_id=report.id,
                overall_score=50.0 + (i * 15),  # Different scores
                compliance_level=level,
                total_rules_checked=10,
                rules_passed=5 + i,
                rules_failed=5 - i
            )
            clean_db.session.add(result)
            
        clean_db.session.commit()
        
        results = ComplianceResult.query.all()
        assert len(results) == len(levels)
        
        result_levels = [r.compliance_level for r in results]
        for level in levels:
            assert level in result_levels
            
    def test_compliance_result_to_dict(self, clean_db):
        """Test compliance result serialization."""
        user = create_test_user(first_name='John', last_name='Analyst')
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            parc_version='2023',
            overall_score=92.5,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=30,
            rules_passed=28,
            rules_failed=2,
            critical_failures=0,
            analysis_duration=180.75,
            ai_model_version='gemini-2.5-flash-v1.2',
            analyzed_by=user.id,
            detailed_results={'sections': {'geology': 95.0, 'economics': 88.0}},
            recommendations=['Add more geological details', 'Include economic analysis']
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        result_dict = compliance_result.to_dict()
        
        # Check all required fields
        required_fields = [
            'id', 'project_id', 'report_id', 'parc_version', 'overall_score',
            'compliance_level', 'total_rules_checked', 'rules_passed',
            'rules_failed', 'critical_failures', 'analysis_duration',
            'ai_model_version', 'created_at', 'analyzed_by', 'analyzer_name',
            'detailed_results', 'recommendations'
        ]
        
        for field in required_fields:
            assert field in result_dict
            
        # Check field values
        assert result_dict['overall_score'] == 92.5
        assert result_dict['compliance_level'] == 'compliant'
        assert result_dict['total_rules_checked'] == 30
        assert result_dict['rules_passed'] == 28
        assert result_dict['rules_failed'] == 2
        assert result_dict['critical_failures'] == 0
        assert result_dict['analysis_duration'] == 180.75
        assert result_dict['ai_model_version'] == 'gemini-2.5-flash-v1.2'
        assert result_dict['analyzed_by'] == user.id
        assert result_dict['analyzer_name'] == 'John Analyst'
        assert result_dict['detailed_results'] == {'sections': {'geology': 95.0, 'economics': 88.0}}
        assert result_dict['recommendations'] == ['Add more geological details', 'Include economic analysis']
        
    def test_compliance_result_relationships(self, clean_db):
        """Test compliance result relationships."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=80.0,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=15,
            rules_passed=13,
            rules_failed=2,
            analyzed_by=user.id
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        # Test relationships
        assert compliance_result.project == project
        assert compliance_result.report == report
        assert compliance_result.analyzer == user
        assert compliance_result in project.compliance_results
        assert compliance_result in report.compliance_results
        
    def test_compliance_result_repr(self, clean_db):
        """Test compliance result string representation."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=87.3,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=20,
            rules_passed=18,
            rules_failed=2
        )
        
        clean_db.session.add(compliance_result)
        clean_db.session.commit()
        
        assert str(compliance_result) == '<ComplianceResult 87.3% - compliant>'


@pytest.mark.models
class TestRuleResult:
    """Comprehensive test cases for RuleResult model."""
    
    def test_create_rule_result_with_all_fields(self, clean_db):
        """Test rule result creation with all fields."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=85.0,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=1,
            rules_passed=1,
            rules_failed=0
        )
        clean_db.session.add(compliance_result)
        clean_db.session.flush()
        
        rule_result = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-COMP-001',
            rule_description='Competent Person must be clearly identified',
            passed=True,
            score=95.0,
            weight=12,
            criticality='critical',
            evidence_found='Dr. John Smith, MSc Geology, 15 years experience',
            evidence_location='Section 1.2, Page 3',
            ai_confidence=0.95,
            failure_reason=None,
            recommendations='Documentation is complete and satisfactory'
        )
        
        clean_db.session.add(rule_result)
        clean_db.session.commit()
        
        assert rule_result.id is not None
        assert isinstance(rule_result.id, str)  # UUID string
        assert rule_result.compliance_result_id == compliance_result.id
        assert rule_result.rule_id == 'PARC-COMP-001'
        assert rule_result.rule_description == 'Competent Person must be clearly identified'
        assert rule_result.passed is True
        assert rule_result.score == 95.0
        assert rule_result.weight == 12
        assert rule_result.criticality == 'critical'
        assert rule_result.evidence_found == 'Dr. John Smith, MSc Geology, 15 years experience'
        assert rule_result.evidence_location == 'Section 1.2, Page 3'
        assert rule_result.ai_confidence == 0.95
        assert rule_result.failure_reason is None
        assert rule_result.recommendations == 'Documentation is complete and satisfactory'
        
    def test_rule_result_failed_scenario(self, clean_db):
        """Test rule result for failed compliance."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=60.0,
            compliance_level=ComplianceLevel.NON_COMPLIANT,
            total_rules_checked=1,
            rules_passed=0,
            rules_failed=1
        )
        clean_db.session.add(compliance_result)
        clean_db.session.flush()
        
        rule_result = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-COMP-002',
            rule_description='Competent Person must have minimum 5 years experience',
            passed=False,
            score=0.0,
            weight=11,
            criticality='critical',
            evidence_found='John Smith, 2 years experience',
            evidence_location='Section 1.2, Page 3',
            ai_confidence=0.88,
            failure_reason='Competent Person has only 2 years experience, below required 5 years',
            recommendations='Replace with experienced professional or add co-signatory with adequate experience'
        )
        
        clean_db.session.add(rule_result)
        clean_db.session.commit()
        
        assert rule_result.passed is False
        assert rule_result.score == 0.0
        assert rule_result.failure_reason == 'Competent Person has only 2 years experience, below required 5 years'
        assert 'experienced professional' in rule_result.recommendations
        
    def test_rule_result_criticality_levels(self, clean_db):
        """Test different rule criticality levels."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=75.0,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=3,
            rules_passed=2,
            rules_failed=1
        )
        clean_db.session.add(compliance_result)
        clean_db.session.flush()
        
        criticality_levels = ['critical', 'major', 'minor']
        weights = [12, 8, 4]
        
        for i, (criticality, weight) in enumerate(zip(criticality_levels, weights)):
            rule_result = RuleResult(
                compliance_result_id=compliance_result.id,
                rule_id=f'PARC-RULE-{i:03d}',
                rule_description=f'Test rule with {criticality} criticality',
                passed=i < 2,  # First two pass, last one fails
                score=85.0 if i < 2 else 0.0,
                weight=weight,
                criticality=criticality,
                evidence_found=f'Evidence for rule {i}',
                ai_confidence=0.9
            )
            clean_db.session.add(rule_result)
            
        clean_db.session.commit()
        
        rule_results = RuleResult.query.all()
        assert len(rule_results) == 3
        
        for rule_result in rule_results:
            assert rule_result.criticality in criticality_levels
            if rule_result.criticality == 'critical':
                assert rule_result.weight == 12
            elif rule_result.criticality == 'major':
                assert rule_result.weight == 8
            else:  # minor
                assert rule_result.weight == 4
                
    def test_rule_result_to_dict(self, clean_db):
        """Test rule result serialization."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=90.0,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=1,
            rules_passed=1,
            rules_failed=0
        )
        clean_db.session.add(compliance_result)
        clean_db.session.flush()
        
        rule_result = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-TEST-001',
            rule_description='Test rule for serialization',
            passed=True,
            score=92.5,
            weight=10,
            criticality='major',
            evidence_found='Sample evidence text',
            evidence_location='Page 5, Section 2.1',
            ai_confidence=0.93,
            recommendations='No action required'
        )
        
        clean_db.session.add(rule_result)
        clean_db.session.commit()
        
        result_dict = rule_result.to_dict()
        
        # Check all required fields
        required_fields = [
            'id', 'rule_id', 'rule_description', 'passed', 'score',
            'weight', 'criticality', 'evidence_found', 'evidence_location',
            'ai_confidence', 'failure_reason', 'recommendations'
        ]
        
        for field in required_fields:
            assert field in result_dict
            
        # Check field values
        assert result_dict['rule_id'] == 'PARC-TEST-001'
        assert result_dict['rule_description'] == 'Test rule for serialization'
        assert result_dict['passed'] is True
        assert result_dict['score'] == 92.5
        assert result_dict['weight'] == 10
        assert result_dict['criticality'] == 'major'
        assert result_dict['evidence_found'] == 'Sample evidence text'
        assert result_dict['evidence_location'] == 'Page 5, Section 2.1'
        assert result_dict['ai_confidence'] == 0.93
        assert result_dict['failure_reason'] is None
        assert result_dict['recommendations'] == 'No action required'
        
    def test_rule_result_relationship(self, clean_db):
        """Test rule result relationship with compliance result."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=85.0,
            compliance_level=ComplianceLevel.COMPLIANT,
            total_rules_checked=2,
            rules_passed=2,
            rules_failed=0
        )
        clean_db.session.add(compliance_result)
        clean_db.session.flush()
        
        # Add multiple rule results
        rule_result1 = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-001',
            rule_description='Rule 1',
            passed=True,
            score=90.0,
            weight=10,
            criticality='major'
        )
        
        rule_result2 = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-002',
            rule_description='Rule 2',
            passed=True,
            score=80.0,
            weight=8,
            criticality='minor'
        )
        
        clean_db.session.add_all([rule_result1, rule_result2])
        clean_db.session.commit()
        
        # Test relationships
        assert rule_result1.compliance_result == compliance_result
        assert rule_result2.compliance_result == compliance_result
        assert len(compliance_result.rule_results.all()) == 2
        assert rule_result1 in compliance_result.rule_results.all()
        assert rule_result2 in compliance_result.rule_results.all()
        
    def test_rule_result_repr(self, clean_db):
        """Test rule result string representation."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        compliance_result = ComplianceResult(
            project_id=project.id,
            report_id=report.id,
            overall_score=75.0,
            compliance_level=ComplianceLevel.PARTIALLY_COMPLIANT,
            total_rules_checked=1,
            rules_passed=0,
            rules_failed=1
        )
        clean_db.session.add(compliance_result)
        clean_db.session.flush()
        
        # Passing rule
        passing_rule = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-PASS-001',
            rule_description='Passing rule',
            passed=True,
            score=100.0,
            weight=10,
            criticality='major'
        )
        
        # Failing rule
        failing_rule = RuleResult(
            compliance_result_id=compliance_result.id,
            rule_id='PARC-FAIL-001',
            rule_description='Failing rule',
            passed=False,
            score=0.0,
            weight=10,
            criticality='major'
        )
        
        clean_db.session.add_all([passing_rule, failing_rule])
        clean_db.session.commit()
        
        assert str(passing_rule) == '<RuleResult PARC-PASS-001: PASS>'
        assert str(failing_rule) == '<RuleResult PARC-FAIL-001: FAIL>'


@pytest.mark.models
class TestAuditLog:
    """Comprehensive test cases for AuditLog model."""
    
    def test_create_audit_log_with_user(self, clean_db):
        """Test audit log creation with user."""
        user = create_test_user()
        
        audit_log = AuditLog(
            user_id=user.id,
            action='user_login',
            resource_type='user',
            resource_id=user.id,
            details={'login_method': 'email', 'success': True},
            ip_address='192.168.1.100',
            user_agent='Mozilla/5.0 (Test Browser)'
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        assert audit_log.id is not None
        assert isinstance(audit_log.id, str)  # UUID string
        assert audit_log.user_id == user.id
        assert audit_log.action == 'user_login'
        assert audit_log.resource_type == 'user'
        assert audit_log.resource_id == user.id
        assert audit_log.details == {'login_method': 'email', 'success': True}
        assert audit_log.ip_address == '192.168.1.100'
        assert audit_log.user_agent == 'Mozilla/5.0 (Test Browser)'
        assert audit_log.created_at is not None
        assert isinstance(audit_log.created_at, datetime)
        
    def test_create_audit_log_system_action(self, clean_db):
        """Test audit log for system actions (no user)."""
        audit_log = AuditLog(
            action='system_backup',
            resource_type='system',
            details={'backup_size': '1.2GB', 'duration': '45 minutes'},
            ip_address='127.0.0.1',
            user_agent='System/1.0'
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        assert audit_log.user_id is None
        assert audit_log.action == 'system_backup'
        assert audit_log.resource_type == 'system'
        assert audit_log.resource_id is None
        assert audit_log.details['backup_size'] == '1.2GB'
        
    def test_audit_log_various_actions(self, clean_db):
        """Test audit log with various action types."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        actions = [
            {
                'action': 'project_created',
                'resource_type': 'project',
                'resource_id': project.id,
                'details': {'project_name': project.name}
            },
            {
                'action': 'report_uploaded',
                'resource_type': 'report',
                'resource_id': report.id,
                'details': {'filename': report.filename, 'file_size': report.file_size}
            },
            {
                'action': 'compliance_check_started',
                'resource_type': 'compliance',
                'resource_id': report.id,
                'details': {'parc_version': '2023', 'ai_enabled': True}
            },
            {
                'action': 'user_profile_updated',
                'resource_type': 'user',
                'resource_id': user.id,
                'details': {'fields_updated': ['first_name', 'email']}
            }
        ]
        
        for action_data in actions:
            audit_log = AuditLog(
                user_id=user.id,
                ip_address='192.168.1.1',
                user_agent='Test Client/1.0',
                **action_data
            )
            clean_db.session.add(audit_log)
            
        clean_db.session.commit()
        
        logs = AuditLog.query.all()
        assert len(logs) == len(actions)
        
        action_names = [log.action for log in logs]
        expected_actions = [action['action'] for action in actions]
        
        for expected_action in expected_actions:
            assert expected_action in action_names
            
    def test_audit_log_to_dict_with_user(self, clean_db):
        """Test audit log serialization with user."""
        user = create_test_user(username='johndoe')
        
        audit_log = AuditLog(
            user_id=user.id,
            action='report_analyzed',
            resource_type='report',
            resource_id='report-123',
            details={
                'analysis_score': 87.5,
                'compliance_level': 'compliant',
                'duration': 120.5
            },
            ip_address='10.0.1.50',
            user_agent='Aletheia-Client/2.1'
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        log_dict = audit_log.to_dict()
        
        # Check all required fields
        required_fields = [
            'id', 'user_id', 'username', 'action', 'resource_type',
            'resource_id', 'details', 'ip_address', 'user_agent', 'created_at'
        ]
        
        for field in required_fields:
            assert field in log_dict
            
        # Check field values
        assert log_dict['user_id'] == user.id
        assert log_dict['username'] == 'johndoe'
        assert log_dict['action'] == 'report_analyzed'
        assert log_dict['resource_type'] == 'report'
        assert log_dict['resource_id'] == 'report-123'
        assert log_dict['details']['analysis_score'] == 87.5
        assert log_dict['ip_address'] == '10.0.1.50'
        assert log_dict['user_agent'] == 'Aletheia-Client/2.1'
        assert isinstance(log_dict['created_at'], str)  # Serialized datetime
        
    def test_audit_log_to_dict_system_action(self, clean_db):
        """Test audit log serialization for system actions."""
        audit_log = AuditLog(
            action='automated_cleanup',
            resource_type='system',
            details={'files_deleted': 15, 'space_freed': '2.3GB'}
        )
        
        clean_db.session.add(audit_log)
        clean_db.session.commit()
        
        log_dict = audit_log.to_dict()
        
        assert log_dict['username'] == 'System'
        assert log_dict['user_id'] is None
        assert log_dict['action'] == 'automated_cleanup'
        
    def test_audit_log_user_relationship(self, clean_db):
        """Test audit log relationship with user."""
        user = create_test_user()
        
        # Create multiple audit logs for the same user
        log1 = AuditLog(
            user_id=user.id,
            action='login',
            resource_type='user',
            ip_address='192.168.1.1'
        )
        
        log2 = AuditLog(
            user_id=user.id,
            action='logout',
            resource_type='user',
            ip_address='192.168.1.1'
        )
        
        clean_db.session.add_all([log1, log2])
        clean_db.session.commit()
        
        # Test relationships
        assert log1.user == user
        assert log2.user == user
        assert len(user.audit_logs.all()) == 2
        assert log1 in user.audit_logs.all()
        assert log2 in user.audit_logs.all()
        
    def test_audit_log_ip_address_formats(self, clean_db):
        """Test audit log with different IP address formats."""
        user = create_test_user()
        
        ip_addresses = [
            '192.168.1.1',  # IPv4
            '10.0.0.1',     # IPv4 private
            '127.0.0.1',    # IPv4 localhost
            '2001:0db8:85a3:0000:0000:8a2e:0370:7334',  # IPv6
            '::1',          # IPv6 localhost
            None            # No IP (system action)
        ]
        
        for i, ip in enumerate(ip_addresses):
            audit_log = AuditLog(
                user_id=user.id if ip is not None else None,
                action=f'action_{i}',
                ip_address=ip
            )
            clean_db.session.add(audit_log)
            
        clean_db.session.commit()
        
        logs = AuditLog.query.all()
        log_ips = [log.ip_address for log in logs]
        
        for ip in ip_addresses:
            assert ip in log_ips
            
    def test_audit_log_repr(self, clean_db):
        """Test audit log string representation."""
        user = create_test_user(username='testuser')
        
        # User action
        user_log = AuditLog(
            user_id=user.id,
            action='test_action',
            ip_address='192.168.1.1'
        )
        clean_db.session.add(user_log)
        
        # System action
        system_log = AuditLog(
            action='system_action',
            ip_address='127.0.0.1'
        )
        clean_db.session.add(system_log)
        clean_db.session.commit()
        
        assert str(user_log) == '<AuditLog test_action by testuser>'
        assert str(system_log) == '<AuditLog system_action by System>'
        
    def test_audit_log_chronological_ordering(self, clean_db):
        """Test audit logs can be ordered chronologically."""
        user = create_test_user()
        
        # Create logs with slight time differences
        import time
        
        log1 = AuditLog(user_id=user.id, action='first_action')
        clean_db.session.add(log1)
        clean_db.session.commit()
        
        time.sleep(0.01)  # Small delay
        
        log2 = AuditLog(user_id=user.id, action='second_action')
        clean_db.session.add(log2)
        clean_db.session.commit()
        
        time.sleep(0.01)  # Small delay
        
        log3 = AuditLog(user_id=user.id, action='third_action')
        clean_db.session.add(log3)
        clean_db.session.commit()
        
        # Query logs in chronological order
        logs_asc = AuditLog.query.order_by(AuditLog.created_at.asc()).all()
        logs_desc = AuditLog.query.order_by(AuditLog.created_at.desc()).all()
        
        # Check ascending order
        assert logs_asc[0].action == 'first_action'
        assert logs_asc[1].action == 'second_action'
        assert logs_asc[2].action == 'third_action'
        
        # Check descending order
        assert logs_desc[0].action == 'third_action'
        assert logs_desc[1].action == 'second_action'
        assert logs_desc[2].action == 'first_action'