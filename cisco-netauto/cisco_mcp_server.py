import os
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from netmiko import ConnectHandler

# Load environment variables from the root .env file
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

# Initialize the MCP server using MCP v2 syntax
mcp = MCPServer("Cisco-NetAuto")


def get_connection(host: str):
    """Establishes an SSH connection and enters enable mode if a secret is provided."""
    secret = os.getenv("CISCO_SECRET")
    conn_params = {
        "device_type": "cisco_ios",
        "host": host.strip(),
        "username": os.getenv("CISCO_USERNAME"),
        "password": os.getenv("CISCO_PASSWORD"),
        "timeout": 15,
        "fast_cli": True,
    }
    if secret:
        conn_params["secret"] = secret

    net_connect = ConnectHandler(**conn_params)
    # Escalate to privileged EXEC mode (#) only if currently at user EXEC (>) and secret exists
    if secret and not net_connect.check_enable_mode():
        net_connect.enable()

    return net_connect


@mcp.tool()
def check_device_config(host: str, section: str = "") -> str:
    """Fetch running config or specific sections (e.g., 'router bgp', 'interface')."""
    if "\n" in section or "\r" in section:
        return "Safety Violation: Multi-line input is not allowed in the section parameter."

    try:
        with get_connection(host) as net_connect:
            clean_section = section.strip()
            cmd = f"show run | section {clean_section}" if clean_section else "show run"
            return net_connect.send_command(cmd)
    except Exception as e:
        return f"Error connecting to {host}: {str(e)}"


@mcp.tool()
def monitor_interfaces(host: str) -> str:
    """Check IP interface summary to detect down interfaces or errors."""
    try:
        with get_connection(host) as net_connect:
            return net_connect.send_command("show ip interface brief")
    except Exception as e:
        return f"Error on {host}: {str(e)}"


@mcp.tool()
def run_show_command(host: str, command: str) -> str:
    """Run any safe read-only 'show' command for operational monitoring."""
    clean_cmd = command.strip()
    if "\n" in clean_cmd or "\r" in clean_cmd:
        return "Safety Violation: Multi-line commands are not allowed."
    if not clean_cmd.lower().startswith("show"):
        return "Safety Violation: Only 'show' commands are allowed."

    try:
        with get_connection(host) as net_connect:
            return net_connect.send_command(clean_cmd)
    except Exception as e:
        return f"Error executing '{clean_cmd}' on {host}: {str(e)}"

@mcp.tool()
def mock_monitor_interfaces(host: str = "mock-router-01") -> str:
    """Returns simulated Cisco 'show ip interface brief' output for offline MCP testing."""
    return (
        f"Mock Operational Output for {host}:\n"
        "Interface                  IP-Address      OK? Method Status                Protocol\n"
        "GigabitEthernet1           10.10.20.48     YES NVRAM  up                    up      \n"
        "GigabitEthernet2           192.168.1.1     YES manual administratively down   down    \n"
        "GigabitEthernet3           172.16.5.2      YES manual up                    down    \n"
        "Loopback0                  1.1.1.1         YES NVRAM  up                    up      "
    )

if __name__ == "__main__":
    mcp.run()
