#!/usr/bin/env python3
"""
Test runner script for Aletheia AI backend tests.

Usage:
    python run_tests.py                    # Run all tests
    python run_tests.py --unit            # Run only unit tests
    python run_tests.py --integration     # Run only integration tests
    python run_tests.py --coverage        # Run with coverage report
    python run_tests.py --verbose         # Verbose output
    python run_tests.py --fast            # Skip slow tests
"""

import sys
import subprocess
import argparse
from pathlib import Path


def run_command(cmd, description=""):
    """Run a command and return the result."""
    if description:
        print(f"\n{description}")
        print("-" * len(description))
    
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description='Run Aletheia AI backend tests')
    parser.add_argument('--unit', action='store_true', 
                       help='Run only unit tests')
    parser.add_argument('--integration', action='store_true',
                       help='Run only integration tests')
    parser.add_argument('--coverage', action='store_true',
                       help='Generate coverage report')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Verbose output')
    parser.add_argument('--fast', action='store_true',
                       help='Skip slow tests')
    parser.add_argument('--file', '-f', type=str,
                       help='Run specific test file')
    parser.add_argument('--function', type=str,
                       help='Run specific test function')
    
    args = parser.parse_args()
    
    # Build pytest command
    cmd = ['python', '-m', 'pytest']
    
    # Add test selection
    if args.unit:
        cmd.extend(['-m', 'unit'])
    elif args.integration:
        cmd.extend(['-m', 'integration'])
    elif args.file:
        cmd.append(f'tests/{args.file}')
        if args.function:
            cmd[-1] += f'::{args.function}'
    
    # Add options
    if args.verbose:
        cmd.append('-vv')
    else:
        cmd.append('-v')
    
    if args.fast:
        cmd.extend(['-m', 'not slow'])
    
    if args.coverage:
        cmd.extend(['--cov=app', '--cov-report=html', '--cov-report=term-missing'])
    
    # Add default options
    cmd.extend(['--tb=short'])
    
    # Run the tests
    print("=" * 80)
    print("ALETHEIA AI BACKEND TEST SUITE")
    print("=" * 80)
    
    exit_code = run_command(cmd, "Running Tests")
    
    if exit_code == 0:
        print("\n" + "=" * 50)
        print("✅ ALL TESTS PASSED!")
        print("=" * 50)
        
        if args.coverage:
            print("\n📊 Coverage report generated in htmlcov/index.html")
    else:
        print("\n" + "=" * 50)
        print("❌ SOME TESTS FAILED!")
        print("=" * 50)
    
    return exit_code


if __name__ == '__main__':
    sys.exit(main())