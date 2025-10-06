"""
Test fixtures and factories for creating test data.
"""
import factory
from factory.alchemy import SQLAlchemyModelFactory
from faker import Faker
import tempfile
import json
from datetime import datetime

from app import db
from app.models import (
    User, Project, Report, ComplianceResult, RuleResult, 
    UserRole, ProjectStatus, ReportStatus, ComplianceLevel
)

fake = Faker()


class UserFactory(SQLAlchemyModelFactory):
    """Factory for creating test users."""
    
    class Meta:
        model = User
        sqlalchemy_session = db.session
        sqlalchemy_session_persistence = 'commit'
    
    email = factory.Sequence(lambda n: f'user{n}@example.com')
    username = factory.Sequence(lambda n: f'user{n}')
    first_name = factory.LazyAttribute(lambda obj: fake.first_name())
    last_name = factory.LazyAttribute(lambda obj: fake.last_name())
    role = UserRole.VIEWER
    is_active = True
    # Set a default password hash to avoid NOT NULL constraint failures
    password_hash = factory.LazyAttribute(
        lambda obj: 'pbkdf2:sha256:260000$default$5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8'
    )
    
    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        """Set password after user creation."""
        if not create:
            return
        if extracted is not None:
            self.set_password(extracted)
        else:
            # Override with the actual hashed password
            self.set_password('TestPassword123!')


class AdminUserFactory(UserFactory):
    """Factory for creating admin users."""
    role = UserRole.ADMIN


class ComplianceOfficerFactory(UserFactory):
    """Factory for creating compliance officer users."""
    role = UserRole.COMPLIANCE_OFFICER


class ProjectManagerFactory(UserFactory):
    """Factory for creating project manager users."""
    role = UserRole.PROJECT_MANAGER


class ProjectFactory(SQLAlchemyModelFactory):
    """Factory for creating test projects."""
    
    class Meta:
        model = Project
        sqlalchemy_session = db.session
        sqlalchemy_session_persistence = 'commit'
    
    name = factory.LazyAttribute(lambda obj: fake.company() + ' Mining Project')
    description = factory.LazyAttribute(lambda obj: fake.text(max_nb_chars=200))
    project_code = factory.Sequence(lambda n: f'PROJ-{n:03d}')
    status = ProjectStatus.ACTIVE
    mineral_type = factory.LazyAttribute(lambda obj: fake.random_element(
        elements=('gold', 'copper', 'diamond', 'platinum', 'iron')
    ))
    location = factory.LazyAttribute(lambda obj: f'{fake.city()}, {fake.country()}')
    owner = factory.SubFactory(UserFactory)


class GoldProjectFactory(ProjectFactory):
    """Factory for creating gold mining projects."""
    mineral_type = 'gold'
    name = factory.LazyAttribute(lambda obj: f'{fake.company()} Gold Mine')


class ReportFactory(SQLAlchemyModelFactory):
    """Factory for creating test reports."""
    
    class Meta:
        model = Report
        sqlalchemy_session = db.session
        sqlalchemy_session_persistence = 'commit'
    
    title = factory.LazyAttribute(lambda obj: fake.sentence(nb_words=6))
    filename = factory.LazyAttribute(lambda obj: f'report_{fake.uuid4()}.pdf')
    file_path = factory.LazyAttribute(lambda obj: f'/test/uploads/{obj.filename}')
    file_size = factory.LazyAttribute(lambda obj: fake.random_int(min=100000, max=10000000))
    mime_type = 'application/pdf'
    status = ReportStatus.UPLOADED
    project = factory.SubFactory(ProjectFactory)
    uploader = factory.SubFactory(UserFactory)
    page_count = factory.LazyAttribute(lambda obj: fake.random_int(min=5, max=100))
    extracted_text = factory.LazyAttribute(lambda obj: fake.text(max_nb_chars=1000))


