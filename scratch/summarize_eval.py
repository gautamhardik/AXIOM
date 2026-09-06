import json

with open('scratch/intelligence_evaluation_results.json') as f:
    d = json.load(f)

print('=== 1. NATURAL LANGUAGE VARIATIONS ===')
total_nl = 0
passed_nl = 0
for concept, items in d['natural_language'].items():
    tools = set(x['tool'] for x in items)
    successes = sum(1 for x in items if x['has_data'])
    total_nl += len(items)
    passed_nl += successes
    print(f"{concept:18}: {successes}/{len(items)} with data, tools: {tools}")
print(f"Total NL queries with data: {passed_nl}/{total_nl} ({passed_nl/total_nl*100:.1f}%)")

print('\n=== 2. SEMANTIC PAIRS ===')
for pair in d['semantic_pairs']:
    diff = pair['differentiated']
    p_name = pair['pair']
    t1 = pair['tool1']
    t2 = pair['tool2']
    print(f"{p_name:40}: differentiated={diff} | T1={t1} vs T2={t2}")

print('\n=== 3. MULTI-TOOL REASONING ===')
for m in d['multi_tool']:
    print(f"Query: {m['query']}")
    print(f"  Keys returned: {m['keys']}")
    print(f"  Chart Type: {m['chart_type']}")
    print(f"  Insight: {m['insight']}")

print('\n=== 4. CONVERSATIONAL CONTEXT ===')
for turn, data in d['conversational'].items():
    plan = data['plan']
    print(f"{turn} ({data['q']}):")
    print(f"  tool: {plan.get('tool_name')}, args: {plan.get('arguments')}")
    print(f"  insight: {data['insight']}")

print('\n=== 5. AMBIGUITY HANDLING ===')
for a in d['ambiguity']:
    print(f"Query: {a['query']:35} -> Tool: {str(a['tool']):30} Assumptions: {a['assumptions']}")

print('\n=== 6. MESSY HUMAN LANGUAGE ===')
total_messy = len(d['messy_language'])
succ_messy = sum(1 for m in d['messy_language'] if m['success'])
for m in d['messy_language']:
    print(f"Query: {m['query']:30} -> Success: {m['success']}, Tool: {m['tool']}")
print(f"Messy query success: {succ_messy}/{total_messy} ({succ_messy/total_messy*100:.1f}%)")

print('\n=== 7. HALLUCINATION & IMPOSSIBLE QUESTIONS ===')
for h in d['hallucination']:
    print(f"Query: {h['query']}")
    print(f"  Guarded: {h['refused_or_guarded']}")
    print(f"  Reason: {h.get('reason')}")
    print(f"  Insight: {h['insight']}")
