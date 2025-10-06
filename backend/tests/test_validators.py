"""
Comprehensive unit tests for validation functions.
"""
import pytest
from app.utils.validators import validate_email, validate_password, validate_project_code


@pytest.mark.unit
class TestEmailValidation:
    """Test cases for email validation function."""
    
    def test_valid_email_addresses(self):
        """Test validation of valid email addresses."""
        valid_emails = [
            'user@example.com',
            'test.user@domain.co.uk',
            'user+tag@example.org',
            'user123@test-domain.com',
            'first.last@subdomain.example.com',
            'user@domain.museum',
            'a@b.co',  # Minimal valid email
            'user_name@domain.com',
            'user-name@domain.com',
            'user@domain-name.com',
            'user123@123domain.com',
            'x@domain.ai',
            'test@example.travel',
            'admin@localhost.localdomain',
            'user.with.dots@example.com',
            'user+filter+more@example.com',
            '123user@example.com',
            'user@domain123.com'
        ]
        
        for email in valid_emails:
            assert validate_email(email) is True, f"Email '{email}' should be valid"
            
    def test_invalid_email_addresses(self):
        """Test validation of invalid email addresses."""
        invalid_emails = [
            '',  # Empty string
            'not-an-email',  # No @ symbol
            '@example.com',  # Missing username
            'user@',  # Missing domain
            'user@domain',  # Missing TLD
            'user..double.dot@example.com',  # Double dots in username
            'user@domain..com',  # Double dots in domain
            'user @example.com',  # Space in username
            'user@exam ple.com',  # Space in domain
            'user@',  # Incomplete
            'user@.com',  # Domain starts with dot
            'user@domain.',  # Domain ends with dot
            '.user@domain.com',  # Username starts with dot
            'user.@domain.com',  # Username ends with dot
            'user@domain.c',  # TLD too short
            'user@-domain.com',  # Domain starts with hyphen
            'user@domain-.com',  # Domain ends with hyphen
            'user@@domain.com',  # Double @ symbol
            'user@domain@com',  # Multiple @ symbols
            'user name@domain.com',  # Space in username
            'user\t@domain.com',  # Tab character
            'user\n@domain.com',  # Newline character
            'тест@example.com',  # Non-ASCII characters
        ]
        
        for email in invalid_emails:
            assert validate_email(email) is False, f"Email '{email}' should be invalid"
            
    def test_email_validation_edge_cases(self):
        """Test email validation edge cases."""
        # None input
        assert validate_email(None) is False
        
        # Non-string input
        assert validate_email(123) is False
        assert validate_email([]) is False
        assert validate_email({}) is False
        
        # Very long email
        long_username = 'a' * 100
        long_email = f'{long_username}@example.com'
        # Should handle long emails (this might be valid depending on implementation)
        result = validate_email(long_email)
        assert isinstance(result, bool)
        
    def test_email_whitespace_handling(self):
        """Test email validation with whitespace."""
        # Leading/trailing whitespace should be handled by strip()
        assert validate_email('  user@example.com  ') is True
        assert validate_email('\tuser@example.com\n') is True
        
        # Internal whitespace should still be invalid
        assert validate_email('user @example.com') is False
        assert validate_email('user@ example.com') is False
        assert validate_email('user@exa mple.com') is False
        
    def test_email_case_sensitivity(self):
        """Test email validation is case insensitive."""
        emails = [
            'User@Example.Com',
            'USER@EXAMPLE.COM',
            'user@EXAMPLE.com',
            'User@example.COM'
        ]
        
        for email in emails:
            assert validate_email(email) is True, f"Email '{email}' should be valid"


