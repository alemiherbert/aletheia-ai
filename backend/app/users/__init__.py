"""
Users blueprint for user management and administration.
"""
from flask import Blueprint

users_bp = Blueprint('users', __name__)

from . import routes