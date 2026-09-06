import asyncio
import aiohttp
import time
import numpy as np
import psutil
import os
import requests

API_URL = "http://127.0.0.1:8000/api/chat/query"

TEST_QUERIES = [
    "monthly revenue 2017",
    "top product categories by revenue",
    "top sellers by revenue",
    "share of credit card payments",
    "worst delivery states by delay",
    "customer reviews overall",
    "monthly orders 2017",
    "delivery performance in SP"
]

async def fire_request(session, query, sem):
    async with sem:
        start = time.perf_counter()
        try:
            async with session.post(API_URL, json={"query": query, "context": {}}, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                elapsed = time.perf_counter() - start
                data = await resp.json()
                status = data.get("status")
                is_success = (resp.status == 200 and status == "SUCCESS")
                return {
                    "success": is_success,
                    "status_code": resp.status,
                    "elapsed": elapsed,
                    "db_lock": "locked" in str(data).lower() or "busy" in str(data).lower()
                }
        except Exception as e:
            elapsed = time.perf_counter() - start
            return {
                "success": False,
                "status_code": 0,
                "elapsed": elapsed,
                "error": str(e),
                "db_lock": "locked" in str(e).lower()
            }

async def run_concurrency_tier(concurrency_level):
    sem = asyncio.Semaphore(concurrency_level)
    async with aiohttp.ClientSession() as session:
        tasks = []
        for i in range(concurrency_level):
            q = TEST_QUERIES[i % len(TEST_QUERIES)]
            tasks.append(fire_request(session, q, sem))
        results = await asyncio.gather(*tasks)
    return results

def test_concurrency():
    print("\n--- 1. Concurrency Tiers (1, 5, 10, 25, 50 Concurrent Requests) ---")
    tiers = [1, 5, 10, 25, 50]
    tier_stats = {}
    
    for level in tiers:
        results = asyncio.run(run_concurrency_tier(level))
        successes = [r for r in results if r["success"]]
        failures = [r for r in results if not r["success"]]
        latencies = [r["elapsed"] for r in results]
        locks = sum(1 for r in results if r["db_lock"])
        
        avg_lat = np.mean(latencies)
        p95_lat = np.percentile(latencies, 95)
        max_lat = np.max(latencies)
        succ_rate = (len(successes) / level) * 100.0
        
        print(f"Tier {level:2d} Requests: Success {succ_rate:5.1f}% ({len(successes)}/{level}) | Avg: {avg_lat:5.2f}s | p95: {p95_lat:5.2f}s | Max: {max_lat:5.2f}s | SQLite Locks: {locks}")
        tier_stats[level] = {
            "success_rate": succ_rate,
            "avg_latency": avg_lat,
            "p95_latency": p95_lat,
            "max_latency": max_lat,
            "locks": locks
        }
        assert succ_rate >= 90.0, f"Concurrency level {level} had low success rate: {succ_rate}%"
        assert locks == 0, f"SQLite locking errors detected at concurrency {level}!"
        
    return tier_stats

def test_100_sequential():
    print("\n--- 2. 100 Sequential Analytical Queries (Memory, Leaks, Stability) ---")
    process = psutil.Process(os.getpid())
    start_mem = process.memory_info().rss / (1024 * 1024)
    
    latencies = []
    successes = 0
    failures = 0
    lock_errors = 0
    
    start_time = time.perf_counter()
    for i in range(1, 101):
        q = TEST_QUERIES[(i - 1) % len(TEST_QUERIES)]
        t0 = time.perf_counter()
        try:
            r = requests.post(API_URL, json={"query": q, "context": {}}, timeout=10)
            elapsed = time.perf_counter() - t0
            latencies.append(elapsed)
            if r.status_code == 200 and r.json().get("status") == "SUCCESS":
                successes += 1
            else:
                failures += 1
                if "locked" in r.text.lower() or "busy" in r.text.lower():
                    lock_errors += 1
        except Exception as e:
            elapsed = time.perf_counter() - t0
            latencies.append(elapsed)
            failures += 1
            
        if i % 25 == 0:
            current_mem = process.memory_info().rss / (1024 * 1024)
            print(f"   Completed {i:3d}/100 queries | Recent Avg Lat: {np.mean(latencies[-25:]):.3f}s | Client Mem: {current_mem:.1f} MB")
            
    total_time = time.perf_counter() - start_time
    end_mem = process.memory_info().rss / (1024 * 1024)
    mem_growth = end_mem - start_mem
    
    print(f"\n100-Query Results:")
    print(f"Total Time:      {total_time:.2f}s ({total_time / 100:.3f}s / query)")
    print(f"Successes:       {successes}/100 ({successes}% success rate)")
    print(f"Failures:        {failures}")
    print(f"SQLite Locks:    {lock_errors}")
    print(f"Avg Latency:     {np.mean(latencies):.3f}s")
    print(f"p95 Latency:     {np.percentile(latencies, 95):.3f}s")
    print(f"Max Latency:     {np.max(latencies):.3f}s")
    print(f"Memory Growth:   +{mem_growth:.2f} MB (from {start_mem:.1f} MB to {end_mem:.1f} MB)")
    
    assert successes >= 98, f"Sequential test had unexpected failures: {failures}"
    assert lock_errors == 0, f"SQLite locks encountered in sequential test: {lock_errors}"
    assert mem_growth < 50.0, f"Excessive memory growth: +{mem_growth:.2f} MB"
    print("PASS: 100 sequential queries completed with 0 locks and stable memory.")

def run_phase_f():
    print("=== PHASE F: Performance, Concurrency & Stability Validation ===")
    test_concurrency()
    test_100_sequential()
    print("\nVERDICT: PASS — Concurrency stability, zero database locks, and stable memory confirmed.")

if __name__ == "__main__":
    run_phase_f()
