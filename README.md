# LogFlow — Local Sensor Log Collection and Analysis

LogFlow is a small Python pipeline that simulates temperature-sensor messages, receives them over a local TCP connection, stores parseable JSON messages, validates the collected records, and produces alerts and a run summary.

## Pipeline

```text
Producer  -- TCP / newline-delimited JSON -->  Collector
                                               |
                                               v
                                      raw_messages.jsonl
                                               |
                                               v
                                            Analyzer
                                      /        |        \
                               invalid.log  alerts.csv  summary.json
```

## Components

### Producer

`Codes/producer.py` generates simulated temperature readings for sensors `S01`, `S02`, and `S03`. It uses the settings in `config.json` for the target host/port, message count, delay, sensor metadata, and alert thresholds. The run also deliberately sends malformed or semantically invalid records to exercise the collector and analyzer.

### Collector

`Codes/collector.py` opens a TCP server at the configured address (default `127.0.0.1:65432`) and waits for a producer connection. It reads newline-delimited JSON messages, writes syntactically valid JSON objects to `outputs/raw_messages.jsonl`, and records malformed JSON or an unterminated final buffer in `outputs/collector_errors.log`.

### Analyzer

`Codes/analyzer.py` reads the raw JSONL file and validates required fields, value and sequence types, source, sensor type, unit, and timestamp format. It records invalid records in `outputs/invalid.log` and checks valid readings for:

- Critical temperature values above the configured critical threshold.
- Sudden changes for the same sensor above the configured change threshold.
- Gaps in the sequence numbers.

The analyzer writes detected alerts to `outputs/alerts.csv` and aggregate metrics to `outputs/summary.json`.

## Requirements

- Python 3.8 or newer is recommended.
- Only Python's standard library is used; no third-party packages are required.

## Configuration

Edit `Codes/config.json` to change:

- TCP host and port.
- Number of generated messages, simulation delay, and random seed.
- Source name, sensor type, and unit.
- Critical and sudden-change thresholds.

## Run the Pipeline

Run the scripts from the repository root in the following order. Use separate terminals for the collector and producer because the collector waits for a network connection.

**Terminal 1 — start the collector:**

```bash
python3 Codes/collector.py
```

**Terminal 2 — start the producer:**

```bash
python3 Codes/producer.py
```

After the producer finishes and the collector exits, run the analyzer.

**Terminal 3 — analyze the collected messages:**

```bash
python3 Codes/analyzer.py
```

## Output Files

All generated files are placed in `Codes/outputs/`:

| File | Purpose |
|---|---|
| `raw_messages.jsonl` | JSON messages accepted by the collector's JSON parser. |
| `collector_errors.log` | Malformed JSON and incomplete trailing data observed by the collector. |
| `invalid.log` | Messages rejected by the analyzer's semantic validation. |
| `alerts.csv` | Critical, sudden-change, and sequence-gap alerts. |
| `summary.json` | Message counts, alert count, value statistics, and sequence range. |

The scripts open their output files in write mode, so a new run replaces the previous output files.

## Project Structure

```text
.
├── Codes/
│   ├── analyzer.py
│   ├── collector.py
│   ├── producer.py
│   ├── config.json
│   └── outputs/
└── runOrder.txt
```

## Notes

- The collector is designed for a local, single-producer demonstration run; start it before the producer.
- The analyzer should be run after the producer has finished and the collector has closed the output file.
- The pipeline uses a newline as the message delimiter for the TCP stream.
