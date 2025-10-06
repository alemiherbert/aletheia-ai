# Database Configuration Guide

## Overview

The Aletheia AI application now supports local SQLite databases for both development and testing environments, with the flexibility to use in-memory databases when preferred.

## Configuration by Environment

### Development Environment
- **Default**: Uses local SQLite file at `sqlite:///aletheia.db`
- **Location**: `backend/instance/aletheia.db`
- **Benefits**: Persistent data between runs, easy to inspect with SQLite browsers
- **Configuration**: Set in `DevelopmentConfig` class in `app/config.py`

### Testing Environment
- **Default**: Uses in-memory SQLite database `sqlite:///:memory:`
- **Benefits**: Fast, isolated, no cleanup needed
- **Alternative**: Can use local file by setting `TEST_DATABASE_URL` environment variable

### Production Environment
- **Default**: Uses local SQLite file at `sqlite:///aletheia.db`
- **Recommended**: Override with `DATABASE_URL` environment variable for production database (PostgreSQL, MySQL, etc.)

## Using Local Database Files for Testing

While tests use in-memory databases by default (for speed), you can switch to local file databases:

### Option 1: Environment Variable
```bash
export TEST_DATABASE_URL="sqlite:///test_aletheia.db"
pytest tests/
```

### Option 2: Modify Test Configuration
Edit `tests/conftest.py` and change the `SQLALCHEMY_DATABASE_URI` in the `test_config` dictionary.

## Database Files and .gitignore

All database files are properly ignored by git:
- `*.db`
- `*.sqlite`
- `*.sqlite3`
- `instance/*.db`
- `instance/test_*.db`

This ensures you won't accidentally commit local database files or test data.

## Inspecting Databases

### Development Database
The development database file is located at:
```
backend/instance/aletheia.db
```

You can inspect it using:
- SQLite Browser: `sqlite3 instance/aletheia.db`
- DB Browser for SQLite (GUI)
- VS Code SQLite extension

### Test Database (if using local files)
If you've set `TEST_DATABASE_URL` to use a local file, you can inspect the test database after test runs to debug issues.

## Database Initialization

### Development
```bash
cd backend
flask db upgrade  # Run migrations
python run.py     # Start the application
```

### Testing
Tests automatically create and teardown the database schema for each test session.

## Switching Between Database Types

### SQLite (Default for Dev/Test)
```python
SQLALCHEMY_DATABASE_URI = 'sqlite:///aletheia.db'
```

### In-Memory SQLite (Default for Tests)
```python
SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
```

### PostgreSQL (Recommended for Production)
```python
SQLALCHEMY_DATABASE_URI = 'postgresql://user:password@localhost:5432/aletheia'
```

### MySQL
```python
SQLALCHEMY_DATABASE_URI = 'mysql://user:password@localhost:3306/aletheia'
```

## Troubleshooting

### "unable to open database file" Error
This usually means the directory doesn't exist. The `instance/` directory should be created automatically, but you can create it manually:
```bash
mkdir -p backend/instance
```

### Permission Issues
Ensure the application has write permissions to the directory containing the database file:
```bash
chmod 755 backend/instance
```

### Database Locked
SQLite databases can only handle one writer at a time. If you get "database is locked" errors:
1. Close any SQLite browser tools
2. Ensure no other process is accessing the database
3. Consider using PostgreSQL for multi-user scenarios

## Performance Considerations

- **In-Memory**: Fastest for tests, but data is lost when process ends
- **Local SQLite File**: Good for development, persistent data, slower than in-memory
- **PostgreSQL/MySQL**: Best for production, handles concurrent access, requires separate server

## Migration from In-Memory to File-Based

The key changes made:
1. **config.py**: TestingConfig can use local file via `TEST_DATABASE_URL` env var
2. **conftest.py**: Supports environment variable override for test database location
3. **.gitignore**: All database files are ignored to prevent accidental commits

Tests continue to use in-memory databases by default for speed, but you have the flexibility to use local files when needed for debugging or persistence.
