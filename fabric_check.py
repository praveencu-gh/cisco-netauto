import os
import hvac
import yaml
from dotenv import load_dotenv
from netmiko import ConnectHandler

load_dotenv()

def load_inventory(file_path: str) -> list:
    with open(file_path, "r") as file:
        data = yaml.safe_load(file)
    return data.get("routers", [])

# 1. Load inventory from YAML
inventory = load_inventory("devices.yaml")

# 2. Connect to OpenBao
bao_client = hvac.Client(
    url=os.environ.get("VAULT_ADDR") or os.environ.get("BAO_ADDR", "http://127.0.0.1:8200"),
    token=os.environ.get("VAULT_TOKEN") or os.environ["BAO_TOKEN"]
)

# 3. Loop through each node, fetch its OpenBao secret, and run commands
for device in inventory:
    print(f"\n{'='*50}\nConnecting to {device['name']} ({device['host']})...")

    secret = bao_client.secrets.kv.v2.read_secret_version(
        mount_point="secret",
        path=device["secret_path"],
        raise_on_deleted_version=True
    )
    creds = secret["data"]["data"]

    connection_params = {
        "device_type": device["device_type"],
        "host": device["host"],
        "username": creds["username"],
        "password": creds["password"],
    }

    with ConnectHandler(**connection_params) as net_connect:
        for cmd in device["commands"]:
            print(f"\n--- Output of: {cmd} ---")
            output = net_connect.send_command(cmd)
            print(output)