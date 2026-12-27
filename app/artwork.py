"""One validated image manifest for the website, REST and MCP."""

import csv
import os
import re
from pathlib import Path

from .db import official_dishes, production

origin = (
    "https://" + os.environ["PUBLIC_HOST"]
    if production
    else "http://127.0.0.1:" + os.getenv("PORT", "8000")
)
root = Path(__file__).parent
art: dict[str, str] = {}
with (root / "images.csv").open(encoding="utf8") as source:
    for row in csv.DictReader(source):
        key = row["id"]
        path = row["path"]
        if (
            key in art
            or key not in official_dishes
            or row["name"] != official_dishes[key]["name"]
            or not re.fullmatch(r"/plates/[a-z0-9-]+\.webp", path)
            or not (root / path[1:]).is_file()
        ):
            raise ValueError("Invalid illustration mapping")
        art[key] = path
if art.keys() != official_dishes.keys():
    raise ValueError("Incomplete illustration coverage")