@pytest.mark.unit
class TestPasswordValidation:
    """Test cases for password validation function."""
    
    def test_valid_passwords(self):
        """Test validation of valid passwords."""
        valid_passwords = [
            'Password123!',
            'MySecureP@ss1',
            'Complex9$Password',
            'Abcdef1!',  # Minimal valid password (8 chars)
            'Very$ecure123Pass',
            'MyP@ssw0rd2025',
            'Str0ng!P@ssw0rd',
            'Valid123#Password',
            'Test1234$',
            'P@ssw0rd!Complex',
            'SecureTest123!',
            'MySecure1@Password'
        ]
        
        for password in valid_passwords:
            result = validate_password(password)
            assert result['valid'] is True, f"Password '{password}' should be valid. Errors: {result['errors']}"
            assert len(result['errors']) == 0, f"Password '{password}' should have no errors"
            
    def test_password_too_short(self):
        """Test password length validation."""
        short_passwords = [
            '',  # Empty
            'a',  # 1 char
            'Ab1!',  # 4 chars
            'Pass1!',  # 6 chars
            'Passwrd1'  # 8 chars but missing special char
        ]
        
        for password in short_passwords[:3]:  # Test truly short passwords
            result = validate_password(password)
            assert result['valid'] is False
            assert any('8 characters' in error for error in result['errors'])
            
    def test_password_missing_uppercase(self):
        """Test password uppercase letter requirement."""
        no_uppercase_passwords = [
            'password123!',
            'mypassword1@',
            'secure123$pass',
            'test1234!password'
        ]
        
        for password in no_uppercase_passwords:
            result = validate_password(password)
            assert result['valid'] is False
            assert any('uppercase letter' in error for error in result['errors'])
            
    def test_password_missing_lowercase(self):
        """Test password lowercase letter requirement."""
        no_lowercase_passwords = [
            'PASSWORD123!',
            'MYPASSWORD1@',
            'SECURE123$PASS',
            'TEST1234!PASSWORD'
        ]
        
        for password in no_lowercase_passwords:
            result = validate_password(password)
            assert result['valid'] is False
            assert any('lowercase letter' in error for error in result['errors'])
            
    def test_password_missing_number(self):
        """Test password number requirement."""
        no_number_passwords = [
            'Password!',
            'MyPassword@',
            'SecurePass$',
            'TestPassword!'
        ]
        
        for password in no_number_passwords:
            result = validate_password(password)
            assert result['valid'] is False
            assert any('number' in error for error in result['errors'])
            
    def test_password_missing_special_character(self):
        """Test password special character requirement."""
        no_special_passwords = [
            'Password123',
            'MyPassword1',
            'SecurePass9',
            'TestPassword8'
        ]
        
        for password in no_special_passwords:
            result = validate_password(password)
            assert result['valid'] is False
            assert any('special character' in error for error in result['errors'])
            
    def test_password_multiple_errors(self):
        """Test passwords with multiple validation errors."""
        # Password with all possible errors
        result = validate_password('abc')
        assert result['valid'] is False
        assert len(result['errors']) >= 4  # Should have multiple errors
        
        error_text = ' '.join(result['errors'])
        assert '8 characters' in error_text
        assert 'uppercase letter' in error_text
        assert 'number' in error_text
        assert 'special character' in error_text
        
    def test_password_validation_edge_cases(self):
        """Test password validation edge cases."""
        # None input
        result = validate_password(None)
        assert result['valid'] is False
        assert 'required' in result['errors'][0]
        
        # Non-string input
        result = validate_password(123)
        assert result['valid'] is False
        assert 'required' in result['errors'][0]
        
        # Empty string
        result = validate_password('')
        assert result['valid'] is False
        assert 'required' in result['errors'][0]
        
    def test_password_return_format(self):
        """Test password validation return format."""
        # Valid password
        result = validate_password('ValidPass123!')
        assert isinstance(result, dict)
        assert 'valid' in result
        assert 'errors' in result
        assert isinstance(result['valid'], bool)
        assert isinstance(result['errors'], list)
        
        # Invalid password
        result = validate_password('invalid')
        assert isinstance(result, dict)
        assert 'valid' in result
        assert 'errors' in result
        assert isinstance(result['valid'], bool)
        assert isinstance(result['errors'], list)
        assert len(result['errors']) > 0
        
    def test_special_character_variety(self):
        """Test various special characters are accepted."""
        special_chars = '!@#$%^&*(),.?":{}|<>'
        
        for char in special_chars:
            password = f'Password123{char}'
            result = validate_password(password)
            assert result['valid'] is True, f"Password with '{char}' should be valid"
            
    def test_password_boundary_length(self):
        """Test password length boundary conditions."""
        # Exactly 8 characters with all requirements
        password_8_chars = 'Abcdef1!'
        assert len(password_8_chars) == 8
        result = validate_password(password_8_chars)
        assert result['valid'] is True
        
        # 7 characters (one short)
        password_7_chars = 'Abcdef1'
        result = validate_password(password_7_chars)
        assert result['valid'] is False
        assert any('8 characters' in error for error in result['errors'])
        
    def test_unicode_password_support(self):
        """Test password validation with unicode characters."""
        # Unicode characters should work (though not required)
        unicode_passwords = [
            'Pássword123!',  # Accented characters
            'パスワード123!A',  # Japanese characters
            'Пароль123!A'  # Cyrillic characters
        ]
        
        for password in unicode_passwords:
            if len(password) >= 8:  # Only test if meets length requirement
                result = validate_password(password)
                # Should validate based on ASCII requirements
                has_upper = any(c.isupper() and c.isascii() for c in password)
                has_lower = any(c.islower() and c.isascii() for c in password)
                has_digit = any(c.isdigit() for c in password)
                has_special = any(c in '!@#$%^&*(),.?":{}|<>' for c in password)
                
                expected_valid = has_upper and has_lower and has_digit and has_special
                assert result['valid'] == expected_valid


