"""Write the API's OpenAPI schema to api/openapi.json (the web front end generates its types from it).

Run: python -m api.export_openapi
"""

import json
from pathlib import Path

from .main import create_app

if __name__ == "__main__":
    schema = create_app("sqlite://").openapi()
    out = Path(__file__).with_name("openapi.json")
    out.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out} ({len(schema['paths'])} paths)")
