"""
Reports blueprint for managing mining exploration report uploads and processing.
"""
from flask import Blueprint

reports_bp = Blueprint('reports', __name__)

from . import routes