class ComplianceResultFactory(SQLAlchemyModelFactory):
    """Factory for creating compliance results."""
    
    class Meta:
        model = ComplianceResult
        sqlalchemy_session = db.session
        sqlalchemy_session_persistence = 'commit'
    
    project = factory.SubFactory(ProjectFactory)
    report = factory.SubFactory(ReportFactory)
    parc_version = '2023'
    overall_score = factory.LazyAttribute(lambda obj: fake.random_int(min=40, max=95))
    compliance_level = factory.LazyAttribute(lambda obj: 
        ComplianceLevel.COMPLIANT if obj.overall_score >= 90 else
        ComplianceLevel.PARTIALLY_COMPLIANT if obj.overall_score >= 70 else
        ComplianceLevel.NON_COMPLIANT
    )
    total_rules_checked = factory.LazyAttribute(lambda obj: fake.random_int(min=20, max=50))
    rules_passed = factory.LazyAttribute(lambda obj: 
        int(obj.total_rules_checked * (obj.overall_score / 100))
    )
    rules_failed = factory.LazyAttribute(lambda obj: 
        obj.total_rules_checked - obj.rules_passed
    )
    critical_failures = factory.LazyAttribute(lambda obj: 
        fake.random_int(min=0, max=max(0, obj.rules_failed // 3))
    )
    analysis_duration = factory.LazyAttribute(lambda obj: fake.random_int(min=30, max=300))
    ai_model_version = 'test-model-v1.0'
    analyzer = factory.SubFactory(UserFactory)


class RuleResultFactory(SQLAlchemyModelFactory):
    """Factory for creating rule results."""
    
    class Meta:
        model = RuleResult
        sqlalchemy_session = db.session
        sqlalchemy_session_persistence = 'commit'
    
    compliance_result = factory.SubFactory(ComplianceResultFactory)
    rule_id = factory.Sequence(lambda n: f'PARC-COMP-{n:03d}')
    rule_description = factory.LazyAttribute(lambda obj: fake.sentence(nb_words=8))
    passed = factory.LazyAttribute(lambda obj: fake.boolean(chance_of_getting_true=70))
    score = factory.LazyAttribute(lambda obj: 
        fake.random_int(min=80, max=100) if obj.passed else fake.random_int(min=0, max=60)
    )
    weight = factory.LazyAttribute(lambda obj: fake.random_int(min=1, max=20))
    criticality = factory.LazyAttribute(lambda obj: 
        fake.random_element(elements=('critical', 'major', 'minor'))
    )
    evidence_found = factory.LazyAttribute(lambda obj: fake.text(max_nb_chars=200))
    evidence_location = factory.LazyAttribute(lambda obj: f'Section {fake.random_int(min=1, max=10)}')
    ai_confidence = factory.LazyAttribute(lambda obj: fake.random_int(min=60, max=99) / 100.0)
    failure_reason = factory.LazyAttribute(lambda obj: 
        fake.sentence() if not obj.passed else None
    )


# Sample PARC rules for testing
SAMPLE_PARC_RULES = [
    {
        "rule_id": "PARC-COMP-001",
        "description": "Project location and geographic coordinates must be clearly specified",
        "section": "2.1",
        "criticality": "critical",
        "weight": 20,
        "keywords": ["location", "coordinates", "geographic", "latitude", "longitude"],
        "required_phrases": ["geographic location", "coordinates"]
    },
    {
        "rule_id": "PARC-COMP-002", 
        "description": "Mineral resource estimates must follow JORC or similar standards",
        "section": "2.4",
        "criticality": "critical",
        "weight": 25,
        "keywords": ["resource", "estimate", "JORC", "classification", "tonnes"],
        "required_phrases": ["resource estimate", "mineral resource"]
    },
    {
        "rule_id": "PARC-COMP-003",
        "description": "Exploration methodology and sampling procedures must be documented",
        "section": "3.1",
        "criticality": "major",
        "weight": 15,
        "keywords": ["methodology", "sampling", "procedure", "technique", "analysis"],
        "required_phrases": ["sampling methodology", "exploration technique"]
    },
    {
        "rule_id": "PARC-COMP-004",
        "description": "Environmental impact assessment must be included",
        "section": "4.2",
        "criticality": "major", 
        "weight": 18,
        "keywords": ["environmental", "impact", "assessment", "ecological", "biodiversity"],
        "required_phrases": ["environmental impact", "environmental assessment"]
    },
    {
        "rule_id": "PARC-COMP-005",
        "description": "Community consultation and social impact must be addressed",
        "section": "4.3",
        "criticality": "major",
        "weight": 12,
        "keywords": ["community", "consultation", "social", "stakeholder", "engagement"],
        "required_phrases": ["community consultation", "social impact"]
    }
]


def create_sample_parc_rules_file():
    """Create a temporary PARC rules JSON file for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(SAMPLE_PARC_RULES, f, indent=2)
        return f.name


def create_test_pdf_content():
    """Create sample PDF content text for testing."""
    return f"""
    MINING EXPLORATION REPORT
    Project: {fake.company()} Gold Mine
    
    1. EXECUTIVE SUMMARY
    This report presents the findings of exploration activities conducted at the 
    {fake.company()} gold mining project located in {fake.city()}, {fake.country()}.
    
    2. PROJECT LOCATION
    The project is located at geographic coordinates:
    Latitude: {fake.latitude()}
    Longitude: {fake.longitude()}
    
    The project site covers approximately {fake.random_int(min=100, max=5000)} hectares
    in the {fake.city()} mining district.
    
    3. EXPLORATION METHODOLOGY
    Sampling methodology followed industry best practices with:
    - Grid sampling at 50m x 50m intervals
    - Diamond core drilling techniques
    - Chemical analysis using fire assay methods
    
    4. MINERAL RESOURCE ESTIMATES
    Resource estimates were prepared following JORC Code guidelines:
    - Indicated resources: {fake.random_int(min=100, max=1000)} tonnes @ {fake.random_int(min=1, max=10)}g/t Au
    - Inferred resources: {fake.random_int(min=50, max=500)} tonnes @ {fake.random_int(min=1, max=8)}g/t Au
    
    5. ENVIRONMENTAL CONSIDERATIONS
    Environmental impact assessment was conducted covering:
    - Water quality monitoring
    - Biodiversity surveys
    - Soil contamination assessment
    
    6. COMMUNITY ENGAGEMENT
    Community consultation sessions were held with local stakeholders
    to assess social impact and address concerns.
    
    7. CONCLUSIONS
    The exploration results indicate significant gold mineralization
    warranting further development activities.
    """


class TestDataManager:
    """Helper class for managing test data across test suites."""
    
    @staticmethod
    def create_complete_project_scenario(db_session):
        """
        Create a complete test scenario with users, projects, reports, and compliance results.
        
        Returns:
            dict: Dictionary containing all created test objects
        """
        # Create users with different roles
        admin = AdminUserFactory()
        compliance_officer = ComplianceOfficerFactory()
        project_manager = ProjectManagerFactory()
        viewer = UserFactory()
        
        # Create projects
        gold_project = GoldProjectFactory(owner=project_manager)
        copper_project = ProjectFactory(owner=project_manager, mineral_type='copper')
        
        # Create reports
        gold_report1 = ReportFactory(project=gold_project, uploader=project_manager)
        gold_report2 = ReportFactory(project=gold_project, uploader=compliance_officer)
        copper_report = ReportFactory(project=copper_project, uploader=project_manager)
        
        # Create compliance results
        gold_compliance1 = ComplianceResultFactory(
            project=gold_project, 
            report=gold_report1,
            analyzer=compliance_officer,
            overall_score=85
        )
        gold_compliance2 = ComplianceResultFactory(
            project=gold_project,
            report=gold_report2, 
            analyzer=compliance_officer,
            overall_score=92
        )
        copper_compliance = ComplianceResultFactory(
            project=copper_project,
            report=copper_report,
            analyzer=compliance_officer,
            overall_score=78
        )
        
        # Create rule results
        for compliance in [gold_compliance1, gold_compliance2, copper_compliance]:
            for i in range(5):  # Create 5 rule results per compliance result
                RuleResultFactory(compliance_result=compliance)
        
        # Commit using the session attribute if it's a db object, otherwise use commit directly
        if hasattr(db_session, 'session'):
            db_session.session.commit()
        else:
            db_session.commit()
        
        return {
            'users': {
                'admin': admin,
                'compliance_officer': compliance_officer,
                'project_manager': project_manager,
                'viewer': viewer
            },
            'projects': {
                'gold': gold_project,
                'copper': copper_project
            },
            'reports': {
                'gold_report1': gold_report1,
                'gold_report2': gold_report2,
                'copper_report': copper_report
            },
            'compliance_results': {
                'gold1': gold_compliance1,
                'gold2': gold_compliance2,
                'copper': copper_compliance
            }
        }
        
    @staticmethod
    def cleanup_test_data(db_session):
        """Clean up all test data from database."""
        # Clean up in reverse order of dependencies
        db_session.execute(db.text('DELETE FROM rule_results'))
        db_session.execute(db.text('DELETE FROM compliance_results'))
        db_session.execute(db.text('DELETE FROM audit_logs'))
        db_session.execute(db.text('DELETE FROM reports'))
        db_session.execute(db.text('DELETE FROM projects'))
        db_session.execute(db.text('DELETE FROM users'))
        db_session.commit()