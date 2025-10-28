#!/usr/bin/env python3
"""
Docker Bash MCP Server - General Purpose

This MCP server provides bash command execution using Docker containers with
configurable volume mounts. It's designed to be flexible and work with any
directory structure you want to mount.
"""

from typing import Optional, List, Dict, Any
from enum import Enum
import subprocess
import json
import os
from pathlib import Path
from pydantic import BaseModel, Field, field_validator, ConfigDict
from mcp.server.fastmcp import FastMCP

# Initialize the MCP server
mcp = FastMCP("docker_bash_mcp")

# Constants
CHARACTER_LIMIT = 25000
COMMAND_TIMEOUT = 120
DEFAULT_IMAGE = "alpine:latest"

# Docker configuration - customize these!
# Format: {"host_path": "container_path"}
VOLUME_MOUNTS = {
    "/home/scottviteri/LocalSoftware/ClaudeFolder": "/workspace/ClaudeFolder",
}

# Working directory inside container (should match one of the mount points)
DEFAULT_WORKING_DIR = "/workspace"


class ResponseFormat(str, Enum):
    """Output format for tool responses."""
    RAW = "raw"
    JSON = "json"


class BashCommandInput(BaseModel):
    """Input model for bash command execution."""
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra='forbid'
    )

    command: str = Field(
        ...,
        description="Bash command to execute (e.g., 'ls -la', 'grep -r pattern', 'find . -name \"*.json\"')",
        min_length=1,
        max_length=5000
    )
    working_directory: Optional[str] = Field(
        default=None,
        description="Working directory inside container (e.g., '/workspace/ClaudeFolder'). Defaults to /workspace",
        max_length=200
    )
    timeout: Optional[int] = Field(
        default=COMMAND_TIMEOUT,
        description="Command timeout in seconds (default: 120)",
        ge=1,
        le=300
    )

    @field_validator('command')
    @classmethod
    def validate_command(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Command cannot be empty or whitespace only")
        return v.strip()


class ListMountsInput(BaseModel):
    """Input model for listing available mounts."""
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra='forbid'
    )

    response_format: ResponseFormat = Field(
        default=ResponseFormat.JSON,
        description="Output format: 'json' for structured data or 'raw' for simple list"
    )


def _build_docker_command(
    bash_command: str,
    working_dir: Optional[str] = None,
    timeout: int = COMMAND_TIMEOUT
) -> List[str]:
    """
    Build the docker run command with volume mounts.
    
    Args:
        bash_command: The bash command to execute
        working_dir: Working directory inside container
        timeout: Command timeout in seconds
        
    Returns:
        List of command arguments for subprocess
    """
    cmd = [
        "docker", "run",
        "--rm",  # Remove container after execution
        "-i",    # Interactive (for stdin)
    ]
    
    # Add volume mounts
    for host_path, container_path in VOLUME_MOUNTS.items():
        # Expand ~ in host path
        expanded_host = os.path.expanduser(host_path)
        cmd.extend(["-v", f"{expanded_host}:{container_path}:rw"])
    
    # Set working directory
    work_dir = working_dir or DEFAULT_WORKING_DIR
    cmd.extend(["-w", work_dir])
    
    # Use Alpine Linux (lightweight)
    cmd.append(DEFAULT_IMAGE)
    
    # Execute bash command
    cmd.extend(["/bin/sh", "-c", bash_command])
    
    return cmd


