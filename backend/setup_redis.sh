#!/bin/bash
#
# Redis Quick Setup Script for Aletheia AI
# This script helps set up Redis for local development
#

set -e

echo "🔧 Redis Setup for Aletheia AI"
echo "================================"
echo ""

# Function to check if Redis is installed
check_redis_installed() {
    if command -v redis-server &> /dev/null; then
        return 0
    else
        return 1
    fi
}

# Function to check if Redis is running
check_redis_running() {
    if redis-cli ping &> /dev/null; then
        return 0
    else
        return 1
    fi
}

# Function to check if Docker is installed
check_docker_installed() {
    if command -v docker &> /dev/null; then
        return 0
    else
        return 1
    fi
}

# Main menu
echo "Choose Redis setup method:"
echo ""
echo "1) Use Docker Compose (Recommended)"
echo "2) Use local Redis installation"
echo "3) Check Redis status"
echo "4) Test Redis connection"
echo "5) Exit"
echo ""
read -p "Enter your choice [1-5]: " choice

case $choice in
    1)
        echo ""
        echo "📦 Setting up Redis with Docker Compose..."
        echo ""
        
        if ! check_docker_installed; then
            echo "❌ Error: Docker is not installed."
            echo "Please install Docker first: https://docs.docker.com/get-docker/"
            exit 1
        fi
        
        if [ ! -f "docker-compose.yml" ]; then
            echo "❌ Error: docker-compose.yml not found"
            echo "Please run this script from the backend directory"
            exit 1
        fi
        
        echo "Starting Redis container..."
        docker-compose up -d redis
        
        echo ""
        echo "Waiting for Redis to be ready..."
        sleep 3
        
        if docker exec aletheia-redis redis-cli ping &> /dev/null; then
            echo "✅ Redis is running successfully!"
            echo ""
            docker-compose ps redis
            echo ""
            echo "Redis is accessible at: redis://localhost:6379/0"
            echo ""
            echo "Useful commands:"
            echo "  View logs:    docker-compose logs -f redis"
            echo "  Stop Redis:   docker-compose stop redis"
            echo "  Restart:      docker-compose restart redis"
            echo "  CLI access:   docker exec -it aletheia-redis redis-cli"
        else
            echo "❌ Redis container started but not responding"
            echo "Check logs with: docker-compose logs redis"
            exit 1
        fi
        ;;
        
    2)
        echo ""
        echo "🔧 Setting up local Redis installation..."
        echo ""
        
        if check_redis_installed; then
            echo "✅ Redis is already installed"
            REDIS_VERSION=$(redis-server --version | awk '{print $3}')
            echo "Version: $REDIS_VERSION"
        else
            echo "Redis is not installed. Installing..."
            
            if [[ "$OSTYPE" == "linux-gnu"* ]]; then
                echo "Detected Linux. Installing via apt..."
                sudo apt update
                sudo apt install -y redis-server
                sudo systemctl enable redis-server
                sudo systemctl start redis-server
            elif [[ "$OSTYPE" == "darwin"* ]]; then
                echo "Detected macOS. Installing via Homebrew..."
                if ! command -v brew &> /dev/null; then
                    echo "❌ Homebrew is not installed. Please install it first:"
                    echo "https://brew.sh"
                    exit 1
                fi
                brew install redis
                brew services start redis
            else
                echo "❌ Unsupported OS: $OSTYPE"
                echo "Please install Redis manually"
                exit 1
            fi
        fi
        
        echo ""
        echo "Starting Redis service..."
        
        if [[ "$OSTYPE" == "linux-gnu"* ]]; then
            sudo systemctl start redis-server
            sudo systemctl status redis-server --no-pager
        elif [[ "$OSTYPE" == "darwin"* ]]; then
            brew services restart redis
            brew services list | grep redis
        fi
        
        sleep 2
        
        if check_redis_running; then
            echo ""
            echo "✅ Redis is running successfully!"
            echo "Redis is accessible at: redis://localhost:6379/0"
        else
            echo "❌ Redis installed but not running"
            echo "Try starting it manually"
            exit 1
        fi
        ;;
        
    3)
        echo ""
        echo "📊 Checking Redis status..."
        echo ""
        
        # Check Docker Redis
        if check_docker_installed && docker ps | grep -q aletheia-redis; then
            echo "✅ Docker Redis container is running:"
            docker-compose ps redis
            echo ""
            if docker exec aletheia-redis redis-cli ping &> /dev/null; then
                echo "✅ Redis is responding to PING"
                echo ""
                echo "Redis Info:"
                docker exec aletheia-redis redis-cli INFO server | grep -E "redis_version|uptime_in_seconds|tcp_port"
            fi
        else
            echo "ℹ️  Docker Redis container is not running"
        fi
        
        echo ""
        
        # Check local Redis
        if check_redis_installed; then
            echo "✅ Local Redis is installed"
            REDIS_VERSION=$(redis-server --version | awk '{print $3}')
            echo "Version: $REDIS_VERSION"
            
            if check_redis_running; then
                echo "✅ Local Redis is running"
                redis-cli INFO server | grep -E "redis_version|uptime_in_seconds|tcp_port" || true
            else
                echo "⚠️  Local Redis is installed but not running"
            fi
        else
            echo "ℹ️  Local Redis is not installed"
        fi
        ;;
        
    4)
        echo ""
        echo "🧪 Testing Redis connection..."
        echo ""
        
        # Try Docker Redis first
        if check_docker_installed && docker ps | grep -q aletheia-redis; then
            echo "Testing Docker Redis..."
            if docker exec aletheia-redis redis-cli ping &> /dev/null; then
                echo "✅ Docker Redis PING: PONG"
                docker exec aletheia-redis redis-cli SET aletheia:test "Hello from Aletheia AI" > /dev/null
                TEST_VALUE=$(docker exec aletheia-redis redis-cli GET aletheia:test)
                echo "✅ SET/GET test: $TEST_VALUE"
                docker exec aletheia-redis redis-cli DEL aletheia:test > /dev/null
                echo "✅ Connection test successful!"
            else
                echo "❌ Docker Redis is not responding"
            fi
            echo ""
        fi
        
        # Try local Redis
        if check_redis_running; then
            echo "Testing local Redis..."
            if redis-cli ping &> /dev/null; then
                echo "✅ Local Redis PING: PONG"
                redis-cli SET aletheia:test "Hello from Aletheia AI" > /dev/null
                TEST_VALUE=$(redis-cli GET aletheia:test)
                echo "✅ SET/GET test: $TEST_VALUE"
                redis-cli DEL aletheia:test > /dev/null
                echo "✅ Connection test successful!"
            else
                echo "❌ Local Redis is not responding"
            fi
        else
            echo "ℹ️  Local Redis is not running"
        fi
        
        echo ""
        echo "Testing Python Redis connection..."
        python3 << 'EOF'
