import socket
import json
import sys
from pathlib import Path

def load_config(config_path="config.json"):
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[Error] Config file '{config_path}' not found!")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"[Error] Failed to parse JSON in '{config_path}'!")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] Error reading config: {e}")
        sys.exit(1)

def main(config_path="config.json", raw_messages_path="raw_messages.jsonl", collector_errors_path="collector_errors.log"):
    config = load_config(config_path)
    host = config["network"]["host"]
    port = config["network"]["port"]

    print(f"[Collector] Starting on {host}:{port}...")

    try:
        with open(raw_messages_path, "w", encoding="utf-8") as raw_file, \
             open(collector_errors_path, "w", encoding="utf-8") as err_file:
            
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
                    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    
                    server_socket.bind((host, port))
                    server_socket.listen(1)
                    print("[Collector] Waiting for Producer to connect...")

                    conn, addr = server_socket.accept()
                    with conn:
                        print(f"[Collector] Connection established with {addr}\n")
                        
                        buffer = ""
                        while True:
                            data = conn.recv(1024)
                            
                            if not data:
                                print("\n[Collector] Connection closed by Producer.")
                                break 
                            
                            buffer += data.decode("utf-8")
                            
                            if '\n' in buffer:
                                *lines, buffer = buffer.split('\n')
                                
                                for line in lines:
                                    line = line.strip()
                                    if not line:
                                        continue
                                    
                                    try:
                                        parsed_msg = json.loads(line)
                                        raw_file.write(json.dumps(parsed_msg) + "\n")
                                        raw_file.flush()
                                        print(f" [OK] Saved Message Seq: {parsed_msg.get('seq', 'Unknown')}")
                                        
                                    except json.JSONDecodeError as e:
                                        error_msg = f"Invalid JSON received: {line} | Error: {e}\n"
                                        err_file.write(error_msg)
                                        err_file.flush()
                                        print(f" [ERROR] Invalid message detected and logged.")

                        if buffer.strip():
                            error_msg = f"No Newline: {buffer}\n"
                            err_file.write(error_msg)
                            err_file.flush()
                            print(" [WARNING] No Newline")

            except Exception as e:
                print(f"[Error] Server runtime error: {e}")
                sys.exit(1)

    except Exception as err:
        print(f"[Error] Failed to write in output files: {err}")

    print("[Collector] Finished processing.")

if __name__ == "__main__":
    BASE_DIR = Path(__file__).parent.resolve()
    OUTPUT_DIR = BASE_DIR / "outputs"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    CONFIG_FILE = BASE_DIR / "config.json"
    RAW_FILE = OUTPUT_DIR / "raw_messages.jsonl"
    ERR_FILE = OUTPUT_DIR / "collector_errors.log"
    
    main(
        config_path=str(CONFIG_FILE),
        raw_messages_path=str(RAW_FILE),
        collector_errors_path=str(ERR_FILE)
    )