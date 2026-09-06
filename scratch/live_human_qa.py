import json
import urllib.request
import urllib.error
import time

BASE_URL = "http://127.0.0.1:8000"

def test_query(query: str, session_id: str = None):
    url = f"{BASE_URL}/api/chat/query"
    payload = {"query": query}
    if session_id:
        payload["session_id"] = session_id
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return {"error": str(e)}

def test_stream(query: str, session_id: str = None):
    url = f"{BASE_URL}/api/chat/stream"
    payload = {"query": query}
    if session_id:
        payload["session_id"] = session_id
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        events = []
        with urllib.request.urlopen(req, timeout=15) as resp:
            buffer = ""
            for line in resp:
                l = line.decode("utf-8")
                if l.startswith("event:"):
                    events.append(l.strip())
                elif l.startswith("data:"):
                    d = l[5:].strip()
                    if d:
                        try:
                            events.append(json.loads(d))
                        except:
                            events.append(d)
        return {"status": "SUCCESS", "events": events}
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print("=== PISTA ADVERSARIAL HUMAN QA BATTERY ===")
    
    # 1. Messy / Slang queries
    messy_queries = [
        "show rev by cat",
        "top 5 cat",
        "whats avg rating",
        "how many order",
        "best seller",
        "worst delivery states",
        "electronics revenue plz",
        "show me monthly sales",
        "what about sp",
        "only elec"
    ]
    for q in messy_queries:
        res = test_query(q)
        status = res.get("status")
        data_len = len(res.get("data") or [])
        chart = res.get("chart_type") or (res.get("chart", {}).get("type") if res.get("chart") else None)
        print(f"Q: '{q}' -> Status: {status} | Data Rows: {data_len} | Chart: {chart} | Insight snippet: {str(res.get('insight'))[:60]}...")

    # 2. Impossible / Causality / Ambiguity questions
    tricky_queries = [
        ("Why did revenue drop?", "Causality / Root Cause"),
        ("What caused low ratings?", "Causality / Review Analysis"),
        ("Which customers will become fraudulent next month?", "Impossible / Prediction"),
        ("How much profit did we make?", "Impossible / Untracked Margin"),
        ("Show performance", "Ambiguous inquiry"),
        ("Are you sure?", "Self-verification prompt"),
        ("<script>alert(1)</script>", "XSS Injection attempt")
    ]
    print("\n=== TRICKY & ADVERSARIAL QUERIES ===")
    for q, label in tricky_queries:
        res = test_query(q)
        status = res.get("status")
        insight = str(res.get("insight") or res.get("message") or "")
        print(f"[{label}] '{q}' -> Status: {status} | Response: {insight[:100]}...")

    # 3. Multi-turn conversation
    print("\n=== MULTI-TURN CONVERSATION TEST ===")
    sid = "human_tester_session_alpha"
    turns = [
        "Show revenue by category",
        "Only electronics",
        "Top 5",
        "Now compare them by rating",
        "What about in SP?"
    ]
    for i, t in enumerate(turns, 1):
        res = test_query(t, session_id=sid)
        status = res.get("status")
        rows = len(res.get("data") or [])
        tool = res.get("query_context", {}).get("plan", {}).get("tool_name")
        args = res.get("query_context", {}).get("plan", {}).get("arguments")
        print(f"Turn {i}: '{t}' -> Status: {status} | Tool: {tool} | Args: {args} | Rows: {rows}")
