"""
Integration tests for reports and compliance routes.
"""
import pytest
import tempfile
import json
from unittest.mock import patch, MagicMock
from flask_jwt_extended import create_access_token
from pathlib import Path

from app.models import User, Project, Report, ComplianceResult, UserRole, ReportStatus
from tests.conftest import create_test_user, create_test_project, create_test_report
from tests.factories import TestDataManager, create_test_pdf_content


@pytest.mark.routes
class TestReportRoutes:
    """Test cases for report API routes."""
    
    def test_upload_report_success(self, client, clean_db):
        """Test successful report upload."""
        user = create_test_user(role=UserRole.PROJECT_MANAGER)
        project = create_test_project(user.id)
        token = create_access_token(identity=user.id)
        
        # Create a temporary PDF file
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            tmp_file.write(b'%PDF-1.4 fake pdf content for testing')
            tmp_path = tmp_file.name
            
        try:
            with open(tmp_path, 'rb') as test_file:
                data = {
                    'title': 'Test Exploration Report',
                    'project_id': project.id,
                    'file': (test_file, 'test_report.pdf', 'application/pdf')
                }
                
                headers = {'Authorization': f'Bearer {token}'}
                response = client.post('/api/v1/reports/upload',
                                      data=data,
                                      headers=headers,
                                      content_type='multipart/form-data')
                
                assert response.status_code == 201
                data = response.get_json()
                assert data['report']['title'] == 'Test Exploration Report'
                assert data['report']['filename'] == 'test_report.pdf'
                assert data['report']['project_id'] == project.id
                
        finally:
            Path(tmp_path).unlink(missing_ok=True)
            
    def test_upload_report_invalid_file_type(self, client, clean_db):
        """Test report upload with invalid file type."""
        user = create_test_user(role=UserRole.PROJECT_MANAGER)
        project = create_test_project(user.id)
        token = create_access_token(identity=user.id)
        
        # Create a temporary text file (not allowed)
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as tmp_file:
            tmp_file.write(b'This is not a PDF file')
            tmp_path = tmp_file.name
            
        try:
            with open(tmp_path, 'rb') as test_file:
                data = {
                    'title': 'Invalid File Type',
                    'project_id': project.id,
                    'file': (test_file, 'test_file.txt', 'text/plain')
                }
                
                headers = {'Authorization': f'Bearer {token}'}
                response = client.post('/api/v1/reports/upload',
                                      data=data,
                                      headers=headers,
                                      content_type='multipart/form-data')
                
                assert response.status_code == 400
                data = response.get_json()
                assert 'file type not allowed' in data['error'].lower()
                
        finally:
            Path(tmp_path).unlink(missing_ok=True)
            
    def test_get_reports_list(self, client, clean_db):
        """Test getting list of reports."""
        user = create_test_user()
        project = create_test_project(user.id)
        report1 = create_test_report(project.id, user.id, title='Report 1')
        report2 = create_test_report(project.id, user.id, title='Report 2')
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get('/api/reports', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'reports' in data
        assert len(data['reports']) >= 2
        
    def test_get_report_by_id(self, client, clean_db):
        """Test getting specific report by ID."""
        user = create_test_user()
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get(f'/api/v1/reports/{report.id}', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['report']['id'] == report.id
        assert data['report']['title'] == report.title
        
    def test_delete_report_success(self, client, clean_db):
        """Test successful report deletion."""
        user = create_test_user(role=UserRole.PROJECT_MANAGER)
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.delete(f'/api/v1/reports/{report.id}', headers=headers)
        
        assert response.status_code == 200
        
        # Verify report was deleted
        deleted_report = Report.query.get(report.id)
        assert deleted_report is None
        
    def test_delete_report_unauthorized(self, client, clean_db):
        """Test report deletion by unauthorized user."""
        owner = create_test_user(email='owner@example.com', username='owner')
        other_user = create_test_user(email='other@example.com', username='other')
        project = create_test_project(owner.id)
        report = create_test_report(project.id, owner.id)
        
        token = create_access_token(identity=other_user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.delete(f'/api/v1/reports/{report.id}', headers=headers)
        
        assert response.status_code == 403


@pytest.mark.routes
class TestComplianceRoutes:
    """Test cases for compliance analysis API routes."""
    
    @patch('app.compliance.routes.ParcComplianceAnalyzer')
    def test_analyze_report_success(self, mock_analyzer_class, client, clean_db):
        """Test successful report compliance analysis."""
        user = create_test_user(role=UserRole.COMPLIANCE_OFFICER)
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id, status=ReportStatus.UPLOADED)
        
        # Mock analyzer
        mock_analyzer = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer
        mock_analyzer.analyze_report.return_value = {
            'overall_score': 85.5,
            'compliance_level': 'partially_compliant',
            'total_rules_checked': 10,
            'rules_passed': 8,
            'rules_failed': 2,
            'critical_failures': 0,
            'detailed_results': [],
            'recommendations': [],
            'processing_metadata': {
                'analysis_duration': 120.5,
                'ai_model_version': 'test-model-v1.0'
            }
        }
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.post(f'/api/v1/compliance/analyze/{report.id}',
                              headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'compliance_result' in data
        assert data['compliance_result']['overall_score'] == 85.5
        
        # Verify compliance result was saved to database
        compliance_result = ComplianceResult.query.filter_by(report_id=report.id).first()
        assert compliance_result is not None
        assert compliance_result.overall_score == 85.5
        
    def test_analyze_report_unauthorized(self, client, clean_db):
        """Test compliance analysis by unauthorized user."""
        user = create_test_user(role=UserRole.VIEWER)  # Viewer can't run analysis
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.post(f'/api/v1/compliance/analyze/{report.id}',
                              headers=headers)
        
        assert response.status_code == 403
        
    def test_analyze_report_already_processing(self, client, clean_db):
        """Test compliance analysis on report that's already being processed."""
        user = create_test_user(role=UserRole.COMPLIANCE_OFFICER)
        project = create_test_project(user.id)
        report = create_test_report(project.id, user.id, status=ReportStatus.PROCESSING)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.post(f'/api/v1/compliance/analyze/{report.id}',
                              headers=headers)
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'already being processed' in data['error']
        
    def test_get_compliance_results(self, client, clean_db):
        """Test getting compliance results for a project."""
        # Create test scenario
        scenario = TestDataManager.create_complete_project_scenario(clean_db)
        user = scenario['users']['compliance_officer']
        project = scenario['projects']['gold']
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get(f'/api/v1/compliance/results/{project.id}',
                             headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'compliance_results' in data
        assert len(data['compliance_results']) > 0
        
    def test_get_compliance_result_by_id(self, client, clean_db):
        """Test getting specific compliance result."""
        scenario = TestDataManager.create_complete_project_scenario(clean_db)
        user = scenario['users']['compliance_officer']
        compliance_result = scenario['compliance_results']['gold1']
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get(f'/api/v1/compliance/results/detail/{compliance_result.id}',
                             headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['compliance_result']['id'] == compliance_result.id
        assert 'rule_results' in data
        
    def test_get_compliance_statistics(self, client, clean_db):
        """Test getting compliance statistics."""
        scenario = TestDataManager.create_complete_project_scenario(clean_db)
        user = scenario['users']['admin']
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get('/api/v1/compliance/statistics', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'total_analyses' in data
        assert 'compliance_distribution' in data
        assert 'average_scores' in data
        
    def test_reanalyze_report(self, client, clean_db):
        """Test re-analyzing a report with existing compliance results."""
        scenario = TestDataManager.create_complete_project_scenario(clean_db)
        user = scenario['users']['compliance_officer']
        report = scenario['reports']['gold_report1']
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        with patch('app.compliance.routes.ParcComplianceAnalyzer') as mock_analyzer_class:
            mock_analyzer = MagicMock()
            mock_analyzer_class.return_value = mock_analyzer
            mock_analyzer.analyze_report.return_value = {
                'overall_score': 92.0,  # Better score than original
                'compliance_level': 'compliant',
                'total_rules_checked': 10,
                'rules_passed': 9,
                'rules_failed': 1,
                'critical_failures': 0,
                'detailed_results': [],
                'recommendations': [],
                'processing_metadata': {
                    'analysis_duration': 95.2,
                    'ai_model_version': 'test-model-v2.0'
                }
            }
            
            response = client.post(f'/api/v1/compliance/reanalyze/{report.id}',
                                  headers=headers)
            
            assert response.status_code == 200
            data = response.get_json()
            assert data['compliance_result']['overall_score'] == 92.0
            
    def test_export_compliance_report(self, client, clean_db):
        """Test exporting compliance results as PDF/Excel."""
        scenario = TestDataManager.create_complete_project_scenario(clean_db)
        user = scenario['users']['compliance_officer']
        compliance_result = scenario['compliance_results']['gold1']
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        # Test PDF export
        response = client.get(f'/api/v1/compliance/export/{compliance_result.id}?format=pdf',
                             headers=headers)
        
        assert response.status_code == 200
        assert response.content_type == 'application/pdf'
        
        # Test Excel export
        response = client.get(f'/api/v1/compliance/export/{compliance_result.id}?format=excel',
                             headers=headers)
        
        assert response.status_code == 200
        assert 'spreadsheet' in response.content_type or 'excel' in response.content_type