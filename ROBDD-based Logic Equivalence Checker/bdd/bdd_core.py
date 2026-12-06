"""
BDD (Binary Decision Diagram) core for the ROBDD-based Logic Equivalence Checker.

This module implements:
- BDDNode: a node in the decision diagram (internal variable-test node or terminal leaf)
- build_bdd(): convert a common-format truth table into a BDD
- print_bdd(): print the BDD from root to leaves

The BDD is built from the common-format truth table by recursively splitting
on each input variable in order (x0, x1, ..., xn-1). No reduction is applied
yet — this is a plain BDD (not yet reduced to ROBDD).

Variable ordering follows the order of inputs in the common format.
"""

import sys
import os

# Add the project root to path so we can import parser.common_format
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from typing import Dict, List, Tuple, Optional
from parser.common_format import format_from_csv, format_from_expression, format_from_netlist


class BDDNode:
    """A node in a Binary Decision Diagram.

    Attributes
    ----------
    var_index : int or None
        Index into the inputs list. None for terminal nodes.
    low : BDDNode or None
        Child when var_index = 0. None for terminal nodes.
    high : BDDNode or None
        Child when var_index = 1. None for terminal nodes.
    is_terminal : bool
        True if this is a terminal (leaf) node.
    value : int or None
        The terminal value (0 or 1). Only meaningful if is_terminal is True.
    node_id : int
        Unique identifier for debugging/display.
    """

    _next_id = 0
    _terminal_cache: Dict[int, 'BDDNode'] = {}

    def __new__(cls, var_index=None, low=None, high=None,
                is_terminal=False, value=None):
        # Terminal nodes are singletons: only one node for value 0 and one for value 1
        if is_terminal:
            if value in cls._terminal_cache:
                return cls._terminal_cache[value]
            instance = super().__new__(cls)
            cls._terminal_cache[value] = instance
            return instance
        return super().__new__(cls)

    def __init__(self, var_index=None, low=None, high=None,
                 is_terminal=False, value=None):
        # Skip re-initialization if we returned a cached terminal
        if hasattr(self, '_initialized') and self._initialized:
            return
        self.var_index = var_index
        self.low = low
        self.high = high
        self.is_terminal = is_terminal
        self.value = value
        self.node_id = BDDNode._next_id
        BDDNode._next_id += 1
        self._initialized = True

    def __repr__(self):
        if self.is_terminal:
            return f"T{self.value}[id={self.node_id}]"
        return f"N(x{self.var_index}, low={self.low.node_id if self.low else None}, "
        f"high={self.high.node_id if self.high else None}, id={self.node_id})"


def reset_node_counter():
    """Reset the node ID counter (useful for testing)."""
    BDDNode._next_id = 0


def build_bdd(common_format: dict) -> BDDNode:
    """Build a BDD from a common-format truth table.

    Variables are tested in the order they appear in common_format['inputs'].
    The truth table is recursively split: for variable at position i,
    rows where x_i = 0 go to the low child, rows where x_i = 1 go to the
    high child. When all variables have been assigned, the remaining
    (single) row gives the terminal value.

    Parameters
    ----------
    common_format : dict
        Output of format_from_csv/format_from_expression/format_from_netlist.
        Must have 'inputs', 'output', 'truth_table', 'num_inputs'.

    Returns
    -------
    BDDNode
        The root node of the constructed BDD.
    """
    inputs = common_format['inputs']
    truth_table = common_format['truth_table']
    num_inputs = common_format['num_inputs']

    # All input combinations as keys
    all_keys = list(truth_table.keys())

    return _build_recursive(all_keys, truth_table, 0, num_inputs)


def _build_recursive(keys: List[Tuple[int, ...]],
                     truth_table: Dict[Tuple[int, ...], int],
                     var_pos: int,
                     num_inputs: int) -> BDDNode:
    """Recursively build a BDD subtree.

    Parameters
    ----------
    keys : list of tuples
        The subset of truth-table keys that reach this node.
    truth_table : dict
        The complete truth table.
    var_pos : int
        Position of the variable to test at this node (0 = first input).
    num_inputs : int
        Total number of input variables.

    Returns
    -------
    BDDNode
        The root of the subtree.
    """
    # Base case: all variables assigned — the remaining keys should all
    # map to the same output value (truth table is complete).
    if var_pos >= num_inputs:
        # All keys should give the same value
        values = {truth_table[k] for k in keys}
        if len(values) != 1:
            raise ValueError(
                f"Truth table inconsistency: keys {keys} map to multiple "
                f"values {values} at var_pos={var_pos}"
            )
        return BDDNode(is_terminal=True, value=list(values)[0])

    # Split keys by the current variable's value
    low_keys = [k for k in keys if k[var_pos] == 0]
    high_keys = [k for k in keys if k[var_pos] == 1]

    # Recursively build children
    low_child = _build_recursive(low_keys, truth_table, var_pos + 1, num_inputs)
    high_child = _build_recursive(high_keys, truth_table, var_pos + 1, num_inputs)

    return BDDNode(var_index=var_pos, low=low_child, high=high_child)


