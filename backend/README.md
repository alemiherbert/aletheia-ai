# Aletheia AI - Flask API

AI-powered compliance checker for mining exploration reports against the Pan African Public Reporting Standard (PARC).

## Features

### 🤖 **AI-Powered Analysis**
- **Gemini 2.5 Flash Integration**: Advanced document understanding and reasoning
- **Intelligent PDF Processing**: Native understanding of layouts, tables, and visual elements  
- **Contextual Compliance Evaluation**: Deep reasoning about PARC rule requirements
- **Evidence Extraction**: Specific text quotes supporting compliance findings
- **Confidence Scoring**: AI confidence levels for reliable analysis
- **Circuit Breakers**: Fault tolerance for external API calls

### 📊 **Compliance Management**
- **PARC 2023 Standard**: Complete digitized PARC rules with 97 compliance checks
- **Real-time Scoring**: Detailed compliance scoring with rule-by-rule breakdown
- **Structured Output**: Machine-readable JSON results for automation
- **Priority Recommendations**: Actionable guidance for compliance improvement
- **Audit Trail**: Complete activity logging and audit capabilities

### 🔧 **System Features**
- **User Authentication**: JWT-based authentication with role-based access control
- **Project Management**: Create and manage mining exploration projects
- **Report Upload**: Upload PDF reports for compliance analysis
- **Admin Dashboard**: Manage users and PARC rules
- **Hybrid Analysis**: AI-powered with traditional pattern-matching fallback

### ⚡ **Performance & Scalability** (New)
- **Async Task Processing**: Celery-based async document analysis
- **Redis Caching**: Smart caching for repeated analyses
- **Batch Processing**: Parallel processing of multiple documents
- **Rate Limiting**: API throttling and request limiting
- **Webhook Notifications**: Event-driven notifications

### 🛡️ **Security & Reliability** (New)
- **Input Validation**: Comprehensive validation and sanitization
- **Circuit Breakers**: Automatic failure recovery
- **Exception Hierarchy**: Structured error handling
- **File Security**: MIME type verification and malicious content detection

### 📊 **Monitoring & Observability** (New)
- **Health Checks**: Comprehensive service health monitoring
- **Prometheus Metrics**: Performance and usage metrics
- **Structured Logging**: JSON logs with correlation IDs
- **Request Tracking**: End-to-end request tracing

### 🐳 **Deployment** (New)
- **Docker Support**: Complete containerized deployment
- **Docker Compose**: Multi-service orchestration
- **Celery Workers**: Scalable task processing
- **Production Ready**: Gunicorn, health checks, graceful shutdown

## Architecture

### Blueprints Structure
- `/auth` - Authentication and user management
- `/projects` - Project CRUD operations
- `/reports` - Report upload and management
- `/compliance` - PARC compliance analysis
- `/rules` - PARC rules management (admin)
- `/users` - User administration

### User Roles
- **Admin**: Full system access
- **Compliance Officer**: Manage projects and run analyses
- **Project Manager**: Create projects and upload reports
- **Auditor**: View and review compliance results
- **Viewer**: Read-only access

## Installation

1. **Clone and Navigate**
   ```bash
   cd backend
   ```

2. **Create Virtual Environment**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Configuration**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. **🤖 AI Setup (Optional but Recommended)**
   ```bash
   # Get your Gemini API key from https://aistudio.google.com/apikey
   export GEMINI_API_KEY='your-api-key-here'
   
   # Or add to your .env file
   echo "GEMINI_API_KEY=your-api-key-here" >> .env
   
   # Test the integration
   python test_gemini_integration.py
   ```

6. **Database Setup**
   ```bash
   flask db init
   flask db migrate -m "Initial migration"
   flask db upgrade
   ```

7. **Run Development Server**
   ```bash
   python run.py
   ```

The API will be available at `http://localhost:5000`

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - User login
- `POST /api/auth/refresh` - Refresh JWT token
- `GET /api/auth/profile` - Get current user profile
- `PUT /api/auth/profile` - Update profile
- `POST /api/auth/change-password` - Change password
- `POST /api/auth/logout` - Logout

### Projects
- `GET /api/projects` - List projects
- `POST /api/projects` - Create project
- `GET /api/projects/{id}` - Get project details
- `PUT /api/projects/{id}` - Update project
- `DELETE /api/projects/{id}` - Delete project
- `POST /api/projects/{id}/archive` - Archive project
- `GET /api/projects/stats` - Project statistics

### Reports
- `GET /api/reports` - List reports
- `POST /api/reports` - Upload report
- `GET /api/reports/{id}` - Get report details
- `PUT /api/reports/{id}` - Update report metadata
- `DELETE /api/reports/{id}` - Delete report
- `GET /api/reports/{id}/download` - Download report file
- `GET /api/reports/stats` - Report statistics

### 🤖 AI-Powered Compliance Analysis
- `POST /api/compliance/check/{report_id}` - **AI-powered PARC analysis**
  ```json
  {
    "parc_version": "2023",
    "rules_subset": ["PARC-COMP-001", "PARC-COMP-002"],
    "force_reanalyze": false
  }
  ```
