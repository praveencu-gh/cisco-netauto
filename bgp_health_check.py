import os
import hvac
import yaml
from dotenv import load_dotenv
from netmiko import ConnectHandler, NetmikoTimeoutException, NetmikoAuthenticationException

load_dotenv()


def get_vault_credentials(secret_path: str) -> tuple[str, str]:
    """Fetches Cisco username and password from HashiCorp Vault / OpenBao KV v2."""
    vault_url = os.getenv("VAULT_ADDR") or os.getenv("BAO_ADDR", "http://127.0.0.1:8200")
    vault_token = os.getenv("VAULT_TOKEN") or os.getenv("BAO_TOKEN")

    if not vault_token:
        raise ValueError("VAULT_TOKEN or BAO_TOKEN environment variable is missing.")

    client = hvac.Client(url=vault_url, token=vault_token)

    if not client.is_authenticated():
        raise PermissionError("Failed to authenticate to Vault/OpenBao. Check VAULT_TOKEN / BAO_TOKEN.")

    # Read from KV version 2 secrets engine
    response = client.secrets.kv.v2.read_secret_version(
        path=secret_path,
        mount_point="secret",
        raise_on_deleted_version=True,
    )

    secret_data = response["data"]["data"]
    return secret_data["username"], secret_data["password"]


def load_inventory(file_path: str) -> list:
    with open(file_path, "r") as file:
        data = yaml.safe_load(file)
    return data.get("routers", [])


def check_bgp_neighbors(router: dict, username: str, password: str) -> None:
    print(f"\nConnecting to {router['name']} ({router['host']})...")
    connection_params = {
        "device_type": router["device_type"],
        "host": router["host"],
        "username": username,
        "password": password,
        "conn_timeout": 30,
    }
    if "cisco" in router["device_type"]:
        connection_params["secret"] = password

    try:
        with ConnectHandler(**connection_params) as conn:
            if "cisco" in router["device_type"]:
                try:
                    conn.enable()
                except Exception:
                    pass

            bgp_peers = conn.send_command("show ip bgp summary", use_textfsm=True)
            if not isinstance(bgp_peers, list) or not bgp_peers:
                print(f"  [INFO] No active BGP neighbors found on {router['name']}.")
                return

            for peer in bgp_peers:
                neighbor_ip = peer.get("bgp_neigh", "Unknown")
                remote_as = peer.get("neigh_as", "Unknown")
                state_or_pfx = str(peer.get("state_pfxrcd", "Unknown"))

                if state_or_pfx.isdigit():
                    print(f"  [OK]    Peer {neighbor_ip} (AS {remote_as}) -> Established ({state_or_pfx} prefixes)")
                else:
                    print(f"  [ALERT] Peer {neighbor_ip} (AS {remote_as}) -> State: {state_or_pfx}")

    except NetmikoTimeoutException:
        print(f"  [ERROR] Connection timed out for {router['name']}.")
    except NetmikoAuthenticationException:
        print(f"  [ERROR] Authentication failed for {router['name']}.")
    except Exception as err:
        print(f"  [ERROR] Unexpected error on {router['name']}: {err}")


if __name__ == "__main__":
    # 1. Initialize Vault/OpenBao client
    vault_url = os.getenv("VAULT_ADDR") or os.getenv("BAO_ADDR", "http://127.0.0.1:8200")
    vault_token = os.getenv("VAULT_TOKEN") or os.getenv("BAO_TOKEN")

    if not vault_token:
        raise ValueError("VAULT_TOKEN or BAO_TOKEN environment variable is missing.")

    client = hvac.Client(url=vault_url, token=vault_token)
    if not client.is_authenticated():
        raise PermissionError("Failed to authenticate to Vault/OpenBao. Check token.")

    # 2. Load inventory from YAML and run checks
    router_list = load_inventory("devices.yaml")
    for router in router_list:
        secret_path = router.get("secret_path", "network/cisco_lab")
        try:
            response = client.secrets.kv.v2.read_secret_version(
                path=secret_path,
                mount_point="secret",
                raise_on_deleted_version=True,
            )
            creds = response["data"]["data"]
            username = creds["username"]
            password = creds["password"]
        except Exception as e:
            # Fallback to environment variables if secret path not found in Vault
            username = os.getenv("CISCO_USERNAME")
            password = os.getenv("CISCO_PASSWORD")
            if not username or not password:
                print(f"  [ERROR] Failed to fetch secret for {router['name']} from path {secret_path} and no environment fallback found: {e}")
                continue

        check_bgp_neighbors(router, username, password)
