#!/usr/bin/env python3
"""
Fix indentation errors in test files after mock removal.
"""
import re
import sys

def fix_indentation(filepath):
    """Fix indentation issues in a Python file."""
    print(f"\nFixing indentation in: {filepath}")
    
    with open(filepath, 'r') as f:
        lines = f.readlines()
    
    fixed_lines = []
    changes_made = 0
    
    for i, line in enumerate(lines):
        # Fix lines that have extra indentation (more than 8 leading spaces where not needed)
        if line.strip() and not line.strip().startswith('#'):
            # Count leading spaces
            leading_spaces = len(line) - len(line.lstrip())
            
            # Check previous non-empty line for context
            prev_indent = 0
            for j in range(i-1, -1, -1):
                if lines[j].strip() and not lines[j].strip().startswith('#'):
                    prev_indent = len(lines[j]) - len(lines[j].lstrip())
                    break
            
            # If this line has way more indentation than expected
            if leading_spaces > prev_indent + 8 and not line.strip().startswith('"""'):
                # Reduce to reasonable indentation
                expected_indent = prev_indent if prev_indent > 0 else 4
                if 'def ' in lines[i-1] or 'class ' in lines[i-1]:
                    expected_indent = prev_indent + 4
                
                fixed_line = ' ' * expected_indent + line.lstrip()
                if fixed_line != line:
                    print(f"  Line {i+1}: Fixed indentation from {leading_spaces} to {expected_indent} spaces")
                    changes_made += 1
                    fixed_lines.append(fixed_line)
                    continue
        
        fixed_lines.append(line)
    
    if changes_made > 0:
        with open(filepath, 'w') as f:
            f.writelines(fixed_lines)
        print(f"  ✓ Fixed {changes_made} lines in {filepath}")
        return True
    else:
        print(f"  - No changes needed for {filepath}")
        return False

def main():
    """Fix indentation in all test files."""
    import glob
    
    test_files = glob.glob('tests/test_*.py')
    
    print("=" * 70)
    print("FIXING INDENTATION IN TEST FILES")
    print("=" * 70)
    
    fixed_count = 0
    for test_file in sorted(test_files):
        try:
            if fix_indentation(test_file):
                fixed_count += 1
        except Exception as e:
            print(f"  ✗ Error fixing {test_file}: {e}")
    
    print("\n" + "=" * 70)
    print(f"Fixed {fixed_count} files")
    print("=" * 70)
    
    print("\nNow checking for syntax errors...")
    print("Run: for f in tests/test_*.py; do python -m py_compile \"$f\" 2>&1 | head -3; done")

if __name__ == '__main__':
    main()
