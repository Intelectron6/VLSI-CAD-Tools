"""
Test the TUI logic directly by simulating user input.
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from parser.common_format import format_from_csv, format_from_expression
from bdd.bdd_core import build_roBDD, equivalent, bdd_equivalence_check, count_nodes
import itertools

EXAMPLES_DIR = os.path.join(PROJECT_ROOT, 'examples')


def find_counterexample(fmt1, fmt2):
    """Find an input assignment where the two functions differ."""
    inputs = fmt1['inputs']
    root1 = build_roBDD(fmt1)
    root2 = build_roBDD(fmt2)

    for bits in itertools.product([0, 1], repeat=len(inputs)):
        assignment = dict(zip(inputs, bits))
        val1 = evaluate_bdd(root1, assignment, inputs)
        val2 = evaluate_bdd(root2, assignment, inputs)
        if val1 != val2:
            return assignment, val1, val2

    return None, None, None


from bdd.bdd_core import evaluate_bdd


def test_equivalent():
    """Test equivalent circuits."""
    print("=" * 70)
    print("TEST: Circuit 1 == Circuit 2 (should be equivalent)")
    print("=" * 70)

    fmt1 = format_from_csv(os.path.join(EXAMPLES_DIR, 'expr1_andb_notc.csv'))
    fmt2 = format_from_expression(open(os.path.join(EXAMPLES_DIR, 'expr1_andb_notc.expr')).read())

    result = bdd_equivalence_check(fmt1, fmt2)
    print(f"  Circuit 1: CSV (A & B | ~C)")
    print(f"  Circuit 2: Expression (A & B | ~C)")
    print(f"  Equivalent: {result['equivalent']}")
    assert result['equivalent'], "Should be equivalent"
    print("  PASSED")


def test_not_equivalent():
    """Test non-equivalent circuits and find counterexample."""
    print()
    print("=" * 70)
    print("TEST: Circuit 1 != Circuit 2 (should NOT be equivalent)")
    print("=" * 70)

    fmt1 = format_from_csv(os.path.join(EXAMPLES_DIR, 'expr1_andb_notc.csv'))
    fmt2 = format_from_expression(open(os.path.join(EXAMPLES_DIR, 'expr2_xor.expr')).read())

    result = bdd_equivalence_check(fmt1, fmt2)
    print(f"  Circuit 1: CSV (A & B | ~C)")
    print(f"  Circuit 2: Expression (A ^ B ^ C)")
    print(f"  Equivalent: {result['equivalent']}")
    assert not result['equivalent'], "Should NOT be equivalent"

    # Find counterexample
    assignment, val1, val2 = find_counterexample(fmt1, fmt2)
    print(f"\n  Counterexample found:")
    print(f"    Inputs: {assignment}")
    print(f"    Circuit 1 output: {val1}")
    print(f"    Circuit 2 output: {val2}")
    print(f"  PASSED: Circuits correctly identified as NOT equivalent")


if __name__ == '__main__':
    test_equivalent()
    test_not_equivalent()
    print("\n" + "=" * 70)
    print("ALL TUI LOGIC TESTS PASSED")
    print("=" * 70)
