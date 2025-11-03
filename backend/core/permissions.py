"""
Custom permissions for the Aletheia AI application.
"""
from rest_framework import permissions
from authentication.models import UserRole


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Custom permission to only allow owners of an object to edit it.
    """
    
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any request
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions are only allowed to the owner
        return obj.owner == request.user


class IsProjectOwner(permissions.BasePermission):
    """
    Permission to check if user is the project owner.
    """
    
    def has_object_permission(self, request, view, obj):
        # Check if object has owner attribute
        if hasattr(obj, 'owner'):
            return obj.owner == request.user
        # Check if object has project attribute (like Report)
        elif hasattr(obj, 'project'):
            return obj.project.owner == request.user
        return False


class IsAdminUser(permissions.BasePermission):
    """
    Permission to check if user is an admin.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            (request.user.role == UserRole.ADMIN or request.user.is_superuser)
        )


class IsComplianceOfficer(permissions.BasePermission):
    """
    Permission to check if user is a compliance officer.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER]
        )


class IsProjectManager(permissions.BasePermission):
    """
    Permission to check if user is a project manager or higher.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in [
                UserRole.ADMIN,
                UserRole.COMPLIANCE_OFFICER,
                UserRole.PROJECT_MANAGER
            ]
        )


class IsAuditor(permissions.BasePermission):
    """
    Permission to check if user is an auditor or higher.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in [
                UserRole.ADMIN,
                UserRole.COMPLIANCE_OFFICER,
                UserRole.AUDITOR
            ]
        )


class CanManageProjects(permissions.BasePermission):
    """
    Permission to check if user can manage projects.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.can_manage_projects()
        )


class CanManageRules(permissions.BasePermission):
    """
    Permission to check if user can manage PARC rules.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.can_manage_rules()
        )


class CanAnalyzeReports(permissions.BasePermission):
    """
    Permission to check if user can analyze reports.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.can_analyze_reports()
        )


class IsOwnerOrComplianceOfficer(permissions.BasePermission):
    """
    Permission to check if user is owner or compliance officer.
    Allows compliance officers to access all projects, while regular users
    can only access their own.
    """
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Admins and compliance officers can access everything
        if request.user.role in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER, UserRole.AUDITOR]:
            return True
        
        # Check ownership
        if hasattr(obj, 'owner'):
            return obj.owner == request.user
        elif hasattr(obj, 'project'):
            return obj.project.owner == request.user
        
        return False


class ReadOnly(permissions.BasePermission):
    """
    Permission to only allow read-only access.
    """
    
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS
