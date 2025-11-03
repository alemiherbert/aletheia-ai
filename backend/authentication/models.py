"""
User models for authentication.
"""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.contrib.auth.hashers import make_password, check_password
from django.db import models
from django.utils import timezone
from core.models import TimestampedModel


class UserRole(models.TextChoices):
    """User role choices."""
    ADMIN = 'admin', 'Administrator'
    COMPLIANCE_OFFICER = 'compliance_officer', 'Compliance Officer'
    PROJECT_MANAGER = 'project_manager', 'Project Manager'
    AUDITOR = 'auditor', 'Auditor'
    VIEWER = 'viewer', 'Viewer'


class UserManager(BaseUserManager):
    """Custom user manager."""
    
    def create_user(self, email, username, password=None, **extra_fields):
        """Create and save a regular user."""
        if not email:
            raise ValueError('Users must have an email address')
        if not username:
            raise ValueError('Users must have a username')
        
        email = self.normalize_email(email)
        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, username, password=None, **extra_fields):
        """Create and save a superuser."""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('role', UserRole.ADMIN)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, username, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, TimestampedModel):
    """Custom user model with role-based access control."""
    
    email = models.EmailField(unique=True, db_index=True)
    username = models.CharField(max_length=80, unique=True, db_index=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.VIEWER
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    last_login = models.DateTimeField(null=True, blank=True)
    password_history = models.JSONField(default=list, blank=True)
    
    objects = UserManager()
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name']
    
    class Meta:
        verbose_name = 'user'
        verbose_name_plural = 'users'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.email
    
    @property
    def full_name(self):
        """Get user's full name."""
        return f"{self.first_name} {self.last_name}"
    
    def set_password(self, raw_password):
        """
        Set password with history tracking to prevent reuse.
        """
        # Check against password history (last 5 passwords)
        if raw_password:
            history = self.password_history or []
            for old_hash in history[-5:]:
                if check_password(raw_password, old_hash):
                    from core.exceptions import ValidationError
                    raise ValidationError(
                        "Cannot reuse recent passwords. Please choose a different password."
                    )
            
            # Save current password to history before updating
            if self.password:
                history = list(history)
                history.append(self.password)
                self.password_history = history[-5:]  # Keep only last 5
        
        super().set_password(raw_password)
    
    def update_last_login(self):
        """Update last login timestamp."""
        self.last_login = timezone.now()
        self.save(update_fields=['last_login'])
    
    def has_role(self, role):
        """Check if user has a specific role."""
        if isinstance(role, str):
            return self.role == role
        return self.role in role
    
    def is_admin(self):
        """Check if user is an admin."""
        return self.role == UserRole.ADMIN or self.is_superuser
    
    def can_manage_projects(self):
        """Check if user can manage projects."""
        return self.role in [
            UserRole.ADMIN,
            UserRole.COMPLIANCE_OFFICER,
            UserRole.PROJECT_MANAGER
        ]
    
    def can_manage_rules(self):
        """Check if user can manage PARC rules."""
        return self.role in [UserRole.ADMIN, UserRole.COMPLIANCE_OFFICER]
    
    def can_analyze_reports(self):
        """Check if user can analyze reports."""
        return self.role in [
            UserRole.ADMIN,
            UserRole.COMPLIANCE_OFFICER,
            UserRole.PROJECT_MANAGER
        ]
