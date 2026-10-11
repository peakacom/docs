#!/usr/bin/env python3
"""
Writes one page per Peaka error code under errors/, where each problem's `type` points
(https://docs.peaka.com/errors/<code-in-kebab-case>), plus errors/overview.mdx and the Errors group in docs.json.

    python3 scripts/generate-error-pages.py <path to be-backend-common's peaka-error-catalog.json>

The catalog (code, status, title, retryable, params) comes from be-backend-common's ErrorCode enum; what each code
means and what to do about it is kept here, in errors/meanings.json. A code without a meaning stops the run.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ERRORS = ROOT / "errors"


def kebab(code):
    return code.lower().replace("_", "-")


def page(entry, meaning, fix):
    code = entry["code"]
    params = entry["params"]
    rows = "\n".join(f"| `{p}` |" for p in params)
    params_section = f"\n## Params\n\n| Key |\n| --- |\n{rows}\n" if params else ""
    retry = ("Yes. The same request may succeed later; wait for `retryAfter` seconds when it is given."
             if entry["retryable"] else "No. Sending the same request again gives the same answer.")
    return f"""---
title: {code}
description: "{entry['title']} ({entry['status']})"
---

| Status | Title | Retryable |
| --- | --- | --- |
| `{entry['status']}` | {entry['title']} | {"yes" if entry["retryable"] else "no"} |

## What it means

{meaning}

## What to do

{fix}

**Retry as it is?** {retry}
{params_section}
## Example

```json
{json.dumps(example(entry), indent=2, ensure_ascii=False)}
```
"""


def example(entry):
    body = {
        "type": f"https://docs.peaka.com/errors/{kebab(entry['code'])}",
        "title": entry["title"],
        "status": entry["status"],
        "detail": "…",
        "instance": "/api/v1/…",
        "code": entry["code"],
        "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
        "retryable": entry["retryable"],
    }
    if entry["params"]:
        body["params"] = {p: "…" for p in entry["params"]}
    return body


OVERVIEW = """---
title: Errors
description: Every failure answers with the same body, and its code says what happened.
---

When a request fails, Peaka answers with an [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) problem, as
`application/problem+json`:

```json
{{
  "type": "https://docs.peaka.com/errors/permission-required",
  "title": "Permission required",
  "status": 403,
  "detail": "You need the edit_query permission on this project.",
  "instance": "/api/v1/data/projects/pr44jTIe/queries/q1",
  "code": "PERMISSION_REQUIRED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "params": {{ "permission": "edit_query", "resource": "project:pr44jTIe" }},
  "retryable": false
}}
```

| Field | |
| --- | --- |
| `code` | What happened, as a stable name. **Branch on this**, never on the words. A code is never reused for another meaning. |
| `status` | The HTTP status, repeated in the body. |
| `title` | A short, fixed name for the code. |
| `detail` | A sentence about this occurrence, for a person to read. Its wording may change. |
| `instance` | The path that was requested. |
| `traceId` | Quote it when contacting support; it finds the full record of the request. |
| `params` | Values that belong to the code, listed on each code's page. |
| `errors` | For `VALIDATION_FAILED`: one entry per field, with a JSON `pointer`, a `code` and a `detail`. |
| `cause` | When another system failed (a connector, the query engine, a flow step): its `system`, `name`, `status`, `message` and, for SQL, `location`. |
| `retryable` | Whether the same request may succeed later as it is. When `retryAfter` is given, wait that many seconds. |

## Codes

| Code | Status | Title |
| --- | --- | --- |
{rows}
"""


def main(catalog_path):
    catalog = json.loads(Path(catalog_path).read_text())["codes"]
    meanings = json.loads((ERRORS / "meanings.json").read_text())
    missing = [c["code"] for c in catalog if c["code"] not in meanings]
    if missing:
        sys.exit("No meaning in errors/meanings.json for: " + ", ".join(missing))
    for stale in ERRORS.glob("*.mdx"):
        stale.unlink()
    for entry in catalog:
        meaning, fix = meanings[entry["code"]]
        (ERRORS / f"{kebab(entry['code'])}.mdx").write_text(page(entry, meaning, fix))
    rows = "\n".join(f"| [`{c['code']}`](/errors/{kebab(c['code'])}) | {c['status']} | {c['title']} |" for c in catalog)
    (ERRORS / "overview.mdx").write_text(OVERVIEW.format(rows=rows))

    docs = json.loads((ROOT / "docs.json").read_text())
    tab = next(t for t in docs["navigation"]["tabs"] if t.get("tab") == "API Reference")
    group = {"group": "Errors", "pages": ["errors/overview"] + [f"errors/{kebab(c['code'])}" for c in catalog]}
    groups = [g for g in tab["groups"] if g.get("group") != "Errors"]
    groups.insert(1, group)
    tab["groups"] = groups
    (ROOT / "docs.json").write_text(json.dumps(docs, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {len(catalog)} code pages and errors/overview.mdx")


if __name__ == "__main__":
    main(sys.argv[1])
