import json
import os, sys
# Ensure workspace root is on sys.path so we can import `pi.rpi_service`
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
if os.getcwd() not in sys.path:
    sys.path.insert(0, os.getcwd())
parent_cwd = os.path.dirname(os.getcwd())
if parent_cwd not in sys.path:
    sys.path.insert(0, parent_cwd)
try:
    from pi.rpi_service import dac
except Exception as e:
    print('IMPORT ERROR', e)
    print('\n-- DEBUG --')
    print('cwd=', os.getcwd())
    print('sys.path[0:6]=', sys.path[0:6])
    try:
        print('root listing=', os.listdir(_ROOT))
    except Exception as e2:
        print('root listing error', e2)
    raise

try:
    s = dac.get_status()
    out = {
        'vpnx': s.get('vpnx'),
        'thmx': s.get('thmx'),
        'hardware_spi': s.get('hardware', {}).get('spi'),
        'vouts': s.get('vouts')
    }
    print(json.dumps(out, indent=2))
except Exception as e:
    print('ERROR', str(e))
    
print('\n-- DEBUG --')
print('cwd=', os.getcwd())
import sys
print('sys.path[0:6]=', sys.path[0:6])
try:
    print('root listing=', os.listdir(_ROOT))
except Exception as e:
    print('root listing error', e)
