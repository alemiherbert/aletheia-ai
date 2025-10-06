#!/usr/bin/env python3
"""
Script to fix all datetime.utcnow() calls to datetime.now(timezone.utc)
"""
import os
import re

def fix_datetime_in_file(filepath):
    """Fix datetime.utcnow() calls in a single file."""
    with open(filepath, 'r') as f:
        content = f.read()
    
    original_content = content
    
    # Check if timezone import is needed
    needs_timezone_import = 'datetime.utcnow()' in content and ', timezone' not in content
    
    # Add timezone to import if needed
    if needs_timezone_import:
        # Pattern for: from datetime import datetime
        pattern1 = r'from datetime import datetime(\s*$|\s*\n)'
        if re.search(pattern1, content, re.MULTILINE):
            content = re.sub(
                pattern1,
                r'from datetime import datetime, timezone\1',
                content
            )
        
        # Pattern for: from datetime import datetime, other
        pattern2 = r'from datetime import datetime,'
        if re.search(pattern2, content):
            # Check if timezone is already there
            if 'timezone' not in content.split('from datetime import')[1].split('\n')[0]:
                content = re.sub(
                    r'from datetime import datetime,',
                    'from datetime import datetime, timezone,',
                    content
                )
    
    # Replace all datetime.utcnow() with datetime.now(timezone.utc)
    content = content.replace('datetime.utcnow()', 'datetime.now(timezone.utc)')
    
    # Only write if content changed
    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"✓ Fixed: {filepath}")
        return True
    return False

def main():
    """Main function to fix all files."""
    files_to_fix = [
        'app/users/routes.py',
        'app/rules/routes.py',
        'app/reports/routes.py',
        'app/projects/routes.py',
        'app/compliance/routes.py',
        'app/compliance/gemini_service_old.py',
        'app/celery_tasks.py',
        'app/health/__init__.py',
        'app/admin/routes.py',
        'app/utils/structured_logging.py',
        'app/utils/decorators.py',
        'app/utils/circuit_breaker.py',
    ]
    
    fixed_count = 0
    for filepath in files_to_fix:
        full_path = os.path.join('/home/alemi/aletheia-ai/backend', filepath)
        if os.path.exists(full_path):
            if fix_datetime_in_file(full_path):
                fixed_count += 1
        else:
            print(f"✗ File not found: {filepath}")
    
    print(f"\n✓ Fixed {fixed_count} files")

if __name__ == '__main__':
    main()