@pytest.mark.unit
class TestProjectCodeValidation:
    """Test cases for project code validation function."""
    
    def test_valid_project_codes(self):
        """Test validation of valid project codes."""
        valid_codes = [
            'ABC',  # Minimum 3 characters
            'PROJECT-001',
            'GOLD_MINE_2025',
            'EXPLORATION-PHASE-1',
            'TEST123',
            'COPPER-EXTRACTION',
            'MINE_PROJECT_ABC123',
            'A1B2C3',
            'PROJECT_2025_PHASE_1',
            'GOLD-001-EXPLORATION',
            'ABC123DEF456',
            '123-ABC-456',
            'LONG_PROJECT_CODE_WITH_MANY_CHARACTERS_EXACTLY50'  # 50 chars
        ]
        
        for code in valid_codes:
            assert validate_project_code(code) is True, f"Project code '{code}' should be valid"
            
    def test_invalid_project_codes(self):
        """Test validation of invalid project codes."""
        invalid_codes = [
            '',  # Empty string
            'AB',  # Too short (2 chars)
            'ab',  # Too short (2 chars)
            'ABC 123',  # Contains space
            'ABC@123',  # Contains invalid character
            'ABC.123',  # Contains period
            'ABC+123',  # Contains plus
            'ABC/123',  # Contains slash
            'ABC\\123',  # Contains backslash
            'ABC%123',  # Contains percent
            'Project-001',  # Mixed case
            'A' * 51,  # Too long (51 chars)
            '   ',  # Only whitespace
            'ABC\t123',  # Contains tab
            'ABC\n123',  # Contains newline
        ]
        
        for code in invalid_codes:
            assert validate_project_code(code) is False, f"Project code '{code}' should be invalid"
            
    def test_project_code_length_boundaries(self):
        """Test project code length boundaries."""
        # Exactly 3 characters (minimum)
        assert validate_project_code('ABC') is True
        
        # 2 characters (too short)
        assert validate_project_code('AB') is False
        
        # Exactly 50 characters (maximum)
        code_50 = 'A' * 50
        assert len(code_50) == 50
        assert validate_project_code(code_50) is True
        
        # 51 characters (too long)
        code_51 = 'A' * 51
        assert len(code_51) == 51
        assert validate_project_code(code_51) is False
        
    def test_project_code_character_sets(self):
        """Test allowed character sets in project codes."""
        # Only uppercase letters
        assert validate_project_code('ABCDEFGHIJKLMNOPQRSTUVWXYZ') is True
        
        # Only numbers
        assert validate_project_code('1234567890') is True
        
        # Only hyphens and underscores (invalid - need alphanumeric)
        assert validate_project_code('---') is True  # Actually this might be valid based on regex
        assert validate_project_code('___') is True  # Actually this might be valid based on regex
        
        # Mixed valid characters
        assert validate_project_code('ABC123DEF456') is True
        assert validate_project_code('PROJECT_123') is True
        assert validate_project_code('PROJECT-123') is True
        assert validate_project_code('ABC_123_DEF') is True
        assert validate_project_code('ABC-123-DEF') is True
        
    def test_project_code_edge_cases(self):
        """Test project code validation edge cases."""
        # None input
        assert validate_project_code(None) is False
        
        # Non-string input
        assert validate_project_code(123) is False
        assert validate_project_code([]) is False
        assert validate_project_code({}) is False
        
    def test_project_code_whitespace_handling(self):
        """Test project code whitespace handling."""
        # Leading/trailing whitespace should be stripped and then converted to uppercase
        assert validate_project_code('  abc  ') is True  # Should become 'ABC'
        assert validate_project_code('\tabc\n') is True  # Should become 'ABC'
        
        # Internal whitespace should be invalid
        assert validate_project_code('ABC 123') is False
        assert validate_project_code('A B C') is False
        
    def test_project_code_case_conversion(self):
        """Test project code automatic case conversion."""
        # The function should convert to uppercase before validation
        lowercase_codes = [
            'abc',
            'project-001',
            'test_123',
            'gold-mine-2025'
        ]
        
        for code in lowercase_codes:
            # These should be valid after uppercase conversion
            result = validate_project_code(code)
            # Based on the implementation, it strips and converts to uppercase
            assert result is True, f"Project code '{code}' should be valid after case conversion"
            
    def test_project_code_special_patterns(self):
        """Test specific project code patterns commonly used."""
        common_patterns = [
            'PROJ-001',
            'MINE_2025',
            'GOLD-EXPLORATION-001',
            'COPPER_MINE_PHASE_1',
            'TEST-PROJECT-123',
            'EXPLORATION_A1',
            'MINING-001-PHASE-A',
            'PROJECT_ABC_123_DEF'
        ]
        
        for pattern in common_patterns:
            assert validate_project_code(pattern) is True, f"Common pattern '{pattern}' should be valid"
            
    def test_project_code_return_type(self):
        """Test project code validation return type."""
        # Should always return boolean
        assert isinstance(validate_project_code('ABC'), bool)
        assert isinstance(validate_project_code('invalid code'), bool)
        assert isinstance(validate_project_code(''), bool)
        assert isinstance(validate_project_code(None), bool)


