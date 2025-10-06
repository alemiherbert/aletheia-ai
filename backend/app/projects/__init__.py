"""
Projects blueprint for managing mining exploration projects.
"""
from flask import Blueprint

projects_bp = Blueprint('projects', __name__)

from . import routes