def print_bdd(root: BDDNode, input_names: List[str] = None,
              output_name: str = 'f') -> None:
    """Print the BDD from root to leaves.

    Parameters
    ----------
    root : BDDNode
        The root node of the BDD.
    input_names : list of str, optional
        Names of input variables (e.g. ['A', 'B', 'C']). If None, uses x0, x1, ...
    output_name : str
        Name of the output variable (for display only).
    """
    if input_names is None:
        input_names = [f"x{i}" for i in range(root.var_index + 1)
                       if root.var_index is not None]
        # Fallback: count depth to determine max var index
        input_names = [f"x{i}" for i in range(10)]

    print(f"\n{'='*60}")
    print(f"BDD Output: {output_name}")
    print(f"{'='*60}")
    print(f"Root node: {root}")
    print()

    _print_recursive(root, input_names, "", is_root=True)


def _print_recursive(node: BDDNode, input_names: List[str],
                     prefix: str, is_root: bool = False,
                     is_left: bool = None, edge_label: str = None) -> None:
    """Recursively print BDD nodes with tree formatting."""

    if node.is_terminal:
        edge_str = f" --{edge_label}--> " if edge_label is not None else ""
        print(f"{prefix}{edge_str}TERMINAL {node.value}")
        return

    var_name = input_names[node.var_index] if node.var_index < len(input_names) \
        else f"x{node.var_index}"

    # Print edge leading to this node
    if is_root:
        print(f"{var_name} [root]")
    else:
        edge_str = f" --{edge_label}--> "
        print(f"{prefix}{edge_str}{var_name}")

    # Print low child (var = 0)
    new_prefix = prefix + ("    " if edge_label == '1' else "|   ")
    _print_recursive(
        node.low, input_names, new_prefix,
        is_root=False, is_left=True, edge_label='0'
    )

    # Print high child (var = 1)
    new_prefix = prefix + ("    " if edge_label == '1' else "|   ")
    _print_recursive(
        node.high, input_names, new_prefix,
        is_root=False, is_left=False, edge_label='1'
    )


def bdd_to_dict(root: BDDNode, input_names: List[str] = None) -> dict:
    """Convert BDD to a nested dict for serialization/inspection."""
    if root.is_terminal:
        return {'terminal': root.value}

    var_name = input_names[root.var_index] if input_names \
        and root.var_index < len(input_names) else f"x{root.var_index}"

    return {
        'variable': var_name,
        'var_index': root.var_index,
        'low': bdd_to_dict(root.low, input_names),
        'high': bdd_to_dict(root.high, input_names),
    }


def evaluate_bdd(root: BDDNode, assignment: dict,
                 input_names: List[str] = None) -> int:
    """Evaluate the BDD for a given input assignment.

    Parameters
    ----------
    root : BDDNode
        The root of the BDD.
    assignment : dict
        Mapping from variable name to 0/1 value.
    input_names : list of str
        Ordered list of input variable names.

    Returns
    -------
    int
        The output value (0 or 1).
    """
    node = root
    while not node.is_terminal:
        var_name = input_names[node.var_index] if input_names \
            and node.var_index < len(input_names) else f"x{node.var_index}"
        val = assignment.get(var_name)
        if val is None:
            raise ValueError(f"Missing assignment for variable {var_name}")
        if val == 0:
            node = node.low
        else:
            node = node.high
    return node.value


