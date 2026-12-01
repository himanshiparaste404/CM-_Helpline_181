import os
from typing import Any
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

_MOCK_ROWS: list[dict[str, Any]] = [
    {
        "id": 1,
        "complaint_id": "CMP-2026-10421",
        "date": "2026-12-01",
        "district": "Bhopal",
        "department": "Water",
        "location": "Ward 14",
        "complaint_text": "Main water supply pipeline burst near Ward 14 market, severe waterlogging.",
        "contact_info": "9826012345",
        "status": "Open",
        "reply": "",
    },
    {
        "id": 2,
        "complaint_id": "CMP-2026-10422",
        "date": "2026-12-01",
        "district": "Bhopal",
        "department": "Water",
        "location": "Ward 14",
        "complaint_text": "Low water pressure and muddy water supply since morning in Ward 14.",
        "contact_info": "9826054321",
        "status": "Open",
        "reply": "",
    },
    {
        "id": 3,
        "complaint_id": "CMP-2026-10423",
        "date": "2026-11-30",
        "district": "Bhopal",
        "department": "Water",
        "location": "Ward 14",
        "complaint_text": "Road caving in due to underground pipeline leakage in Ward 14.",
        "contact_info": "9425011223",
        "status": "Open",
        "reply": "",
    },
    {
        "id": 4,
        "complaint_id": "CMP-2026-10398",
        "date": "2026-11-29",
        "district": "Bhopal",
        "department": "Electricity",
        "location": "MP Nagar",
        "complaint_text": "Frequent voltage fluctuation in Zone 2 commercial block.",
        "contact_info": "9893099887",
        "status": "Resolved",
        "reply": "Transformer phase load balanced by field team.",
    },
]


class _MockResponse:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _MockTable:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows
        self._op = "select"
        self._payload: dict[str, Any] = {}
        self._filter_col: str | None = None
        self._filter_val: Any = None

    def select(self, *_args: Any) -> "_MockTable":
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> "_MockTable":
        self._op = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> "_MockTable":
        self._op = "update"
        self._payload = dict(payload)
        return self

    def eq(self, col: str, val: Any) -> "_MockTable":
        self._filter_col = col
        self._filter_val = val
        return self

    def execute(self) -> _MockResponse:
        if self._op == "insert":
            new_row = {"id": len(self._rows) + 1, **self._payload}
            self._rows.append(new_row)
            return _MockResponse([new_row])
        if self._op == "update":
            updated = []
            for row in self._rows:
                if self._filter_col and row.get(self._filter_col) == self._filter_val:
                    row.update(self._payload)
                    updated.append(dict(row))
            return _MockResponse(updated)
        return _MockResponse([dict(r) for r in self._rows])


class _FallbackSupabase:
    def table(self, _name: str) -> _MockTable:
        return _MockTable(_MOCK_ROWS)


def get_supabase_client() -> Any:
    """Return live Supabase client, or safe fallback so app never crashes."""
    url = (os.getenv("SUPABASE_URL") or "").strip().strip('"').strip("'")
    key = (os.getenv("SUPABASE_KEY") or "").strip().strip('"').strip("'")
    if not url or not key:
        return _FallbackSupabase()
    try:
        return create_client(url, key)
    except Exception as exc:
        print(f"Supabase init fallback active: {exc}", flush=True)
        return _FallbackSupabase()


supabase: Any = get_supabase_client()