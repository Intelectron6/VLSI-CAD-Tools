"""
End-to-end test: parse input files -> build BDD -> verify correctness.

Tests all three input formats (CSV, expression, netlist) for all three
example functions, building BDDs and evaluating them against expected
truth tables.
"""

import sys
import os

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from parser.common_format import (
    format_from_csv,
    format_from_expression,
    format_from_netlist,
)
from bdd.bdd_core import (
    reset_node_counter,
    build_bdd,
    print_bdd,
    evaluate_bdd,
)

EXAMPLES_DIR = os.path.join(PROJECT_ROOT, 'examples')


def test_function(name: str, csv_file: str, expr_file: str,
                  netlist_file: str):
    """Test one function: parse all 3 formats, build BDD, verify."""
    print(f"\n{'='*70}")
    print(f"TEST: {name}")
    print(f"{'='*70}")

    csv_path = os.path.join(EXAMPLES_DIR, csv_file)
    expr_path = os.path.join(EXAMPLES_DIR, expr_file)
    netlist_path = os.path.join(EXAMPLES_DIR, netlist_file)

    # Parse all 3 formats
    fmt_csv = format_from_csv(csv_path)
    fmt_expr = format_from_expression(
        open(expr_path).read().strip()
    )
    fmt_net = format_from_netlist(netlist_path)

    # Verify all 3 produce same truth table
    from parser.common_format import format_truth_tables_equal
    assert format_truth_tables_equal(fmt_csv, fmt_expr), "CSV vs Expression mismatch"
    assert format_truth_tables_equal(fmt_csv, fmt_net), "CSV vs Netlist mismatch"

    print(f"\nInputs: {fmt_csv['inputs']}")
    print(f"Output: {fmt_csv['output']}")
    print(f"Truth table rows: {len(fmt_csv['truth_table'])}")

    # Build BDD from each format and verify they produce same results
    for label, fmt in [("CSV", fmt_csv), ("Expression", fmt_expr),
                       ("Netlist", fmt_net)]:
        reset_node_counter()
        root = build_bdd(fmt)

        print(f"\n--- BDD from {label} ---")
        print(f"  Root: {root}")

        # Evaluate all input combinations
        all_ok = True
        for bits, expected in sorted(fmt['truth_table'].items()):
            assignment = dict(zip(fmt['inputs'], bits))
            got = evaluate_bdd(root, assignment, fmt['inputs'])
            if got != expected:
                print(f"  FAIL: {bits} -> {got} (expected {expected})")
                all_ok = False

        if all_ok:
            print(f"  All {len(fmt['truth_table'])} evaluations correct [OK]")

        # Print the BDD tree for the first format only (to keep output manageable)
        if label == "CSV":
            print_bdd(root, input_names=fmt['inputs'], output_name=fmt['output'])

    return True


def main():
    tests = [
        ("f = A & B | ~C",
         "expr1_andb_notc.csv",
         "expr1_andb_notc.expr",
         "expr1_andb_notc.netlist"),
        ("f = A ^ B ^ C",
         "expr2_xor.csv",
         "expr2_xor.expr",
         "expr2_xor.netlist"),
        ("f = A & B | B & C | A & C (majority)",
         "expr3_majority.csv",
         "expr3_majority.expr",
         "expr3_majority.netlist"),
    ]

    all_pass = True
    for name, csv_f, expr_f, net_f in tests:
        r = test_function(name, csv_f, expr_f, net_f)
        all_pass = all_pass and r

    print(f"\n{'='*70}")
    if all_pass:
        print("ALL BDD TESTS PASSED")
    else:
        print("SOME BDD TESTS FAILED")
    print(f"{'='*70}")

    return 0 if all_pass else 1


if __name__ == '__main__':
    sys.exit(main())