def reduce_bdd(root: BDDNode) -> BDDNode:
    """Reduce a BDD to a Reduced Ordered BDD (ROBDD).

    Applies two reduction rules bottom-up:

    1. **Eliminate redundant nodes**: If a node's low child equals its high
       child, the variable test is unnecessary — the node is replaced by
       its child (all parents skip it).

    2. **Merge duplicate nodes**: If two nodes have the same
       ``(var_index, low, high)``, they are merged into a single node
       (node sharing via a unique table).

    Because reduction proceeds bottom-up (children before parents), any
    node whose children were reduced or merged will itself be checked for
    redundancy or duplication afterward, guaranteeing a canonical result.

    Parameters
    ----------
    root : BDDNode
        The root of the (unreduced) BDD.

    Returns
    -------
    BDDNode
        The root of the reduced ROBDD.
    """
    # Unique table: key = (var_index, low_node_id, high_node_id) -> BDDNode
    unique_table: Dict[tuple, BDDNode] = {}

    def reduce_node(node: BDDNode) -> BDDNode:
        """Recursively reduce a node and return its reduced equivalent."""
        if node.is_terminal:
            # Terminal nodes are already canonical (two terminals: 0 and 1)
            return node

        # First reduce children bottom-up
        reduced_low = reduce_node(node.low)
        reduced_high = reduce_node(node.high)

        # Rule 1: Eliminate redundant node
        # If both children are the same, this variable test is unnecessary
        if reduced_low is reduced_high:
            return reduced_low

        # Rule 2: Merge duplicate nodes via unique table
        key = (node.var_index, id(reduced_low), id(reduced_high))
        if key in unique_table:
            return unique_table[key]

        # Create new reduced node
        new_node = BDDNode(
            var_index=node.var_index,
            low=reduced_low,
            high=reduced_high,
        )
        unique_table[key] = new_node
        return new_node

    return reduce_node(root)


def build_roBDD(common_format: dict) -> BDDNode:
    """Build a Reduced Ordered BDD (ROBDD) directly from a truth table.

    This is equivalent to calling :func:`build_bdd` followed by
    :func:`reduce_bdd`, but does it in a single pass using a unique table
    during construction for efficiency.

    Parameters
    ----------
    common_format : dict
        Output of format_from_csv/format_from_expression/format_from_netlist.

    Returns
    -------
    BDDNode
        The root node of the reduced ROBDD.
    """
    inputs = common_format['inputs']
    truth_table = common_format['truth_table']
    num_inputs = common_format['num_inputs']

    all_keys = list(truth_table.keys())

    # Unique table for ROBDD construction
    unique_table: Dict[tuple, BDDNode] = {}

    def _build_reduced_recursive(keys: List[Tuple[int, ...]],
                                 truth_table: Dict[Tuple[int, ...], int],
                                 var_pos: int,
                                 num_inputs: int) -> BDDNode:
        # Base case
        if var_pos >= num_inputs:
            values = {truth_table[k] for k in keys}
            if len(values) != 1:
                raise ValueError(
                    f"Truth table inconsistency: keys {keys} map to multiple "
                    f"values {values}"
                )
            return BDDNode(is_terminal=True, value=list(values)[0])

        low_keys = [k for k in keys if k[var_pos] == 0]
        high_keys = [k for k in keys if k[var_pos] == 1]

        low_child = _build_reduced_recursive(low_keys, truth_table,
                                             var_pos + 1, num_inputs)
        high_child = _build_reduced_recursive(high_keys, truth_table,
                                              var_pos + 1, num_inputs)

        # Rule 1: Eliminate redundant node
        if low_child is high_child:
            return low_child

        # Rule 2: Merge duplicates via unique table
        key = (var_pos, id(low_child), id(high_child))
        if key in unique_table:
            return unique_table[key]

        new_node = BDDNode(var_index=var_pos, low=low_child, high=high_child)
        unique_table[key] = new_node
        return new_node

    return _build_reduced_recursive(all_keys, truth_table, 0, num_inputs)


def count_nodes(root: BDDNode) -> int:
    """Count the number of unique nodes in a BDD/ROBDD."""
    visited = set()

    def _count(node: BDDNode) -> int:
        if node.is_terminal or id(node) in visited:
            return 0
        visited.add(id(node))
        return 1 + _count(node.low) + _count(node.high)

    return _count(root)


def equivalent(root1: BDDNode, root2: BDDNode) -> bool:
    """Check if two ROBDDs represent the same boolean function.

    Two ROBDDs are equivalent iff they have the same structure: same
    variable ordering and same decisions at every node. This is checked
    by recursively comparing the root nodes: both must be terminal with
    the same value, or both must be internal nodes with the same variable
    index and equivalent low/high children.

    Parameters
    ----------
    root1 : BDDNode
        Root of the first ROBDD.
    root2 : BDDNode
        Root of the second ROBDD.

    Returns
    -------
    bool
        True if both ROBDDs represent the same function, False otherwise.
    """
    # Both terminal: compare values
    if root1.is_terminal and root2.is_terminal:
        return root1.value == root2.value

    # One terminal, one internal: not equivalent
    if root1.is_terminal or root2.is_terminal:
        return False

    # Both internal: must have same variable and equivalent children
    if root1.var_index != root2.var_index:
        return False

    return equivalent(root1.low, root2.low) and equivalent(root1.high, root2.high)


