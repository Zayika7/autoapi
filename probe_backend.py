import time
import json
import gemini

def make_dummy_api_doc():
    return {
        "request": {
            "args": [
                {"name": "page", "type": "integer"},
                {"name": "limit", "type": "integer"},
                {"name": "goods", "type": {"url": None}},
                {"name": "query_body", "type": {"kind": "Array", "element": {"url": None}}}
            ]
        }
    }

def make_dummy_case(i):
    return {
        "case_name": f"测试用例{i}",
        "parameters": {
            "page": 1,
            "limit": 20,
            "goods": "${goodcode}",
            "query_body": "[{\"item_id\":\"${goodcode}\",\"item_title\":\"title\"}]"
        }
    }

def run_probe(iterations=3):
    api_doc = make_dummy_api_doc()
    times = []
    for i in range(iterations):
        case = make_dummy_case(i)
        t0 = time.perf_counter()
        block = gemini.generate_scripts_for_case(api_doc, case)
        t1 = time.perf_counter()
        elapsed = t1 - t0
        times.append(elapsed)
        print(f"iter {i}: {elapsed*1000:.2f} ms")
    avg = sum(times)/len(times)
    print(f"平均: {avg*1000:.2f} ms")

if __name__ == "__main__":
    run_probe(5)

