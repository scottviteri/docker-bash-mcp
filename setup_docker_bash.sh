#!/bin/bash
# Setup script for Docker Bash MCP Server

set -e

echo "========================================="
echo "Docker Bash MCP Server Setup"
echo "========================================="
echo ""

# Check Python version
echo "1. Checking Python version..."
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)

if [ "$PYTHON_MAJOR" -lt 3 ] || { [ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 10 ]; }; then
    echo "❌ Python 3.10+ required (found $PYTHON_VERSION)"
    exit 1
fi
echo "✓ Python $PYTHON_VERSION"
echo ""

# Check Docker
echo "2. Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed"
    echo ""
    echo "Please install Docker:"
    echo "  macOS: https://docs.docker.com/desktop/install/mac-install/"
    echo "  Linux: https://docs.docker.com/engine/install/"
    echo "  Windows: https://docs.docker.com/desktop/install/windows-install/"
    exit 1
fi

DOCKER_VERSION=$(docker --version 2>&1)
echo "✓ $DOCKER_VERSION"

# Check if Docker is running
if ! docker ps &> /dev/null; then
    echo "❌ Docker is installed but not running"
    echo "Please start Docker Desktop and try again"
    exit 1
fi
echo "✓ Docker is running"
echo ""

# Pull Alpine image
echo "3. Pulling Alpine Linux image (lightweight)..."
docker pull alpine:latest --quiet || {
    echo "❌ Failed to pull Alpine image"
    exit 1
}
echo "✓ Alpine image ready"
echo ""

# Install Python dependencies
echo "4. Installing Python dependencies..."
pip install --upgrade pip --quiet
pip install "mcp[cli]" pydantic --quiet || {
    echo "❌ Failed to install dependencies"
    exit 1
}
echo "✓ Dependencies installed"
echo ""

# Make server executable
echo "5. Making server executable..."
chmod +x docker_bash_mcp.py
echo "✓ Server is executable"
echo ""

# Test imports
echo "6. Testing imports..."
python3 -c "from mcp.server.fastmcp import FastMCP; from pydantic import BaseModel" || {
    echo "❌ Import test failed"
    exit 1
}
echo "✓ All imports working"
echo ""

# Test syntax
echo "7. Testing Python syntax..."
python3 -m py_compile docker_bash_mcp.py || {
    echo "❌ Syntax check failed"
    exit 1
}
echo "✓ Syntax check passed"
echo ""

# Test Docker execution
echo "8. Testing Docker bash execution..."
TEST_OUTPUT=$(docker run --rm alpine:latest /bin/sh -c "echo 'Docker test successful'" 2>&1)
if [[ "$TEST_OUTPUT" == *"Docker test successful"* ]]; then
    echo "✓ Docker execution works"
else
    echo "❌ Docker execution failed"
    echo "Output: $TEST_OUTPUT"
    exit 1
fi
echo ""

# Get config path based on OS
echo "========================================="
echo "Configuration"
echo "========================================="
echo ""

if [[ "$OSTYPE" == "darwin"* ]]; then
    CONFIG_PATH="$HOME/Library/Application Support/Claude/claude_desktop_config.json"
elif [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    CONFIG_PATH="$APPDATA/Claude/claude_desktop_config.json"
else
    CONFIG_PATH="$HOME/.config/Claude/claude_desktop_config.json"
fi

SERVER_PATH="$(pwd)/docker_bash_mcp.py"

echo "Add this to your Claude configuration:"
echo ""
echo "Config file: $CONFIG_PATH"
echo ""
cat << EOF
{
  "mcpServers": {
    "docker-bash": {
      "command": "python3",
      "args": [
        "$SERVER_PATH"
      ]
    }
  }
}
EOF
echo ""
echo ""

# Offer to create/update config
echo "Would you like to automatically update your configuration? (y/n)"
read -r response

if [[ "$response" =~ ^[Yy]$ ]]; then
    mkdir -p "$(dirname "$CONFIG_PATH")"
    
    if [ -f "$CONFIG_PATH" ]; then
        # Backup existing config
        cp "$CONFIG_PATH" "${CONFIG_PATH}.backup.$(date +%Y%m%d_%H%M%S)"
        echo "✓ Backed up existing config"
        
        # Add our server to existing config
        python3 << PYEOF
import json
with open('$CONFIG_PATH', 'r') as f:
    config = json.load(f)

if 'mcpServers' not in config:
    config['mcpServers'] = {}

config['mcpServers']['docker-bash'] = {
    'command': 'python3',
    'args': ['$SERVER_PATH']
}

with open('$CONFIG_PATH', 'w') as f:
    json.dump(config, f, indent=2)
PYEOF
        echo "✓ Updated configuration"
    else
        # Create new config
        cat > "$CONFIG_PATH" << EOF
{
  "mcpServers": {
    "docker-bash": {
      "command": "python3",
      "args": [
        "$SERVER_PATH"
      ]
    }
  }
}
EOF
        echo "✓ Created new configuration"
    fi
    echo ""
    echo "⚠️  Please restart Claude Desktop for changes to take effect"
fi

echo ""
echo "========================================="
echo "Customization"
echo "========================================="
echo ""
echo "To customize volume mounts, edit docker_bash_mcp.py:"
echo ""
echo "  VOLUME_MOUNTS = {"
echo "      \"/your/local/path\": \"/container/path\","
echo "  }"
echo ""
echo "Current mounts:"
python3 << 'PYEOF'
import sys
sys.path.insert(0, '.')
import docker_bash_mcp
for host, container in docker_bash_mcp.VOLUME_MOUNTS.items():
    print(f"  {host} -> {container}")
PYEOF
echo ""

echo "========================================="
echo "Setup Complete!"
echo "========================================="
echo ""
echo "Next steps:"
echo "1. Restart Claude Desktop (if you updated config)"
echo "2. Test with: docker run --rm alpine:latest echo 'Hello!'"
echo "3. Ask Claude to:"
echo "   - 'List available volume mounts'"
echo "   - 'Execute: ls -la /workspace'"
echo "   - 'Show me what's in my ClaudeFolder'"
echo ""
echo "Available tools:"
echo "  • execute_bash_docker - Run bash commands with Docker"
echo "  • list_mounts - Show available volume mounts"
echo "  • install_package - Install Alpine packages"
echo ""
echo "Documentation: See DOCKER_BASH_README.md"
echo ""