import sys
try:
    import redis
    r = redis.from_url('redis://localhost:6379/0', socket_connect_timeout=5)
    if r.ping():
        print("✅ Python redis library: Connected")
        r.set('aletheia:python_test', 'success')
        result = r.get('aletheia:python_test')
        print(f"✅ Python SET/GET test: {result.decode()}")
        r.delete('aletheia:python_test')
    else:
        print("❌ Python redis library: Connection failed")
        sys.exit(1)
except ImportError:
    print("❌ Python redis library not installed")
    print("Install with: pip install redis")
    sys.exit(1)
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)
EOF
        
        if [ $? -eq 0 ]; then
            echo ""
            echo "✅ All connection tests passed!"
            echo ""
            echo "Your .env file should contain:"
            echo "REDIS_URL=redis://localhost:6379/0"
        else
            echo ""
            echo "⚠️  Some tests failed. Please check Redis configuration."
        fi
        ;;
        
    5)
        echo "Exiting..."
        exit 0
        ;;
        
    *)
        echo "Invalid choice"
        exit 1
        ;;
esac

echo ""
echo "✨ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Make sure REDIS_URL is set in your .env file"
echo "2. Run tests: pytest tests/test_security_fixes.py -v"
echo "3. Start the application: python run.py"
echo ""
echo "For more information, see: REDIS_SETUP.md"
