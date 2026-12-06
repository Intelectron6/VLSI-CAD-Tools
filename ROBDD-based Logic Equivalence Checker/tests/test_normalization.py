"""
Cross-format equivalence test with different variable names/orders.

Tests that CSV, expression, and netlist inputs with different variable
names and orders all normalize to A-Z alphabetically and produce
equivalent ROBDDs.
"""

import sys
import os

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
    build_roBDD,
    equivalent,
    count_nodes,
)

EXAMPLES_DIR = os.path.join(PROJECT_ROOT, 'examples')


def test_cross_format_equivalence(name: str, csv_file: str, expr_file: str,
                                  netlist_file: str):
    """Test that all three input formats produce equivalent ROBDDs."""
    print(f"\n{'='*70}")
    print(f"TEST: {name}")
    print(f"{'='*70}")

    csv_path = os.path.join(EXAMPLES_DIR, csv_file)
    expr_path = os.path.join(EXAMPLES_DIR, expr_file)
    netlist_path = os.path.join(EXAMPLES_DIR, netlist_file)

    # Parse all 3 formats
    fmt_csv = format_from_csv(csv_path)
    fmt_expr = format_from_expression(open(expr_path).read().strip())
    fmt_net = format_from_netlist(netlist_path)

    # Verify all inputs are normalized to ['A', 'B', 'C']
    for label, fmt in [('CSV', fmt_csv), ('Expression', fmt_expr),
                       ('Netlist', fmt_net)]:
        assert fmt['inputs'] == ['A', 'B', 'C'], \
            f"{label} inputs: {fmt['inputs']} (expected ['A','B','C'])"
        print(f"  {label}: inputs = {fmt['inputs']} OK")

    # Build ROBDDs
    reset_node_counter()
    r1 = build_roBDD(fmt_csv)
    reset_node_counter()
    r2 = build_roBDD(fmt_expr)
    reset_node_counter()
    r3 = build_roBDD(fmt_net)

    print(f"\n  ROBDD node counts: CSV={count_nodes(r1)}, "
          f"Expr={count_nodes(r2)}, Net={count_nodes(r3)}")

    # Check equivalence
    e12 = equivalent(r1, r2)
    e13 = equivalent(r1, r3)
    e23 = equivalent(r2, r3)

    print(f"  CSV vs Expression: {e12}")
    print(f"  CSV vs Netlist: {e13}")
    print(f"  Expression vs Netlist: {e23}")

    assert e12, "CSV vs Expression should be equivalent"
    assert e13, "CSV vs Netlist should be equivalent"
    assert e23, "Expression vs Netlist should be equivalent"

    print(f"  All equivalence checks PASSED")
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
        r = test_cross_format_equivalence(name, csv_f, expr_f, net_f)
        all_pass = all_pass and r

    print(f"\n{'='*70}")
    if all_pass:
        print("ALL CROSS-FORMAT EQUIVALENCE TESTS PASSED")
    else:
        print("SOME CROSS-FORMAT EQUIVALENCE TESTS FAILED")
    print(f"{'='*70}")

    return 0 if all_pass else 1


if __name__ == '__main__':
    sys.exit(main())
