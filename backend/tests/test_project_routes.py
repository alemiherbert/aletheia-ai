"""
Integration tests for project routes.
"""
import pytest
from flask_jwt_extended import create_access_token

from app.models import User, Project, ProjectStatus, UserRole
from tests.conftest import create_test_user, create_test_project


@pytest.mark.routes
class TestProjectRoutes:
    """Test cases for project API routes."""
    
    def test_create_project_success(self, client, clean_db):
        """Test successful project creation."""
        user = create_test_user(role=UserRole.PROJECT_MANAGER)
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        project_data = {
            'name': 'New Mining Project',
            'description': 'A new gold exploration project in Ghana',
            'project_code': 'GHANA-GOLD-001',
            'mineral_type': 'gold',
            'location': 'Ashanti Region, Ghana'
        }
        
        response = client.post('/api/projects',
                              json=project_data,
                              headers=headers,
                              content_type='application/json')
        
        assert response.status_code == 201
        data = response.get_json()
        assert data['project']['name'] == project_data['name']
        assert data['project']['project_code'] == project_data['project_code']
        assert data['project']['owner_id'] == user.id
        
    def test_create_project_unauthorized(self, client, clean_db):
        """Test project creation without authentication."""
        project_data = {
            'name': 'Unauthorized Project',
            'project_code': 'UNAUTH-001'
        }
        
        response = client.post('/api/projects',
                              json=project_data,
                              content_type='application/json')
        
        assert response.status_code == 401
        
    def test_create_project_insufficient_permissions(self, client, clean_db):
        """Test project creation with insufficient permissions."""
        user = create_test_user(role=UserRole.VIEWER)  # Viewer can't create projects
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        project_data = {
            'name': 'Forbidden Project',
            'project_code': 'FORBIDDEN-001'
        }
        
        response = client.post('/api/projects',
                              json=project_data,
                              headers=headers,
                              content_type='application/json')
        
        assert response.status_code == 403
        
    def test_create_project_invalid_data(self, client, clean_db):
        """Test project creation with invalid data."""
        user = create_test_user(role=UserRole.PROJECT_MANAGER)
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        # Missing required fields
        project_data = {
            'description': 'Missing name and code'
        }
        
        response = client.post('/api/projects',
                              json=project_data,
                              headers=headers,
                              content_type='application/json')
        
        assert response.status_code == 400
        
    def test_get_projects_list(self, client, clean_db):
        """Test getting list of projects."""
        user = create_test_user()
        project1 = create_test_project(user.id, name='Project 1', project_code='PROJ-001')
        project2 = create_test_project(user.id, name='Project 2', project_code='PROJ-002')
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get('/api/projects', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'projects' in data
        assert len(data['projects']) >= 2
        
    def test_get_project_by_id(self, client, clean_db):
        """Test getting specific project by ID."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get(f'/api/v1/projects/{project.id}', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['project']['id'] == project.id
        assert data['project']['name'] == project.name
        
    def test_get_project_not_found(self, client, clean_db):
        """Test getting non-existent project."""
        user = create_test_user()
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get('/api/v1/projects/nonexistent-id', headers=headers)
        
        assert response.status_code == 404
        
    def test_update_project_success(self, client, clean_db):
        """Test successful project update."""
        user = create_test_user(role=UserRole.PROJECT_MANAGER)
        project = create_test_project(user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        update_data = {
            'name': 'Updated Project Name',
            'description': 'Updated description',
            'status': 'under_review'
        }
        
        response = client.put(f'/api/v1/projects/{project.id}',
                             json=update_data,
                             headers=headers,
                             content_type='application/json')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['project']['name'] == update_data['name']
        assert data['project']['status'] == update_data['status']
        
    def test_update_project_unauthorized(self, client, clean_db):
        """Test updating project by non-owner."""
        owner = create_test_user(email='owner@example.com', username='owner')
        other_user = create_test_user(email='other@example.com', username='other')
        project = create_test_project(owner.id)
        
        token = create_access_token(identity=other_user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        update_data = {'name': 'Unauthorized Update'}
        
        response = client.put(f'/api/v1/projects/{project.id}',
                             json=update_data,
                             headers=headers,
                             content_type='application/json')
        
        assert response.status_code == 403
        
    def test_delete_project_success(self, client, clean_db):
        """Test successful project deletion."""
        user = create_test_user(role=UserRole.ADMIN)  # Admin can delete
        project = create_test_project(user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.delete(f'/api/v1/projects/{project.id}', headers=headers)
        
        assert response.status_code == 200
        
        # Verify project was deleted
        deleted_project = Project.query.get(project.id)
        assert deleted_project is None
        
    def test_delete_project_insufficient_permissions(self, client, clean_db):
        """Test project deletion with insufficient permissions."""
        user = create_test_user(role=UserRole.VIEWER)  # Viewer can't delete
        project = create_test_project(user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.delete(f'/api/v1/projects/{project.id}', headers=headers)
        
        assert response.status_code == 403
        
    def test_get_project_reports(self, client, clean_db):
        """Test getting reports for a specific project."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get(f'/api/v1/projects/{project.id}/reports', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'reports' in data
        
    def test_get_project_compliance_history(self, client, clean_db):
        """Test getting compliance history for a project."""
        user = create_test_user()
        project = create_test_project(user.id)
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        response = client.get(f'/api/v1/projects/{project.id}/compliance-history', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'compliance_results' in data
        
    def test_search_projects(self, client, clean_db):
        """Test project search functionality."""
        user = create_test_user()
        project1 = create_test_project(user.id, name='Gold Mining Project', mineral_type='gold')
        project2 = create_test_project(user.id, name='Diamond Exploration', project_code='DIAMOND-001', mineral_type='diamond')
        
        token = create_access_token(identity=user.id)
        headers = {'Authorization': f'Bearer {token}'}
        
        # Search by mineral type
        response = client.get('/api/projects?mineral_type=gold', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        assert len(data['projects']) >= 1
        
        # Search by name
        response = client.get('/api/projects?search=Diamond', headers=headers)
        
        assert response.status_code == 200
        data = response.get_json()
        # Should find the diamond project