#!/usr/bin/env python3
"""
Script to remove mock-related imports and decorators from test files.
This makes tests production-ready by using real services instead of mocks.
"""
import os
import re
import glob

def remove_mock_imports(content):
    """Remove mock-related imports from file content."""
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Skip lines that only import mocks
        if re.match(r'^from unittest\.mock import.*$', line):
            continue
        if re.match(r'^import unittest\.mock.*$', line):
            continue
        # Keep the line if it imports other things besides mocks
        cleaned_lines.append(line)
    
    return '\n'.join(cleaned_lines)

def process_file(filepath):
    """Process a single test file to remove mocks."""
    print(f"Processing: {filepath}")
    
    with open(filepath, 'r') as f:
        content = f.read()
    
    original_content = content
    
    # Remove mock imports
    content = remove_mock_imports(content)
    
    # Note: We can't automatically remove @patch decorators safely
    # as they may span multiple lines and have complex logic
    # This will need manual intervention per file
    
    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"  ✓ Updated {filepath}")
        return True
    else:
        print(f"  - No changes needed for {filepath}")
        return False

def main():
    """Main function to process all test files."""
    test_files = glob.glob('tests/test_*.py')
    
    print(f"Found {len(test_files)} test files\n")
    
    updated_count = 0
    for test_file in sorted(test_files):
        if process_file(test_file):
            updated_count += 1
    
    print(f"\n{updated_count} files updated")
    print("\nNote: @patch decorators need to be removed manually.")
    print("Check each test file and remove @patch, Mock(), and MagicMock() usage.")

if __name__ == '__main__':
    main()
