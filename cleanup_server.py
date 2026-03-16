import paramiko
import sys
import time
import os
from dotenv import load_dotenv

load_dotenv()

def cleanup_server():
    host = os.getenv("SERVER_HOST")
    port = int(os.getenv("SERVER_PORT", "22"))
    username = os.getenv("SERVER_USERNAME")
    password = os.getenv("SERVER_PASSWORD")

    print(f"Connecting to {host}...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        ssh.connect(host, port, username, password)
        print("Connected!")
        
        commands = [
            "docker ps -a --format '{{.Names}}'",
            "echo '--- Stopping and removing all containers except watchvinebot-officialwhatsapp and mongodb-4-tz5s ---'",
            "docker ps -a --format '{{.Names}}' | grep -v 'watchvinebot-officialwhatsapp' | grep -v 'mongodb-4-tz5s' | xargs -r docker rm -f",
            "echo '--- Pruning unused docker images and volumes to free up space ---'",
            "docker system prune -a --volumes -f",
            "df -h /"
        ]
        
        for cmd in commands:
            print(f"\nExecuting: {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            # Read output
            out = stdout.read().decode().strip()
            err = stderr.read().decode().strip()
            if out:
                print(out)
            if err:
                print(f"Error: {err}")
                
        ssh.close()
    except Exception as e:
        print(f"Error connecting/executing: {e}")

if __name__ == '__main__':
    cleanup_server()
