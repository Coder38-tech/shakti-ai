import json
import urllib.request
import urllib.error
import time
import math
import sys

BASE_URL = "http://127.0.0.1:8000/api/v1"

def http_get(path):
    url = f"{BASE_URL}{path}"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            status = resp.status
            body = json.loads(resp.read().decode())
            return status, body
    except urllib.error.HTTPError as e:
        body = json.loads(e.read().decode()) if e.headers.get_content_type() == 'application/json' else e.read().decode()
        return e.code, body
    except Exception as e:
        return 0, str(e)

def http_post(path, payload):
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            status = resp.status
            body = json.loads(resp.read().decode())
            return status, body
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode())
        except Exception:
            body = str(e)
        return e.code, body
    except Exception as e:
        return 0, str(e)

def run_verification():
    results = {}
    print("==================================================")
    print("CYCLONE SHAKTI — PHASE 4.6C RUNTIME VERIFICATION")
    print("==================================================")

    # STEP 3: Basic API Verification
    print("\n--- STEP 3: Basic API Verification ---")
    
    # 1. Health
    s_health, b_health = http_get("/health")
    print(f"1. GET /health -> Status {s_health}, Status field: {b_health.get('status')}")
    results["health"] = {"status_code": s_health, "body": b_health}

    # 2. Models
    s_models, b_models = http_get("/models")
    print(f"2. GET /models -> Status {s_models}, Count: {len(b_models) if isinstance(b_models, list) else 0}")
    results["models"] = {"status_code": s_models, "body": b_models}

    # 3. ML Status
    s_ml_status, b_ml_status = http_get("/ml/status")
    print(f"3. GET /ml/status -> Status {s_ml_status}, Service: {b_ml_status.get('service')}, Models: {list(b_ml_status.get('models', {}).keys())}")
    results["ml_status"] = {"status_code": s_ml_status, "body": b_ml_status}

    # 4. Cyclones
    s_cyc, b_cyc = http_get("/cyclones/")
    print(f"4. GET /cyclones/ -> Status {s_cyc}, Total Cyclones: {len(b_cyc) if isinstance(b_cyc, list) else 0}")
    results["cyclones"] = {"status_code": s_cyc, "count": len(b_cyc) if isinstance(b_cyc, list) else 0}

    # Identify test cyclones in database
    cyclones_list = b_cyc if isinstance(b_cyc, list) else []
    print(f"Found {len(cyclones_list)} existing cyclones in database.")

    # STEP 4: Center Prediction Runtime Test (with DB historical observation or explicit coordinates)
    print("\n--- STEP 4: Anchored Center Prediction Runtime Test ---")
    
    # Test with cyclone_id having observation history or explicit coordinates
    anchored_payload = {
        "latitude": 16.5,
        "longitude": 84.0,
        "delta_time_hours": 3.0
    }
    s_cnt_anchored, b_cnt_anchored = http_post("/ml/predict/center", anchored_payload)
    print(f"POST /ml/predict/center (Anchored explicit) -> Status: {s_cnt_anchored}")
    print(f"  Source: {b_cnt_anchored.get('source')}")
    print(f"  Status: {b_cnt_anchored.get('status')}")
    print(f"  Coordinates: ({b_cnt_anchored.get('latitude')}, {b_cnt_anchored.get('longitude')})")
    print(f"  Delta: (dLat={b_cnt_anchored.get('delta_latitude')}, dLon={b_cnt_anchored.get('delta_longitude')})")
    print(f"  Confidence: {b_cnt_anchored.get('confidence')}")
    results["anchored_center_test"] = {"status_code": s_cnt_anchored, "body": b_cnt_anchored}

    # Test with database cyclone lookup if cyclones exist
    if cyclones_list:
        target_cyclone = cyclones_list[0]
        c_id = target_cyclone["id"]
        # Query single cyclone with observations
        s_c_detail, b_c_detail = http_get(f"/cyclones/{c_id}")
        print(f"Testing DB lookup on Cyclone '{target_cyclone.get('name')}' ({c_id})...")
        s_cnt_db, b_cnt_db = http_post("/ml/predict/center", {"cyclone_id": c_id})
        print(f"POST /ml/predict/center (DB lookup) -> Status: {s_cnt_db}, Source: {b_cnt_db.get('source')}, Lat: {b_cnt_db.get('latitude')}, Lon: {b_cnt_db.get('longitude')}")
        results["db_anchored_center_test"] = {"status_code": s_cnt_db, "body": b_cnt_db}

    # STEP 5: No-Anchor Runtime Test
    print("\n--- STEP 5: No-Anchor Runtime Test ---")
    non_existent_id = "00000000-0000-0000-0000-000000000000"
    s_no_anchor, b_no_anchor = http_post("/ml/predict/center", {"cyclone_id": non_existent_id})
    print(f"POST /ml/predict/center (No Anchor) -> Status: {s_no_anchor}")
    print(f"  Source: {b_no_anchor.get('source')}")
    print(f"  Status: {b_no_anchor.get('status')}")
    print(f"  Latitude: {b_no_anchor.get('latitude')}")
    print(f"  Longitude: {b_no_anchor.get('longitude')}")
    print(f"  Confidence: {b_no_anchor.get('confidence')}")
    results["no_anchor_test"] = {"status_code": s_no_anchor, "body": b_no_anchor}

    # STEP 6: Existing ML Regression
    print("\n--- STEP 6: Existing ML Regression Tests ---")
    
    # 1. Intensity
    s_int, b_int = http_post("/ml/predict/intensity", {
        "cyclone_id": "runtime_test",
        "latitude": 15.0,
        "longitude": 85.0,
        "year": 2026,
        "month": 5
    })
    print(f"1. POST /ml/predict/intensity -> Status: {s_int}, Wind km/h: {b_int.get('maximum_sustained_wind_kmh')}, Category: {b_int.get('classification')}")
    results["intensity_regression"] = {"status_code": s_int, "body": b_int}

    # 2. RI
    s_ri, b_ri = http_post("/ml/predict/ri", {
        "cyclone_id": "runtime_test",
        "latitude": 15.0,
        "longitude": 85.0,
        "wind_knots": 55.0,
        "month": 5
    })
    print(f"2. POST /ml/predict/ri -> Status: {s_ri}, Probability: {b_ri.get('risk_probability')}, Classification: {b_ri.get('classification')}")
    results["ri_regression"] = {"status_code": s_ri, "body": b_ri}

    # 3. Track
    obs_seq = [
        {"lead_hours": i * 3, "latitude": 12.0 + i * 0.4, "longitude": 82.0 + i * 0.5, "wind_knots": 45.0 + i * 2, "pressure_hpa": 995.0 - i * 2}
        for i in range(8)
    ]
    s_trk, b_trk = http_post("/ml/predict/track", {
        "cyclone_id": "runtime_test",
        "observations": obs_seq
    })
    pts_count = len(b_trk.get('forecast', []))
    print(f"3. POST /ml/predict/track -> Status: {s_trk}, Forecast Points: {pts_count}")
    results["track_regression"] = {"status_code": s_trk, "points_count": pts_count, "body": b_trk}

    # STEP 7: Database Isolation Check
    print("\n--- STEP 7: Database Cyclone Isolation Check ---")
    # Query with non-existent cyclone vs another cyclone
    s_iso1, b_iso1 = http_post("/ml/predict/center", {"cyclone_id": "ISO_TEST_CYC_A"})
    s_iso2, b_iso2 = http_post("/ml/predict/center", {"cyclone_id": "ISO_TEST_CYC_B"})
    print(f"Cyclone A lookup -> Source: {b_iso1.get('source')}, Lat: {b_iso1.get('latitude')}")
    print(f"Cyclone B lookup -> Source: {b_iso2.get('source')}, Lat: {b_iso2.get('latitude')}")
    results["cyclone_isolation"] = {
        "cyclone_a": {"status_code": s_iso1, "source": b_iso1.get('source')},
        "cyclone_b": {"status_code": s_iso2, "source": b_iso2.get('source')}
    }

    # STEP 8: Dateline Check
    print("\n--- STEP 8: Dateline Wrapping Runtime Check ---")
    # Positive edge (+179.8 deg)
    s_dl_pos, b_dl_pos = http_post("/ml/predict/center", {"latitude": 12.0, "longitude": 179.8, "delta_time_hours": 3.0})
    lon_pos = b_dl_pos.get("longitude")
    print(f"Positive edge (+179.8) -> Predicted Lon: {lon_pos}, in [-180, 180]: {-180.0 <= lon_pos <= 180.0}")

    # Negative edge (-179.8 deg)
    s_dl_neg, b_dl_neg = http_post("/ml/predict/center", {"latitude": 12.0, "longitude": -179.8, "delta_time_hours": 3.0})
    lon_neg = b_dl_neg.get("longitude")
    print(f"Negative edge (-179.8) -> Predicted Lon: {lon_neg}, in [-180, 180]: {-180.0 <= lon_neg <= 180.0}")
    results["dateline"] = {
        "pos_edge": {"input_lon": 179.8, "status": s_dl_pos, "pred_lon": lon_pos, "is_valid": -180.0 <= lon_pos <= 180.0},
        "neg_edge": {"input_lon": -179.8, "status": s_dl_neg, "pred_lon": lon_neg, "is_valid": -180.0 <= lon_neg <= 180.0}
    }

    print("\n==================================================")
    print("RUNTIME VERIFICATION SUMMARY")
    print("==================================================")
    print(json.dumps(results, indent=2))
    return results

if __name__ == "__main__":
    run_verification()