def bdd_equivalence_check(
    fmt1: dict,
    fmt2: dict
) -> dict:
    """Full equivalence check between two boolean functions.

    Builds ROBDDs from both truth tables and checks if they represent
    the same function.

    Parameters
    ----------
    fmt1, fmt2 : dict
        Common-format representations from format_from_csv/expression/netlist.

    Returns
    -------
    dict
        {
            'equivalent': bool,
            'nodes1': int,     # node count in first ROBDD
            'nodes2': int,     # node count in second ROBDD
            'root1_id': int,   # root node id of first
            'root2_id': int,   # root node id of second
        }
    """
    reset_node_counter()
    root1 = build_roBDD(fmt1)
    reset_node_counter()
    root2 = build_roBDD(fmt2)

    return {
        'equivalent': equivalent(root1, root2),
        'nodes1': count_nodes(root1),
        'nodes2': count_nodes(root2),
        'root1_id': root1.node_id,
        'root2_id': root2.node_id,
    }


if __name__ == '__main__':
    # Quick self-test
    import sys
    import os
    _PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _PROJECT_ROOT not in sys.path:
        sys.path.insert(0, _PROJECT_ROOT)

    from parser.common_format import make_common_format

    fmt = make_common_format(
        inputs=['A', 'B', 'C'],
        output='f',
        truth_table={
            (0, 0, 0): 0, (0, 0, 1): 1,
            (0, 1, 0): 1, (0, 1, 1): 0,
            (1, 0, 0): 1, (1, 0, 1): 1,
            (1, 1, 0): 0, (1, 1, 1): 1,
        },
        source='test'
    )

    reset_node_counter()
    root = build_bdd(fmt)
    print("=== Original BDD ===")
    print(f"  Nodes: {count_nodes(root)}")
    print_bdd(root, input_names=fmt['inputs'], output_name=fmt['output'])

    reset_node_counter()
    reduced = reduce_bdd(root)
    print(f"\n=== Reduced ROBDD ===")
    print(f"  Nodes: {count_nodes(reduced)}")
    print_bdd(reduced, input_names=fmt['inputs'], output_name=fmt['output'])

    # Verify evaluation still correct
    print("\n--- Evaluation verification (reduced) ---")
    for bits in [(0,0,0), (0,0,1), (0,1,0), (0,1,1),
                 (1,0,0), (1,0,1), (1,1,0), (1,1,1)]:
        assignment = dict(zip(fmt['inputs'], bits))
        expected = fmt['truth_table'][bits]
        got = evaluate_bdd(reduced, assignment, fmt['inputs'])
        status = "OK" if expected == got else "FAIL"
        print(f"  {bits} -> {got} (expected {expected}) [{status}]")

    # Test equivalence between different functions
    print("\n--- Equivalence checks ---")

    # fmt1: f = A & B | ~C
    fmt1 = fmt

    # fmt2: f = A ^ B ^ C (different function)
    fmt2 = make_common_format(
        inputs=['A', 'B', 'C'],
        output='f',
        truth_table={
            (0, 0, 0): 0, (0, 0, 1): 1,
            (0, 1, 0): 1, (0, 1, 1): 0,
            (1, 0, 0): 1, (1, 0, 1): 0,
            (1, 1, 0): 0, (1, 1, 1): 1,
        },
        source='test2'
    )

    # fmt3: Same as fmt1 but different variable order - should still be equivalent
    fmt3 = make_common_format(
        inputs=['C', 'B', 'A'],
        output='f',
        truth_table={
            (0, 0, 0): 0, (0, 0, 1): 1,
            (0, 1, 0): 1, (0, 1, 1): 0,
            (1, 0, 0): 1, (1, 0, 1): 1,
            (1, 1, 0): 0, (1, 1, 1): 1,
        },
        source='test3'
    )

    result12 = bdd_equivalence_check(fmt1, fmt2)
    print(f"  fmt1 vs fmt2 (different functions): equivalent={result12['equivalent']} "
          f"(expected False) [{'OK' if not result12['equivalent'] else 'FAIL'}]")

    result13 = bdd_equivalence_check(fmt1, fmt3)
    print(f"  fmt1 vs fmt3 (same func, diff var order): equivalent={result13['equivalent']} "
          f"(expected True) [{'OK' if result13['equivalent'] else 'FAIL'}]")

    # Self-equivalence
    result11 = bdd_equivalence_check(fmt1, fmt1)
    print(f"  fmt1 vs fmt1 (same function): equivalent={result11['equivalent']} "
          f"(expected True) [{'OK' if result11['equivalent'] else 'FAIL'}]")
