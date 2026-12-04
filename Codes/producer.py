import socket
import json
import time
import random
from datetime import datetime
import sys
from pathlib import Path

def load_config(config_path="config.json"):
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
            return config
    except FileNotFoundError:
        print(f"[Error] Config file '{config_path}' not found!")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"[Error] Failed to parse JSON in '{config_path}'!")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] Unexpected error reading config: {e}")
        sys.exit(1)


def generate_message(seq, config, sensor_states):
    sensor_id = random.choice(["S01", "S02", "S03"])
    current_temp = sensor_states.get(sensor_id, 25.0)
    
    critical = config["thresholds"]["critical"]
    sudden = config["thresholds"]["sudden"]
    
    rand_prob = random.random()
    
    if rand_prob < 0.02:
        current_temp = random.uniform(critical + 1.0, critical + 5.0)
    elif rand_prob < 0.03:
        direction = random.choice([1, -1])
        current_temp += direction * random.uniform(sudden, sudden + 3.0)
    else:
        noise = random.uniform(-9.5, 9.5)
        current_temp += noise
        if current_temp < -5 or current_temp > 50.0:
            current_temp = 25.0

    sensor_states[sensor_id] = current_temp

    msg = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "source": config["scenario"]["source_name"],
        "sensor_id": sensor_id,
        "sensor_type": config["scenario"]["sensor_type"],
        "value": round(current_temp, 2),
        "unit": config["scenario"]["unit"],
        "seq": seq
    }
    return msg


def main(config_path="config.json"):
    config = load_config(config_path)

    host = config["network"]["host"]
    port = config["network"]["port"]
    total_messages = config["simulation"]["total_messages"]
    delay = config["simulation"]["delay_seconds"]
    seed = config["simulation"]["seed"]

    random.seed(seed)
    sensor_states = {}

    print(f"[Producer] Starting... Target: {host}:{port}")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
            client_socket.connect((host, port))
            print(f"[Producer] Connected successfully!\n")
            
            for seq in range(1, total_messages - 4):
                msg_dict = generate_message(seq, config, sensor_states)
                msg_json = json.dumps(msg_dict) + "\n"
                
                if random.random() < 0.02:
                    msg_json = msg_json[:-5] + "\n"
                    
                client_socket.sendall(msg_json.encode("utf-8"))
                print(f"Sent [Seq: {seq}] | {msg_dict['sensor_id']} | Value: {msg_dict['value']}C")
                time.sleep(delay)

            print(f"Intentionally, Sending corrupted messages tests.")
            
            seq_inv1 = total_messages - 4
            msg_inv1 = generate_message(seq_inv1, config, sensor_states)
            msg_inv1["timestamp"] = "Wednesday, 14:30 PM"
            client_socket.sendall((json.dumps(msg_inv1) + "\n").encode("utf-8"))
            print(f"Sent [Seq: {seq_inv1}] | Error Type: INVALID TIMESTAMP")
            time.sleep(delay)

            seq_inv2 = total_messages - 3
            msg_inv2= generate_message(seq_inv2, config, sensor_states)
            msg_inv2["unit"] = "Kelvin"
            client_socket.sendall((json.dumps(msg_inv2) + "\n").encode("utf-8"))
            print(f"Sent [Seq: {seq_inv2}] | Error Type: INVALID UNIT")
            time.sleep(delay)

            seq_inv3 = total_messages - 2
            msg_inv3 = generate_message(seq_inv3, config, sensor_states)
            msg_inv3["value"] = f"{msg_inv3['value']} C"
            client_socket.sendall((json.dumps(msg_inv3) + "\n").encode("utf-8"))
            print(f"Sent [Seq: {seq_inv3}] | Error Type: INVALID VALUE TYPE (String)")
            
            seq_f1 = total_messages - 1
            seq_f2 = total_messages
            msg_1 = generate_message(seq_f1, config, sensor_states)
            msg_2 = generate_message(seq_f2, config, sensor_states)
            
            newline_test = json.dumps(msg_1) + json.dumps(msg_2) 
            client_socket.sendall(newline_test.encode("utf-8"))
            print(f"Sent [Seq: {seq_f1}, {seq_f2}] | Error Type: No Newline")
            time.sleep(delay)

        print(f"\n[Producer] Sent all {total_messages} messages. Connection closed.")

    except ConnectionRefusedError:
        print(f"[Error] Connection Refused! Is Collector running?")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] Network Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    BASE_DIR = Path(__file__).parent.resolve()
    CONFIG_FILE = BASE_DIR / "config.json"
    
    main(config_path=str(CONFIG_FILE))