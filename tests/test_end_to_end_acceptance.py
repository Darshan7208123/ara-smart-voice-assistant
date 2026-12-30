"""
End-to-End Acceptance Test Suite for ARA
Tests all 7 required core desktop automation scenarios against the live running server.
"""

import json
import time
import requests

BASE_URL = "http://127.0.0.1:5000"

def run_test(name: str, payload: dict, expected_status: str = "completed"):
    print(f"\n=======================================================")
    print(f"RUNNING TEST: {name}")
    print(f"Payload: {json.dumps(payload)}")
    print(f"=======================================================")
    start = time.time()
    try:
        res = requests.post(f"{BASE_URL}/api/execute", json=payload, timeout=40)
        elapsed = round(time.time() - start, 2)
        print(f"HTTP Status: {res.status_code} in {elapsed}s")
        data = res.json()
        print(f"Response: success={data.get('success')}, status={data.get('status')}")
        print(f"Message: {data.get('message')}")
        
        if expected_status == "completed":
            assert data.get("success") is True, f"Test failed: {data}"
            assert data.get("status") == "completed", f"Status not completed: {data.get('status')}"
        elif expected_status == "failed":
            assert data.get("success") is False, f"Expected failure but succeeded: {data}"
            assert "error_code" in data, f"Missing error_code: {data}"
            
        print(f"PASSED: {name} ({elapsed}s)")
        return True, data
    except Exception as e:
        print(f"FAILED: {name} with error: {e}")
        return False, str(e)

def main():
    results = {}

    # 1. User Info & Health
    r = requests.get(f"{BASE_URL}/api/user_info")
    print("User Info:", r.json())
    assert r.json().get("name") == "Darshan", "User name should be Darshan"

    # Test 1: Open Chrome
    ok1, res1 = run_test("Test 1: Open Chrome", {"command": "ARA, open Chrome"})
    results["Test 1: Open Chrome"] = ok1

    # Test 2: Open YouTube & Search
    ok2, res2 = run_test("Test 2: YouTube Search", {"command": "Open YouTube and search for Python tutorials"})
    results["Test 2: YouTube Search"] = ok2

    # Test 3: VS Code Calculator Project
    ok3, res3 = run_test("Test 3: VS Code Calculator Project", {"command": "Create a calculator project in VS Code, write the code, debug it, and run it"})
    results["Test 3: VS Code Calculator Project"] = ok3

    # Test 4: Word Document Report
    ok4, res4 = run_test("Test 4: Word Document Report", {"command": "Create a properly formatted Word report about artificial intelligence"})
    results["Test 4: Word Document Report"] = ok4

    # Test 5: Edit Document Heading
    ok5, res5 = run_test("Test 5: Edit Document Heading", {"command": "Edit the document and change the third heading to blue"})
    results["Test 5: Edit Document Heading"] = ok5

    # Test 6: Read Active Webpage
    ok6, res6 = run_test("Test 6: Read Active Webpage", {"command": "Hi ARA, read this page"})
    results["Test 6: Read Active Webpage"] = ok6

    # Test 7: Persistence - Recall Name & Last Command
    ok7a, res7a = run_test("Test 7a: What is my name", {"command": "What is my name?"})
    assert "Darshan" in res7a.get("message", ""), "Recall name should contain Darshan"
    
    ok7b, res7b = run_test("Test 7b: What was my last command", {"command": "What did I ask you to do last?"})
    results["Test 7: Memory & History"] = ok7a and ok7b

    # Test 8: Controlled Failure Handling (Empty Command)
    ok8, res8 = run_test("Test 8: Controlled Error Handling", {"command": ""}, expected_status="failed")
    results["Test 8: Error Contract"] = ok8

    print("\n\n=======================================================")
    print("FINAL ACCEPTANCE TEST RESULTS SUMMARY")
    print("=======================================================")
    all_passed = True
    for test_name, passed in results.items():
        status = "PASSED" if passed else "FAILED"
        print(f"  {status}: {test_name}")
        if not passed:
            all_passed = False

    print("=======================================================")
    if all_passed:
        print("ALL ACCEPTANCE CRITERIA SUCCESSFULLY VERIFIED!")
    else:
        print("SOME TESTS FAILED.")

if __name__ == "__main__":
    main()
