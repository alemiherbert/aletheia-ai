#!/usr/bin/env python3
"""
Automated script to remove mocks from test files and make them production-ready.
This script:
1. Removes unittest.mock imports
2. Removes @patch decorators
3. Removes Mock() and MagicMock() instantiations
4. Simplifies test fixtures that use mocks
"""

import os
import re
import sys

def clean_test_file(filepath):
    """Clean a single test file of all mock-related code."""
    print(f"\nProcessing: {filepath}")
    
    with open(filepath, 'r') as f:
        lines = f.readlines()
    
    cleaned_lines = []
    skip_next = False
    in_patch_decorator = False
    decorator_depth = 0
    
    for i, line in enumerate(lines):
        # Skip mock import lines
        if re.search(r'from unittest\.mock import|import unittest\.mock', line):
            print(f"  Removed import: {line.strip()}")
            continue
        
        # Skip @patch decorators (including multi-line)
        if re.search(r'@patch\(', line):
            in_patch_decorator = True
            decorator_depth = line.count('(') - line.count(')')
            print(f"  Removed @patch decorator at line {i+1}")
            continue
        
        if in_patch_decorator:
            decorator_depth += line.count('(') - line.count(')')
            if decorator_depth <= 0:
                in_patch_decorator = False
            continue
        
        # Remove mock parameters from function signatures
        if 'def test_' in line or 'def ' in line:
            # Remove mock_* parameters
            cleaned_line = re.sub(r',\s*mock_\w+', '', line)
            cleaned_line = re.sub(r'\(mock_\w+,\s*', '(', cleaned_line)
            cleaned_line = re.sub(r'\(mock_\w+\)', '()', cleaned_line)
            if cleaned_line != line:
                print(f"  Cleaned function signature at line {i+1}")
                line = cleaned_line
        
        # Remove lines that only create mocks
        if re.search(r'^\s*(mock_\w+|.+)\s*=\s*(Mock|MagicMock)\(', line):
            print(f"  Removed mock creation: {line.strip()}")
            continue
        
        # Remove lines that configure mocks
        if re.search(r'^\s*mock_\w+\.([\w.]+)\s*=', line):
            print(f"  Removed mock configuration: {line.strip()}")
            continue
        
        # Remove with patch statements
        if re.search(r'with\s+patch\(', line):
            print(f"  Removed 'with patch' statement at line {i+1}")
            continue
        
        cleaned_lines.append(line)
    
    # Write back the cleaned content
    with open(filepath, 'w') as f:
        f.writelines(cleaned_lines)
    
    print(f"  ✓ Cleaned {filepath}")

def main():
    """Main function to process test files."""
    test_dir = 'tests'
    
    # List of test files to clean
    test_files = [
        'test_celery_tasks.py',
        'test_compliance_analyzer.py',
        'test_gemini_service.py', 
        'test_decorators.py',
        'test_rate_limiter.py',
        'test_metrics.py',
        'test_structured_logging.py',
        'test_security_fixes.py',
        'test_report_compliance_routes.py',
        'test_utils.py',
        'test_analyzer.py',
        'test_caching.py',
        'test_circuit_breaker.py',
    ]
    
    print("=" * 70)
    print("REMOVING MOCKS FROM TEST FILES")
    print("=" * 70)
    
    for test_file in test_files:
        filepath = os.path.join(test_dir, test_file)
        if os.path.exists(filepath):
            try:
                clean_test_file(filepath)
            except Exception as e:
                print(f"  ✗ Error processing {filepath}: {e}")
        else:
            print(f"  - File not found: {filepath}")
    
    print("\n" + "=" * 70)
    print("DONE!")
    print("=" * 70)
    print("\nNote: Some tests may need manual review for:")
    print("  - Function signatures with unused mock parameters")
    print("  - Test logic that depends on mocked return values")
    print("  - Fixtures that need to be updated")

if __name__ == '__main__':
    main()
