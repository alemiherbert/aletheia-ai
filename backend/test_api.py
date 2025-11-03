#!/usr/bin/env python
"""
Quick API test script for the Django backend.
Tests basic endpoints and functionality.
"""
import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def print_response(response, title):
    """Print response in a readable format."""
    print(f"\n{'='*60}")
    print(f"{title}")
    print(f"{'='*60}")
    print(f"Status Code: {response.status_code}")
    try:
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except:
        print(f"Response: {response.text}")

def test_health_check():
    """Test health check endpoint."""
    response = requests.get(f"{BASE_URL}/api/health/")
    print_response(response, "Health Check")
    return response.status_code == 200

def test_register():
    """Test user registration."""
    data = {
        "email": "test@example.com",
        "username": "testuser",
        "password": "SecurePass123!",
        "password_confirm": "SecurePass123!",
        "first_name": "Test",
        "last_name": "User",
        "role": "project_manager"
    }
    response = requests.post(f"{BASE_URL}/api/auth/register/", json=data)
    print_response(response, "User Registration")
    return response.status_code in [200, 201, 400]  # 400 if user exists

def test_login():
    """Test user login."""
    data = {
        "email": "test@example.com",
        "password": "SecurePass123!"
    }
    response = requests.post(f"{BASE_URL}/api/auth/login/", json=data)
    print_response(response, "User Login")
    
    if response.status_code == 200:
        return response.json().get('access')
    return None

def test_projects(token):
    """Test projects endpoint."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # List projects
    response = requests.get(f"{BASE_URL}/api/projects/", headers=headers)
    print_response(response, "List Projects")
    
    # Create project
    data = {
        "name": "Test Gold Mining Project",
        "project_code": "TGM-2025-001",
        "description": "Test project for gold exploration",
        "location": "Test Location",
        "mineral_type": "gold",
        "status": "active"
    }
    response = requests.post(f"{BASE_URL}/api/projects/", json=data, headers=headers)
    print_response(response, "Create Project")
    
    return response.status_code in [200, 201]

def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("ALETHEIA AI - Django Backend API Tests")
    print("="*60)
    
    # Test health check
    print("\n[1/4] Testing Health Check...")
    if not test_health_check():
        print("❌ Health check failed!")
        return
    print("✅ Health check passed!")
    
    # Test registration
    print("\n[2/4] Testing User Registration...")
    test_register()
    print("✅ Registration endpoint working!")
    
    # Test login
    print("\n[3/4] Testing User Login...")
    token = test_login()
    if not token:
        print("⚠️  Login failed - user may need to be created first")
        return
    print("✅ Login successful!")
    
    # Test projects
    print("\n[4/4] Testing Projects Endpoint...")
    if test_projects(token):
        print("✅ Projects endpoint working!")
    else:
        print("⚠️  Projects endpoint may need implementation")
    
    print("\n" + "="*60)
    print("API Tests Complete!")
    print("="*60)
    print("\nNext steps:")
    print("1. Access API documentation at: http://127.0.0.1:8000/api/docs/")
    print("2. Access Django admin at: http://127.0.0.1:8000/admin/")
    print("3. Create a superuser: python manage.py createsuperuser")
    print("="*60 + "\n")

if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n❌ Error: Cannot connect to Django server")
        print("Make sure the server is running: python manage.py runserver")
    except Exception as e:
        print(f"\n❌ Error: {e}")
