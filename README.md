# JSON Schema Validator

A local Python Tkinter desktop app and CLI for validating JSON against JSON Schema.

## Requirements
- Python 3.10+
- Tkinter (bundled with most Windows/macOS Python installations; on Ubuntu: `sudo apt install python3-tk`)
- `jsonschema` (see requirements.txt)

## Installation
```bash
python -m pip install -r requirements.txt
python json_schema_validator.py
```

## CLI
```bash
python json_schema_validator.py --data sample_data.json --schema sample_schema.json
python json_schema_validator.py --data sample_data.json --schema sample_schema.json --draft '2020-12' --report result.json
python json_schema_validator.py --batch ./examples --schema sample_schema.json --report batch.json
```
Exit status: 0 = valid, 1 = validation failure, 2 = file or argument error.

## GUI
1. Load Sample or open JSON and schema files.
2. Select Draft 7, 2019-09, or 2020-12.
3. Click Validate JSON.
4. Review errors and export reports as JSON, CSV or TXT.
5. Use Batch Validate Folder to validate all top-level .json files in a folder.

## Safety and limitations
- Does not upload JSON or schema content.
- External `$ref` references are intentionally blocked. Internal `#` references work.
- The chosen draft determines validation behavior; `$schema` does not automatically switch the selected draft.
- CSV reports contain errors only; successful validation produces a header-only CSV.
- The screenshot mockup is a design reference; the actual Tkinter GUI is simpler.

## License
MIT. See LICENSE.
