import asyncio
import httpx
import time
import json
import statistics

BASE_URL = "http://127.0.0.1:8000"

TEST_QUERIES = [
    "Show monthly revenue for 2017",
    "What are the top 5 product categories by revenue?",
    "Show payment method breakdown",
    "How slow are deliveries in Rio compared to Sao Paulo?",
    "Who are the rockstar merchants driving the most sales?",
    "Are buyers pissed off? What do the reviews look like?",
    "Hey, what were our biggest cash cow categories last year?",
    "Which regions are lagging behind in on-time delivery?",
    "Can you show me how much dough we made month over month in 2017?",
    "Top categories by volume in SP"
]

async def send_single_query(client: httpx.AsyncClient, query: str, req_id: int):
    t0 = time.time()
    session_id = f"parallel_sess_{req_id % 5}"
    payload = {"query": query, "session_id": session_id}
    try:
        resp = await client.post(f"{BASE_URL}/api/chat/query", json=payload, timeout=30.0)
        elapsed = (time.time() - t0) * 1000
        if resp.status_code == 200:
            data = resp.json()
            is_success = data.get("status") == "SUCCESS"
            return {
                "id": req_id,
                "status": "SUCCESS" if is_success else "ERROR",
                "http_status": resp.status_code,
                "elapsed_ms": elapsed,
                "rows": len(data.get("data", [])),
                "has_insight": bool(data.get("insight")),
                "session_id": session_id
            }
        else:
            return {
                "id": req_id,
                "status": "HTTP_FAIL",
                "http_status": resp.status_code,
                "elapsed_ms": elapsed,
                "error": resp.text[:100]
            }
    except Exception as e:
        return {
            "id": req_id,
            "status": "EXCEPTION",
            "http_status": 0,
            "elapsed_ms": (time.time() - t0) * 1000,
            "error": str(e)
        }

async def run_parallel_test(concurrency_level: int):
    print(f"\n--- Testing Concurrency Level: {concurrency_level} Parallel Queries ---")
    async with httpx.AsyncClient(limits=httpx.Limits(max_connections=100, max_keepalive_connections=50)) as client:
        t_start = time.time()
        tasks = [
            send_single_query(client, TEST_QUERIES[i % len(TEST_QUERIES)], i + 1)
            for i in range(concurrency_level)
        ]
        results = await asyncio.gather(*tasks)
        total_time = time.time() - t_start

    successful = [r for r in results if r["status"] == "SUCCESS"]
    failed = [r for r in results if r["status"] != "SUCCESS"]
    latencies = [r["elapsed_ms"] for r in results]

    success_rate = (len(successful) / len(results)) * 100
    avg_lat = statistics.mean(latencies)
    p50_lat = statistics.median(latencies)
    p95_lat = sorted(latencies)[int(len(latencies) * 0.95)] if len(latencies) > 1 else max(latencies)

    print(f"Results for Concurrency {concurrency_level}:")
    print(f"  Total Requests:  {len(results)}")
    print(f"  Success Count:   {len(successful)} ({success_rate:.1f}%)")
    print(f"  Fail Count:      {len(failed)}")
    print(f"  Total Duration:  {total_time:.2f}s")
    print(f"  Throughput:      {len(results) / total_time:.1f} queries/sec")
    print(f"  Avg Latency:     {avg_lat:.1f}ms")
    print(f"  Median (p50):    {p50_lat:.1f}ms")
    print(f"  95th Pct (p95):  {p95_lat:.1f}ms")

    return {
        "concurrency": concurrency_level,
        "total": len(results),
        "success": len(successful),
        "success_rate": success_rate,
        "duration_sec": round(total_time, 2),
        "throughput_qps": round(len(results) / total_time, 1),
        "avg_ms": round(avg_lat, 1),
        "p50_ms": round(p50_lat, 1),
        "p95_ms": round(p95_lat, 1)
    }

async def main():
    print("=" * 75)
    print("  PISTA MULTI-QUERY CONCURRENCY & PARALLEL EXECUTION BENCHMARK")
    print("  Testing 5, 10, 20, and 50 simultaneous parallel async requests")
    print("=" * 75)

    summary = []
    for level in [5, 10, 20, 50]:
        res = await run_parallel_test(level)
        summary.append(res)
        await asyncio.sleep(0.5)

    print("\n" + "=" * 75)
    print("  PARALLEL CONCURRENCY SUMMARY TABLE")
    print("=" * 75)
    print(f"{'Concurrency':<12} | {'Success Rate':<14} | {'Total Time':<12} | {'Throughput':<14} | {'p50 Latency':<12}")
    print("-" * 75)
    for s in summary:
        print(f"{s['concurrency']:<12} | {s['success_rate']:<5.1f}% ({s['success']}/{s['total']}) | {s['duration_sec']:<5.2f}s      | {s['throughput_qps']:<5.1f} qps     | {s['p50_ms']:<5.1f}ms")
    print("=" * 75)

if __name__ == "__main__":
    asyncio.run(main())