- `GET /api/compliance/results` - List compliance results with AI insights
- `GET /api/compliance/results/{id}` - Detailed results with evidence and confidence scores
- `GET /api/compliance/standards` - Available PARC standards
- `GET /api/compliance/rules/{version}` - Get PARC rules with AI validation methods
- `GET /api/compliance/stats` - Compliance statistics and AI performance metrics

### Rules Management (Admin)
- `GET /api/rules/{version}` - List PARC rules
- `POST /api/rules/{version}` - Create new rule
- `GET /api/rules/{version}/{rule_id}` - Get rule details
- `PUT /api/rules/{version}/{rule_id}` - Update rule
- `DELETE /api/rules/{version}/{rule_id}` - Delete rule
- `GET /api/rules/categories` - Rule categories
- `POST /api/rules/validate` - Validate rules

### User Management (Admin)
- `GET /api/users` - List users
- `POST /api/users` - Create user
- `GET /api/users/{id}` - Get user details
- `PUT /api/users/{id}` - Update user
- `POST /api/users/{id}/deactivate` - Deactivate user
- `POST /api/users/{id}/activate` - Activate user
- `POST /api/users/{id}/reset-password` - Reset password
- `GET /api/users/stats` - User statistics
- `GET /api/users/{id}/audit-log` - User audit log

### Health Check
- `GET /api/health` - API health status

## PARC Compliance Analysis

The system analyzes mining reports against digitized PARC rules:

### Rule Types
- **presence_metadata**: Checks for required information (Competent Person details)
- **content_validation**: Validates content requirements (experience, qualifications)
- **validation_crosscheck**: Cross-references external requirements (RPO membership)
- **presence_signature**: Verifies signatures and sign-offs

### Compliance Levels
- **Compliant**: 90%+ score, no critical failures
- **Partially Compliant**: 70%+ score, minor issues only
- **Non-Compliant**: <70% score or critical failures

### Analysis Features
- Rule-by-rule scoring with weights
- AI confidence levels
- Evidence extraction and location
- Detailed failure reasons
- Actionable recommendations

## File Structure

```
backend/
├── app/
│   ├── __init__.py          # App factory
│   ├── config.py            # Configuration
│   ├── models.py            # Database models
│   ├── auth/                # Authentication blueprint
│   ├── projects/            # Projects blueprint
│   ├── reports/             # Reports blueprint
│   ├── compliance/          # Compliance blueprint
│   │   └── analyzer.py      # PARC analyzer engine
│   ├── rules/               # Rules management blueprint
│   ├── users/               # User management blueprint
│   └── utils/               # Utilities and decorators
├── parc_rules/              # PARC rules JSON files
│   └── 2023/
│       ├── batch01.json
│       └── ...
├── uploads/                 # Uploaded files directory
├── run.py                   # Application entry point
├── requirements.txt         # Python dependencies
└── .env.example            # Environment variables template
```

## Development

### Database Migrations
```bash
flask db migrate -m "Description"
flask db upgrade
```

### Testing
```bash
pytest
pytest --cov=app  # With coverage
```

### Code Quality
```bash
# Format code
black app/
# Check imports
isort app/
# Lint code  
flake8 app/
```

## Production Deployment

1. **Environment Variables**: Configure production settings in `.env`
2. **Database**: Use PostgreSQL for production
3. **Web Server**: Deploy with Gunicorn + Nginx
4. **Security**: 
   - Change secret keys
   - Configure CORS origins
   - Enable HTTPS
   - Set up proper file permissions
5. **Monitoring**: Configure logging and monitoring
6. **Backup**: Set up database and file backups

### Docker Deployment (Optional)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "run:app"]
```

## 🤖 AI Integration Features

### Gemini 2.5 Flash Capabilities
- **Document Understanding**: Native PDF processing with layout awareness
- **Contextual Reasoning**: Deep understanding of PARC rule requirements  
- **Evidence Extraction**: Specific text quotes supporting findings
- **Confidence Scoring**: AI confidence levels (0.0-1.0) for each analysis
- **Structured Output**: Machine-readable JSON with nested compliance data
- **Multi-language Support**: Analysis in multiple languages
- **Large Document Support**: Up to 1000-page documents
- **Batch Processing**: Efficient analysis of multiple reports

### Analysis Features
```python
# AI-powered analysis example
from app.compliance.analyzer import ParcComplianceAnalyzer

analyzer = ParcComplianceAnalyzer(config=config, use_ai=True)
result = analyzer.analyze_report("mining_report.pdf")

print(f"AI Model: {result['ai_model_version']}")
print(f"Overall Score: {result['overall_score']:.1f}%")
print(f"Confidence: {result['rule_results'][0]['ai_confidence']:.2f}")
```

### Performance & Costs
- **Analysis Speed**: 30-120 seconds per document
- **Accuracy**: 85-95% agreement with expert reviewers  
- **Cost**: ~$0.05-$2.00 per report (based on complexity)
- **Reliability**: Automatic fallback to traditional methods

### Documentation
- 📚 [Complete Integration Guide](./GEMINI_INTEGRATION.md)
- 🧪 [Test Examples](./test_gemini_integration.py)
- 💡 [Usage Examples](./gemini_integration_example.py)

## License

Proprietary - Aletheia AI Mining Compliance System