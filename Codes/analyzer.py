import json
import csv
import sys
import statistics
from datetime import datetime
from pathlib import Path

def load_config(config_path="config.json"):
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[Error] Config file '{config_path}' not found!")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"[Error] Config file '{config_path}' contains invalid JSON!")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] Unexpected error reading config: {e}")
        sys.exit(1)


def validate_message(msg, config):
    required_fields = ["timestamp", "source", "sensor_id", "sensor_type", "value", "unit", "seq"]
    
    missing_fields = [field for field in required_fields if field not in msg]
    if missing_fields:
        return False, f"Missing required fields: {', '.join(missing_fields)}"

    if type(msg["value"]) not in (int, float) or type(msg["value"]) is bool:
        return False, f"Invalid 'value' type: expected int/float."
        
    if type(msg["seq"]) is not int or type(msg["seq"]) is bool:
        return False, f"Invalid 'seq' type: expected int."

    if msg["source"] != config["scenario"]["source_name"]:
        return False, f"Source mismatch: expected '{config['scenario']['source_name']}'."
        
    if msg["sensor_type"] != config["scenario"]["sensor_type"]:
        return False, f"SensorType mismatch: expected '{config['scenario']['sensor_type']}'."
        
    if msg["unit"] != config["scenario"]["unit"]:
        return False, f"Unit mismatch: expected '{config['scenario']['unit']}'."

    try:
        ts = msg["timestamp"]
        if ts.endswith('Z'):
            ts = ts[:-1] + '+00:00'
        datetime.fromisoformat(ts)
    except (ValueError, TypeError, AttributeError):
        return False, "Invalid timestamp format."

    return True, "OK"


def check_alerts(msg, last_values, last_seq, critical, sudden):
    alerts = []
    seq = msg["seq"]
    sensor_id = msg["sensor_id"]
    val = msg["value"]

    if val > critical:
        alerts.append({"Type": "CRITICAL", "Seq": seq, "SensorID": sensor_id, "Value": val})

    if sensor_id in last_values:
        if abs(val - last_values[sensor_id]) > sudden:
            alerts.append({"Type": "SUDDEN_CHANGE", "Seq": seq, "SensorID": sensor_id, "Value": val})
    
    if last_seq is not None:
        if seq != last_seq + 1:
            alerts.append({"Type": "SEQ_GAP", "Seq": seq, "SensorID": sensor_id, "Value": val})

    last_values[sensor_id] = val

    return alerts


def write_alerts(alerts, output_path="alerts.csv"):
    try:
        with open(output_path, "w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(["Type", "Seq", "SensorID", "Value"])
            for alert in alerts:
                writer.writerow([alert["Type"], alert["Seq"], alert["SensorID"], alert["Value"]])
    except Exception as e:
        print(f"[Error] Failed to write alerts to '{output_path}': {e}")


def generate_summary(valid_data, total_lines, error_count, alerts_count, output_path="summary.json"):
    all_values = [msg["value"] for msg in valid_data]
    all_seqs = [msg["seq"] for msg in valid_data]

    summary = {
        "total_raw_lines": total_lines,
        "total_parsed": len(valid_data),
        "total_invalid": error_count,
        "total_alerts": alerts_count,
        "metrics": {
            "min": min(all_values) if all_values else None,
            "max": max(all_values) if all_values else None,
            "avg": round(statistics.mean(all_values), 2) if all_values else None
        },
        "seq_range": {
            "start": min(all_seqs) if all_seqs else None,
            "end": max(all_seqs) if all_seqs else None
        }
    }

    try:
        with open(output_path, "w", encoding="utf-8") as json_file:
            json.dump(summary, json_file, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"[Error] Failed to write summary to '{output_path}': {e}")


def main(input_file="raw_messages.jsonl", invalid_file="invalid.log", summay_file="summary.json", alerts_file="alerts.csv", config_path="config.json"):
    config = load_config(config_path)
    critical = config["thresholds"]["critical"]
    sudden = config["thresholds"]["sudden"]
    
    valid_data = []
    errors_count = 0
    total_raw_lines = 0
    alerts = []
    
    last_values = {}
    last_seq = None

    print(f"[Analyzer] Starting analysis on '{input_file}'...")

    try:
        with open(input_file, "r", encoding="utf-8") as f, \
             open(invalid_file, "w", encoding="utf-8") as err_file:
            
            for line in f:
                total_raw_lines += 1
                line_str = line.strip()
                if not line_str:
                    continue

                try:
                    msg = json.loads(line_str)
                    
                    is_valid, reason = validate_message(msg, config)
                    if not is_valid:
                        errors_count += 1
                        err_file.write(f"REASON: {reason} | DATA: {line_str}\n")
                        continue

                    valid_data.append(msg)
                    
                    new_alerts = check_alerts(msg, last_values, last_seq, critical, sudden)
                    alerts.extend(new_alerts)
                    
                    last_seq = msg["seq"]

                except json.JSONDecodeError as e:
                    errors_count += 1
                    err_file.write(f"[Line {total_raw_lines}] REASON: JSON Decode Error ({e}) | DATA: {line_str}\n")

    except FileNotFoundError:
        print(f"[Error] input file '{input_file}' not found.")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] error reading/writing files: {e}")
        sys.exit(1)

    write_alerts(alerts, alerts_file)
    generate_summary(valid_data, total_raw_lines, errors_count, len(alerts), summay_file)

    print(f"[Analyzer] Processing finished.")
    print(f"Valid Messages: {len(valid_data)} | Invalid: {errors_count}")


if __name__ == "__main__":
    BASE_DIR = Path(__file__).parent.resolve()
    OUTPUT_DIR = BASE_DIR / "outputs"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    CONFIG_FILE = BASE_DIR / "config.json"
    RAW_FILE = OUTPUT_DIR / "raw_messages.jsonl"
    INVALID_FILE = OUTPUT_DIR / "invalid.log"
    SUMMARY_FILE = OUTPUT_DIR / "summary.json"
    ALERTS_FILE = OUTPUT_DIR / "alerts.csv"
    
    main(
        input_file=str(RAW_FILE),
        invalid_file=str(INVALID_FILE),
        summay_file=str(SUMMARY_FILE),
        alerts_file=str(ALERTS_FILE),
        config_path=str(CONFIG_FILE)
    )
