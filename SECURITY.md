# Security

MCP Studio executes the user-supplied local command as a child process. It does not use a shell, calls no advertised tools, discards stderr, and uses a restricted child environment by default. This is not a sandbox: inspect the command and source before running. Avoid `--inherit-env` unless needed because it passes the complete parent environment, including any secrets.

Report suspected vulnerabilities through the repository's private vulnerability reporting feature if enabled.
