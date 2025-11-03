#!/bin/bash
# Quick start script for the Django backend

echo "=========================================="
echo "Aletheia AI - Django Backend Quick Start"
echo "=========================================="
echo ""

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

# Check if migrations exist
if [ ! -d "authentication/migrations" ] || [ -z "$(ls -A authentication/migrations/*.py 2>/dev/null | grep -v __init__)" ]; then
    echo "Creating migrations..."
    python manage.py makemigrations
fi

# Apply migrations
echo "Applying migrations..."
python manage.py migrate

# Check if superuser exists (skip if db is fresh)
echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "To run the development server:"
echo "  python manage.py runserver"
echo ""
echo "To create a superuser (for admin access):"
echo "  python manage.py createsuperuser"
echo ""
echo "Useful URLs:"
echo "  - API Root: http://127.0.0.1:8000/api/"
echo "  - Admin: http://127.0.0.1:8000/admin/"
echo "  - API Docs: http://127.0.0.1:8000/api/docs/"
echo ""
echo "To test the API:"
echo "  python test_api.py"
echo ""
