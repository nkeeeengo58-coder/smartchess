import json
from host_client.client import SmartCheckerClient


def run_tests():
    c = SmartCheckerClient(base_url="http://127.0.0.1:8000/api/v1")

    cases = [
        {"address": 0x20, "quantity": 1, "expect": 0x0065},
        {"address": 0x21, "quantity": 1, "expect": 0x0001},
        {"address": 0x22, "quantity": 1, "expect": 0x00F4},
        {"address": 0x30, "quantity": 2, "expect_seq": True},
    ]

    for case in cases:
        addr = case["address"]
        qty = case.get("quantity", 1)
        print(f"Testing address=0x{addr:04X} qty={qty} ...", end=" ")
        try:
            res = c.modbus_read(address=addr, quantity=qty)
            data = res.get("data") if isinstance(res, dict) and res.get("data") is not None else res
            values = data.get("values") if isinstance(data, dict) and data.get("values") is not None else data
            print("OK -> values=", values)
            if case.get("expect_seq"):
                # expect echoing addresses
                expected = [(addr + i) & 0xFFFF for i in range(qty)]
                print(" expected seq=", expected)
            else:
                expect = case.get("expect")
                if isinstance(values, list) and values:
                    found = int(values[0])
                    print(f" found=0x{found:04X}", end="")
                    if expect is not None:
                        print(" -> PASS" if found == expect else f" -> FAIL (expect 0x{expect:04X})")
                    else:
                        print()
                else:
                    print(" -> FAIL (no values)")
        except Exception as e:
            print("ERROR ->", e)

    # simulate error
    print('\nTesting simulated error response...')
    try:
        import requests
        r = requests.post('http://127.0.0.1:8000/api/v1/modbus/read', json={'address': 0x20, 'quantity': 1, 'simulate_error': True})
        print('HTTP', r.status_code, r.text)
    except Exception as e:
        print('HTTP ERROR', e)


if __name__ == '__main__':
    run_tests()
