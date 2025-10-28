# Docker Bash MCP Server

A Model Context Protocol (MCP) server that provides secure bash command execution through isolated Docker containers. Enable Claude Desktop to run bash commands on your local filesystem with configurable volume mounts and automatic cleanup.

[![MCP](https://img.shields.io/badge/MCP-Compatible-blue)](https://modelcontextprotocol.io/)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-required-blue.svg)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

This MCP server solves the challenge of giving AI assistants safe, controlled access to your local filesystem by:
- Running bash commands in **isolated Docker containers**
- Mounting **only the directories you specify**
- Providing a **clean environment** for each command
- **Automatically destroying** containers after execution

## Features

✅ **Secure Isolation** - Each command runs in a fresh Alpine Linux container  
✅ **Configurable Access** - Mount only the directories you want accessible  
✅ **Zero Persistence** - Containers are destroyed after execution  
✅ **Package Management** - Install Alpine packages on-demand with `apk`  
✅ **Error Handling** - Proper error codes, stderr capture, and timeout support  
✅ **Cross-Platform** - Works on Linux, macOS, and Windows with WSL

## Prerequisites

1. **Docker** - [Install Docker Desktop](https://docs.docker.com/get-docker/)
   - Ensure Docker daemon is running
   - Verify with: `docker ps`

2. **Python 3.10+**
   - Check version: `python3 --version`

3. **Claude Desktop** - [Download here](https://claude.ai/download)

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/scottwviteri/docker-bash-mcp.git
cd docker-bash-mcp

# 2. Run the setup script
chmod +x setup_docker_bash.sh docker_bash_mcp.py
./setup_docker_bash.sh

# 3. Restart Claude Desktop

# 4. Test it!
# In Claude Desktop, ask: "List available volume mounts"
```

## Configuration

### Volume Mounts

Edit `docker_bash_mcp.py` to customize which directories are accessible:

```python
VOLUME_MOUNTS = {
    "/path/on/your/host": "/workspace/mount_name",
    "/another/path": "/workspace/another",
    # Add more as needed
}
```

**Example**:
```python
VOLUME_MOUNTS = {
    "/home/user/projects": "/workspace/projects",
    "/home/user/documents": "/workspace/documents",
}
```

### Other Settings

```python
DEFAULT_WORKING_DIR = "/workspace"  # Starting directory in container
DEFAULT_IMAGE = "alpine:latest"      # Docker image (lightweight Alpine Linux)
COMMAND_TIMEOUT = 120                # Seconds before command times out
CHARACTER_LIMIT = 25000              # Max output size
```

### Claude Desktop Configuration

The setup script automatically updates your config, but you can manually edit:

**Location**:
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

**Content**:
```json
{
  "mcpServers": {
    "docker-bash": {
      "command": "python3",
      "args": [
        "/absolute/path/to/docker_bash_mcp.py"
      ]
    }
  }
}
```

**Using a virtual environment?** Use the full path to your venv's Python:
```json
{
  "mcpServers": {
    "docker-bash": {
      "command": "/path/to/venv/bin/python3",
      "args": ["/path/to/docker_bash_mcp.py"]
    }
  }
}
```

## Available Tools

### 1. execute_bash_docker

Execute bash commands in a Docker container.

**Parameters**:
- `command` (required): Bash command to execute
- `working_directory` (optional): Working directory inside container
- `timeout` (optional): Command timeout in seconds (default: 120)

**Examples**:

```python
# List files
{"command": "ls -la /workspace"}

# Search for patterns
{"command": "grep -r 'TODO' /workspace"}

# Complex pipeline
{"command": "find /workspace -name '*.py' | wc -l"}

# Install and use tools
{"command": "apk add jq && cat data.json | jq '.field'"}

# Custom working directory
{
    "command": "pwd && ls",
    "working_directory": "/workspace/projects"
}
```

**Response**:
```json
{
  "success": true,
  "stdout": "command output",
  "stderr": "",
  "returncode": 0,
  "working_directory": "/workspace",
  "docker_image": "alpine:latest"
}
```

### 2. list_mounts

Display all available volume mounts.

**Parameters**:
- `response_format` (optional): `"json"` (default) or `"raw"`

**Response**:
```json
{
  "total_mounts": 2,
  "default_working_directory": "/workspace",
  "docker_image": "alpine:latest",
  "mounts": [
    {
      "host_path": "/home/user/projects",
      "container_path": "/workspace/projects",
      "exists": true,
      "readable": true,
      "writable": true
    }
  ]
}
```

### 3. install_package

Test if an Alpine package can be installed.

**Parameters**:
- `package_name` (required): Name of Alpine package

**Note**: Packages must be installed per command since containers are ephemeral:
```bash
apk add curl && curl https://example.com
```

## Usage Examples

### File Operations
```
User: What Python files are in my projects directory?
Claude: [uses execute_bash_docker with find command]
```

### Code Analysis
```
User: Count total lines of Python code
Claude: [uses: find /workspace -name '*.py' -exec wc -l {} \; | awk '{sum+=$1} END {print sum}']
```

### Content Search
```
User: Find all TODOs in my codebase
Claude: [uses: grep -r 'TODO' /workspace]
```

### Data Processing
```
User: Extract all email addresses from text files
Claude: [uses: grep -rE '\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b' /workspace]
```

## Testing Your Server

### Using MCP Inspector

The official MCP Inspector provides a visual interface for testing:

```bash
npx @modelcontextprotocol/inspector python3 docker_bash_mcp.py
```

This opens a web UI at `http://localhost:6274` where you can:
- View available tools
- Test commands interactively
- See request/response messages
- Debug issues

### Command Line Testing

```bash
# List available tools
echo '{"jsonrpc":"2.0","method":"tools/list","id":1}' | python3 docker_bash_mcp.py | jq

# Test a command
echo '{"jsonrpc":"2.0","method":"tools/call","id":2,"params":{"name":"execute_bash_docker","arguments":{"command":"ls -la /workspace"}}}' | python3 docker_bash_mcp.py | jq
```

## Architecture

```
┌─────────────────────┐
│  Claude Desktop     │
└──────────┬──────────┘
           │ MCP Protocol (stdio)
┌──────────▼──────────┐
│  docker_bash_mcp.py │
│   (FastMCP Server)  │
└──────────┬──────────┘
           │ Docker API
┌──────────▼──────────┐
│ Alpine Container    │
│  (Fresh per cmd)    │
│                     │
│  Mounted Volumes:   │
│  /workspace/...     │
└─────────────────────┘
           │
           ▼
    Your Local Filesystem
```

## Security Considerations

### What This Server Can Access

✅ Only directories explicitly listed in `VOLUME_MOUNTS`  
✅ Full read/write access to mounted directories  
✅ Network access (containers can access internet)  

### What This Server Cannot Access

❌ Directories not in `VOLUME_MOUNTS`  
❌ System files outside mounts  
❌ Other Docker containers  
❌ Host system processes  

### Best Practices

1. **Principle of Least Privilege** - Mount only necessary directories
2. **Use Read-Only Mounts** - For sensitive data, consider `:ro` flag
3. **Review Commands** - Check what commands Claude suggests before approval
4. **Monitor Activity** - Use `docker ps` to see active containers
5. **Check Logs** - Review Claude Desktop logs for unusual activity

### Making Mounts Read-Only

Edit `_build_docker_command()` in `docker_bash_mcp.py`:

```python
# Change from:
cmd.extend(["-v", f"{expanded_host}:{container_path}:rw"])

# To:
cmd.extend(["-v", f"{expanded_host}:{container_path}:ro"])
```

## Limitations

### Package Persistence
**Packages must be reinstalled for every command** since containers are ephemeral.

**Workaround**: Create a custom Docker image with pre-installed packages:

```dockerfile
FROM alpine:latest
RUN apk add --no-cache bash curl jq python3 git nodejs
```

Then update `docker_bash_mcp.py`:
```python
DEFAULT_IMAGE = "your-custom-alpine"
```

### Git Operations

**Works**: ✅
- Local git operations (`init`, `status`, `add`, `commit`, `log`, `diff`)
- Cloning public repositories

**Doesn't Work**: ❌
- Pushing to remote repositories (no SSH keys)
- Cloning private repositories (no credentials)

**Why**: Containers don't have access to:
- Your `~/.ssh/` keys
- Your `~/.gitconfig`
- Your SSH agent

**Workaround**: Mount SSH keys (security risk!):
```python
VOLUME_MOUNTS = {
    "/home/user/.ssh": "/root/.ssh",
    # ... other mounts
}
```

### Other Limitations

- **No State Persistence**: Each command starts fresh
- **Alpine/BusyBox**: Limited tool versions (e.g., grep without `--include`)
- **Performance**: 1-2 second container startup overhead per command
- **File Ownership**: Containers run as root; created files may have different ownership

## Troubleshooting

### Docker Not Available

```bash
# Check Docker installation
docker --version

# Check if Docker is running
docker ps

# Start Docker (macOS)
open -a Docker
```

### Permission Denied

```bash
# Add user to docker group (Linux)
sudo usermod -aG docker $USER
# Log out and back in
```

### Server Not Connecting

1. Check Claude Desktop logs:
   ```bash
   # macOS/Linux
   tail -f ~/Library/Logs/Claude/mcp-docker-bash.log
   
   # Linux
   tail -f ~/.config/Claude/logs/mcp-docker-bash.log
   ```

2. Verify config file syntax:
   ```bash
   python3 -m json.tool ~/.config/Claude/claude_desktop_config.json
   ```

3. Test server manually:
   ```bash
   echo '{"jsonrpc":"2.0","method":"tools/list","id":1}' | python3 docker_bash_mcp.py
   ```

### Mounts Not Working

```bash
# Check host paths exist
ls -la /path/to/mount

# Test mount manually with Docker
docker run --rm \
  -v /path/to/mount:/workspace/test:rw \
  alpine:latest \
  ls -la /workspace/test
```

### Commands Timing Out

Increase timeout in the command or globally:

```python
# In docker_bash_mcp.py
COMMAND_TIMEOUT = 300  # 5 minutes

# Or per command
{"command": "long-task", "timeout": 300}
```

## Advanced Usage

### Custom Docker Image

For frequently used packages:

```dockerfile
# Dockerfile
FROM alpine:latest
RUN apk add --no-cache \
    bash curl jq git \
    python3 py3-pip \
    nodejs npm

# Build
docker build -t my-mcp-alpine .
```

Update `docker_bash_mcp.py`:
```python
DEFAULT_IMAGE = "my-mcp-alpine"
```

### Multiple Mount Points

```python
VOLUME_MOUNTS = {
    "/home/user/projects": "/workspace/projects",
    "/home/user/documents": "/workspace/docs",
    "/mnt/data": "/workspace/data",
    "/home/user/scripts": "/workspace/scripts",
}
```

### Environment Variables

Pass environment variables to containers:

```python
# In _build_docker_command():
cmd.extend(["-e", "MY_VAR=value"])
cmd.extend(["-e", f"HOME={os.environ.get('HOME')}"])
```

### Host Network Access

To access services running on your host:

```python
# In _build_docker_command():
cmd.extend(["--network", "host"])
```

⚠️ **Security Warning**: This gives containers full network access to your host.

## Performance Tips

1. **Pre-built Images**: Use custom images with pre-installed packages
2. **Batch Commands**: Combine multiple operations in one command
3. **Use Native Tools**: `grep`/`awk` are faster than Python scripts for simple tasks
4. **Limit Output**: Use `head`, `tail`, or filters to reduce output size
5. **Avoid Reinstalls**: If repeatedly using packages, create a custom image

## Alpine Linux Packages

Common useful packages:

**Text Processing**: `jq`, `yq`, `xmlstarlet`  
**Development**: `git`, `python3`, `nodejs`, `go`  
**Network**: `curl`, `wget`, `netcat-openbsd`  
**Build Tools**: `build-base`, `gcc`, `make`  

**Search packages**: https://pkgs.alpinelinux.org/packages

**Install in commands**:
```bash
apk add package-name && your-command
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

### Development Setup

```bash
git clone https://github.com/scottwviteri/docker-bash-mcp.git
cd docker-bash-mcp

# Install dependencies
pip install "mcp[cli]" pydantic

# Run tests
python3 -m pytest tests/  # (if tests exist)

# Test with Inspector
npx @modelcontextprotocol/inspector python3 docker_bash_mcp.py
```

## FAQ

**Q: Do containers persist between commands?**  
A: No, each command runs in a fresh container that's destroyed after execution.

**Q: Can I use this with other MCP clients besides Claude Desktop?**  
A: Yes! Any MCP-compatible client that supports stdio transport can use this server.

**Q: What about Windows support?**  
A: Windows works with Docker Desktop and WSL. Adjust paths in the config accordingly.

**Q: Can I use GPU in containers?**  
A: Yes, add `--gpus all` to the docker command (requires nvidia-docker).

**Q: How do I see what commands Claude is running?**  
A: Check the Claude Desktop logs or enable debug mode in the Inspector.

**Q: Is this safe to use?**  
A: Yes, with proper configuration. Only mount directories you trust Claude to access, and review commands before approval.

## Version History

- **1.0.0** (2025-10-28)
  - Initial release
  - Three core tools: execute_bash_docker, list_mounts, install_package
  - Alpine Linux base
  - Configurable volume mounts
  - FastMCP implementation

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Resources

- **MCP Protocol**: https://modelcontextprotocol.io
- **Docker Documentation**: https://docs.docker.com
- **Alpine Packages**: https://pkgs.alpinelinux.org
- **FastMCP**: https://github.com/modelcontextprotocol/python-sdk
- **Claude Desktop**: https://claude.ai/download

## Acknowledgments

Built with the [Model Context Protocol](https://modelcontextprotocol.io/) by Anthropic.

---

**Questions or Issues?** Open an issue on GitHub or check the [Troubleshooting](#troubleshooting) section.
