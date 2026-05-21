import subprocess
import sys


def test_docs_state_check_ok():
    """Run the docs state checker and assert it reports no unknown tokens."""
    proc = subprocess.run([sys.executable, 'tools/docs_state_check.py'], capture_output=True, text=True)
    # Print outputs in case of failure for CI visibility
    print(proc.stdout)
    print(proc.stderr, file=sys.stderr)
    assert proc.returncode == 0
    assert 'OK: no unknown state-like tokens found' in proc.stdout
