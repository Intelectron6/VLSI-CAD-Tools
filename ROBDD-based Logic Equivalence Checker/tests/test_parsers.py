"""
Verification script for ROBDD Logic Equivalence Checker parsers.

Tests that CSV, expression, and netlist parsers all produce identical
common-format truth tables for the same boolean functions.

Test cases:
  1. f = A & B | ~C  (3 inputs)
  2. f = A ^ B ^ C   (XOR, 3 inputs)
  3. f = A & B | B & C | A & C  (majority, 3 inputs)

For each test case, all three input formats (CSV, expression, netlist)
should produce identical truth tables.
"""

import sys
import os

# Add the project root to path
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

from parser.common_format import (
    format_from_csv,
    format_from_expression,
    format_from_netlist,
    format_truth_tables_equal,
)

EXAMPLES_DIR = os.path.join(PROJECT_DIR, 'examples')


def test_case(name: str, csv_file: str, expr_file: str, netlist_file: str):
    """Test one function across all three input formats."""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")

    csv_path = os.path.join(EXAMPLES_DIR, csv_file)
    expr_path = os.path.join(EXAMPLES_DIR, expr_file)
    netlist_path = os.path.join(EXAMPLES_DIR, netlist_file)

    # Parse from CSV
    fmt_csv = format_from_csv(csv_path)
    print(f"\nCSV ({csv_file}):")
    print(f"  inputs: {fmt_csv['inputs']}")
    print(f"  output: {fmt_csv['output']}")
    print(f"  num_inputs: {fmt_csv['num_inputs']}")
    print(f"  truth_table entries: {len(fmt_csv['truth_table'])}")

    # Parse from expression
    with open(expr_path, 'r') as f:
        expr_str = f.read().strip()
    fmt_expr = format_from_expression(expr_str)
    print(f"\nExpression ({expr_file}):")
    print(f"  expression: {expr_str}")
    print(f"  inputs: {fmt_expr['inputs']}")
    print(f"  output: {fmt_expr['output']}")
    print(f"  num_inputs: {fmt_expr['num_inputs']}")
    print(f"  truth_table entries: {len(fmt_expr['truth_table'])}")

    # Parse from netlist
    fmt_net = format_from_netlist(netlist_path)
    print(f"\nNetlist ({netlist_file}):")
    print(f"  inputs: {fmt_net['inputs']}")
    print(f"  output: {fmt_net['output']}")
    print(f"  num_inputs: {fmt_net['num_inputs']}")
    print(f"  truth_table entries: {len(fmt_net['truth_table'])}")

    # Compare CSV vs Expression
    csv_vs_expr = format_truth_tables_equal(fmt_csv, fmt_expr)
    print(f"\nCSV vs Expression: {'MATCH' if csv_vs_expr else 'MISMATCH'}")

    # Compare CSV vs Netlist
    csv_vs_net = format_truth_tables_equal(fmt_csv, fmt_net)
    print(f"CSV vs Netlist: {'MATCH' if csv_vs_net else 'MISMATCH'}")

    # Compare Expression vs Netlist
    expr_vs_net = format_truth_tables_equal(fmt_expr, fmt_net)
    print(f"Expression vs Netlist: {'MATCH' if expr_vs_net else 'MISMATCH'}")

    all_match = csv_vs_expr and csv_vs_net and expr_vs_net
    print(f"\nResult: {'ALL MATCH' if all_match else 'MISMATCH FOUND'}")

    return all_match


def main():
    all_pass = True

    # Test 1: f = A & B | ~C
    r1 = test_case(
        "f = A & B | ~C",
        "expr1_andb_notc.csv",
        "expr1_andb_notc.expr",
        "expr1_andb_notc.netlist",
    )
    all_pass = all_pass and r1

    # Test 2: f = A ^ B ^ C (XOR)
    r2 = test_case(
        "f = A ^ B ^ C",
        "expr2_xor.csv",
        "expr2_xor.expr",
        "expr2_xor.netlist",
    )
    all_pass = all_pass and r2

    # Test 3: f = A & B | B & C | A & C (majority)
    r3 = test_case(
        "f = A & B | B & C | A & C",
        "expr3_majority.csv",
        "expr3_majority.expr",
        "expr3_majority.netlist",
    )
    all_pass = all_pass and r3

    print(f"\n{'='*60}")
    if all_pass:
        print("ALL PARSER TESTS PASSED")
    else:
        print("SOME PARSER TESTS FAILED")
    print(f"{'='*60}")

    return 0 if all_pass else 1


if __name__ == '__main__':
    sys.exit(main())
