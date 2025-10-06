"""
Authentication blueprint for user login, registration, and JWT management.
"""
from flask import Blueprint

auth_bp = Blueprint('auth', __name__)

from . import routes