def _execute_docker_bash(
    command: str,
    working_directory: Optional[str] = None,
    timeout: int = COMMAND_TIMEOUT
) -> Dict[str, Any]:
    """
    Execute a bash command in a Docker container.
    
    Args:
        command: The bash command to execute
        working_directory: Working directory inside container
        timeout: Command timeout in seconds
        
    Returns:
        Dictionary with 'stdout', 'stderr', 'returncode', and 'success' keys
    """
    # Check if docker is available
    try:
        subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            check=True,
            timeout=5
        )
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return {
            'stdout': '',
            'stderr': 'Docker is not available. Please install Docker and ensure it is running.',
            'returncode': 127,
            'success': False
        }
    
    # Build docker command
    docker_cmd = _build_docker_command(command, working_directory, timeout)
    
    try:
        result = subprocess.run(
            docker_cmd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        return {
            'stdout': result.stdout,
            'stderr': result.stderr,
            'returncode': result.returncode,
            'success': result.returncode == 0
        }
    except subprocess.TimeoutExpired:
        return {
            'stdout': '',
            'stderr': f'Command timed out after {timeout} seconds',
            'returncode': 124,
            'success': False
        }
    except Exception as e:
        return {
            'stdout': '',
            'stderr': f'Error executing Docker command: {str(e)}',
            'returncode': 1,
            'success': False
        }


def _truncate_output(output: str, max_length: int = CHARACTER_LIMIT) -> str:
    """Truncate output if it exceeds the character limit."""
    if len(output) <= max_length:
        return output
    
    truncated = output[:max_length]
    return f"{truncated}\n\n[Output truncated at {max_length} characters. Use filters, head, or tail to see specific parts.]"


def _handle_error(error_message: str) -> str:
    """Format error messages consistently."""
    return f"Error: {error_message}"


# Tool definitions
@mcp.tool(
    name="execute_bash_docker",
    annotations={
        "title": "Execute Bash Command in Docker Container",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False
    }
)
async def execute_bash_docker(params: BashCommandInput) -> str:
    """
    Execute a bash command in a Docker container with mounted volumes.

    This tool runs commands in a fresh Alpine Linux container with your local
    directories mounted. The container is destroyed after execution, providing
    a clean, isolated environment for each command.

    IMPORTANT: Commands run with the permissions of the Docker daemon. Be cautious
    with write operations. The container has access to all mounted directories.

    Args:
        params (BashCommandInput): Validated input parameters containing:
            - command (str): The bash command to execute
            - working_directory (Optional[str]): Working directory inside container
            - timeout (Optional[int]): Command timeout in seconds (default: 120)

    Returns:
        str: Command output in JSON format:

        Success response:
        {
            "success": true,
            "stdout": "command output here",
            "stderr": "",
            "returncode": 0,
            "working_directory": "/workspace",
            "docker_image": "alpine:latest"
        }

        Error response:
        {
            "success": false,
            "stdout": "",
            "stderr": "error message",
            "returncode": 1,
            "working_directory": "/workspace",
            "docker_image": "alpine:latest"
        }

    Examples:
        - List files: params with command="ls -la"
        - Search for text: params with command="grep -r 'pattern' /workspace"
        - Count files: params with command="find /workspace -name '*.py' | wc -l"
        - Complex pipeline: params with command="cat file.json | jq '.field' | sort"
        - Change directory: params with working_directory="/workspace/Projects", command="pwd"

    Available Tools in Alpine:
        - Basic: sh, bash, ls, cat, grep, find, sed, awk
        - Package manager: apk (use: apk add <package>)
        - Common packages: curl, wget, git, python3, jq (install as needed)

    Mounted Volumes:
        Your local directories are mounted as read-write. Use 'list_mounts' tool
        to see all available mount points.

    Error Handling:
        - Docker must be installed and running
        - Commands timeout after specified seconds (default: 120)
        - Container is always removed after execution
        - Output is truncated at 25,000 characters
    """
    # Execute command in Docker
    result = _execute_docker_bash(
        command=params.command,
        working_directory=params.working_directory,
        timeout=params.timeout
    )
    
    # Format response
    response = {
        "success": result['success'],
        "stdout": _truncate_output(result['stdout']),
        "stderr": result['stderr'],
        "returncode": result['returncode'],
        "working_directory": params.working_directory or DEFAULT_WORKING_DIR,
        "docker_image": DEFAULT_IMAGE
    }
    
    return json.dumps(response, indent=2)


@mcp.tool(
    name="list_mounts",
    annotations={
        "title": "List Available Volume Mounts",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False
    }
)
async def list_mounts(params: ListMountsInput) -> str:
    """
    List all available volume mounts for Docker containers.

    This tool shows which directories from your host system are mounted
    into the Docker containers and where they appear inside the container.
    Use this to understand what paths are available for commands.

    Args:
        params (ListMountsInput): Validated input parameters containing:
            - response_format (ResponseFormat): 'json' for structured data or 'raw' for simple list

    Returns:
        str: List of mounts in the requested format

        JSON format:
        {
            "total_mounts": int,
            "default_working_directory": str,
            "docker_image": str,
            "mounts": [
                {
                    "host_path": "/home/user/projects",
                    "container_path": "/workspace/projects",
                    "exists": boolean,
                    "readable": boolean,
                    "writable": boolean
                }
            ]
        }

        Raw format:
        Host: /home/user/projects -> Container: /workspace/projects
        Host: /home/user/data -> Container: /workspace/data

    Examples:
        - Get structured info: params with response_format="json"
        - Get simple list: params with response_format="raw"

    Use Cases:
        - Discover what directories are accessible
        - Find the correct path for commands
        - Verify mounts are configured correctly
        - Check which host directories exist
    """
    mounts_info = []
    
    for host_path, container_path in VOLUME_MOUNTS.items():
        expanded_host = os.path.expanduser(host_path)
        exists = os.path.exists(expanded_host)
        readable = os.access(expanded_host, os.R_OK) if exists else False
        writable = os.access(expanded_host, os.W_OK) if exists else False
        
        mounts_info.append({
            "host_path": host_path,
            "container_path": container_path,
            "exists": exists,
            "readable": readable,
            "writable": writable
        })
    
    if params.response_format == ResponseFormat.RAW:
        lines = []
        for mount in mounts_info:
            status = "✓" if mount["exists"] else "✗"
            lines.append(f"{status} Host: {mount['host_path']} -> Container: {mount['container_path']}")
        return "\n".join(lines)
    else:
        return json.dumps({
            "total_mounts": len(mounts_info),
            "default_working_directory": DEFAULT_WORKING_DIR,
            "docker_image": DEFAULT_IMAGE,
            "mounts": mounts_info
        }, indent=2)


@mcp.tool(
    name="install_package",
    annotations={
        "title": "Install Package in Docker Container",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True
    }
)
async def install_package(package_name: str) -> str:
    """
    Install a package in the Docker container using Alpine's apk package manager.

    This is a convenience tool for installing common tools like curl, jq, git,
    python3, etc. The package is installed in a new container just for testing
    if it works. For actual use, packages need to be installed per command or
    you can create a custom Docker image.

    Args:
        package_name (str): Name of the Alpine package to install (e.g., 'curl', 'jq', 'git')

    Returns:
        str: Installation result in JSON format

    Examples:
        - Install curl: package_name="curl"
        - Install jq: package_name="jq"
        - Install python: package_name="python3"

    Note:
        Each container is fresh, so packages need to be installed per command.
        For frequently used packages, consider:
        1. Installing at the start of a command: "apk add jq && cat file.json | jq '.field'"
        2. Creating a custom Docker image with pre-installed packages
    """
    # Test installation in a new container
    command = f"apk update && apk add {package_name} && echo 'Successfully installed {package_name}'"
    
    result = _execute_docker_bash(command, timeout=60)
    
    if result['success']:
        return json.dumps({
            "success": True,
            "package": package_name,
            "message": f"Package '{package_name}' is available in Alpine Linux",
            "usage": f"To use in commands: 'apk add {package_name} && your_command'",
            "stdout": result['stdout']
        }, indent=2)
    else:
        return json.dumps({
            "success": False,
            "package": package_name,
            "message": f"Failed to install '{package_name}'",
            "stderr": result['stderr'],
            "suggestion": "Check package name at: https://pkgs.alpinelinux.org/packages"
        }, indent=2)


if __name__ == "__main__":
    mcp.run()
