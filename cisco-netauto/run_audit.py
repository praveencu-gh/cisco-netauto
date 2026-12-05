import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Import tools from your server file
from cisco_mcp_server import check_device_config, monitor_interfaces, run_show_command

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY missing! Set it in your .env file or environment.")

client = genai.Client(api_key=api_key)

# Replace with your test/production Cisco device IP
device_ip = "192.168.1.1"

prompt = f"""
You are an expert Cisco network engineer.
1. Check the interface status on {device_ip}.
2. Check the running configuration on {device_ip}.
3. Summarize any problems, down interfaces, or security/routing misconfigurations.
"""

print(f"Connecting to Gemini and auditing device {device_ip}...")

try:
    # Use chats.create to support Automatic Function Calling (AFC) properly
    chat = client.chats.create(
        model="gemini-3.8-flash",
        config=types.GenerateContentConfig(
            tools=[monitor_interfaces, check_device_config, run_show_command],
            temperature=0.2,
        ),
    )
    
    response = chat.send_message(prompt)
    print("\n=== GEMINI NETWORK AUDIT REPORT ===")
    print(response.text)

except Exception as e:
    print(f"\nAudit failed: {e}")
