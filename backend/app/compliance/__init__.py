"""
Compliance blueprint for PARC standard compliance checking and analysis.
"""
from flask import Blueprint

compliance_bp = Blueprint('compliance', __name__)

from . import routes