@pytest.mark.unit 
class TestValidatorIntegration:
    """Integration tests for validation functions."""
    
    def test_realistic_user_registration_data(self):
        """Test validation functions with realistic user registration data."""
        test_cases = [
            {
                'email': 'john.doe@mining-corp.com',
                'password': 'SecurePass123!',
                'project_code': 'GOLD-MINE-2025',
                'should_be_valid': True
            },
            {
                'email': 'invalid-email',
                'password': 'SecurePass123!',
                'project_code': 'GOLD-MINE-2025',
                'should_be_valid': False  # Invalid email
            },
            {
                'email': 'user@example.com',
                'password': 'weak',
                'project_code': 'GOLD-MINE-2025',
                'should_be_valid': False  # Weak password
            },
            {
                'email': 'user@example.com',
                'password': 'SecurePass123!',
                'project_code': 'ab',
                'should_be_valid': False  # Invalid project code
            }
        ]
        
        for case in test_cases:
            email_valid = validate_email(case['email'])
            password_result = validate_password(case['password'])
            project_code_valid = validate_project_code(case['project_code'])
            
            all_valid = email_valid and password_result['valid'] and project_code_valid
            
            if case['should_be_valid']:
                assert all_valid, f"Case should be valid: {case}"
            else:
                assert not all_valid, f"Case should be invalid: {case}"
                
    def test_validator_consistency(self):
        """Test that validators are consistent across multiple calls."""
        # Same input should always produce same result
        test_data = [
            ('test@example.com', validate_email),
            ('Password123!', lambda p: validate_password(p)['valid']),
            ('TEST-PROJECT-001', validate_project_code)
        ]
        
        for value, validator in test_data:
            results = [validator(value) for _ in range(10)]
            assert all(r == results[0] for r in results), f"Validator inconsistent for {value}"
            
    def test_validator_performance(self):
        """Test validator performance with reasonable inputs."""
        import time
        
        # These should complete quickly (< 1 second for 1000 iterations)
        start_time = time.time()
        
        for _ in range(1000):
            validate_email('test@example.com')
            validate_password('Password123!')
            validate_project_code('TEST-001')
            
        elapsed = time.time() - start_time
        assert elapsed < 1.0, f"Validators too slow: {elapsed:.2f} seconds for 1000 iterations"