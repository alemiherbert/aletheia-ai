"""
Rules blueprint for managing PARC compliance rules (admin functionality).
"""
from flask import Blueprint

rules_bp = Blueprint('rules', __name__)

from . import routes