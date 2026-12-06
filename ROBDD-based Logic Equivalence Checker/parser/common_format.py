"""
Common internal format for boolean functions used by the ROBDD-based Logic
Equivalence Checker.

All three input parsers (CSV truth table, netlist, expression) convert their
input into this common format, which is then fed to the BDD core.

Format:
    {
        'inputs': ['x0', 'x1', ..., 'xn'],   # ordered list of input variable names
        'output': 'f',                         # output variable name
        'truth_table': {                       # mapping from input tuple to output value
            (0, 0, 0): 0,
            (0, 0, 1): 1,
            ...
        },
        'num_inputs': int,                     # number of input variables
        'source': 'csv' | 'netlist' | 'expression'  # provenance
    }

Assumptions:
- Single output function (combinational logic only)
- All input variables are Boolean (0 or 1)
- Truth table is complete (all 2^n input combinations present)
"""

from typing import Dict, List, Tuple, Any

import string


def normalize_variables(
    inputs: List[str],
    truth_table: Dict[Tuple[int, ...], int]
) -> tuple:
    """Normalize input variable names to A-Z with alphabetical ordering.

    All input variable names are converted to single uppercase letters
    (A, B, C, ..., Z) and sorted alphabetically. The truth table keys
    are remapped accordingly to preserve the correct variable-to-value
    mapping.

    Parameters
    ----------
    inputs : list of str
        Original input variable names in their original order.
    truth_table : dict
        Truth table mapping input tuples to output values, where each
        tuple is in the same order as ``inputs``.

    Returns
    -------
    tuple of (normalized_inputs, normalized_truth_table)
        normalized_inputs : list of str
            Variable names renamed to 'A', 'B', 'C', ... in alphabetical
            order of the original names.
        normalized_truth_table : dict
            Truth table with keys remapped to the new variable order.
    """
    num_inputs = len(inputs)

    if num_inputs > 26:
        raise ValueError(
            f"Too many input variables ({num_inputs}). Maximum supported: 26 (A-Z)."
        )

    # Sort original variable names alphabetically
    sorted_originals = sorted(inputs)

    # Map original name -> new name (A, B, C, ...)
    old_to_new = {}
    for i, orig_name in enumerate(sorted_originals):
        old_to_new[orig_name] = string.ascii_uppercase[i]

    normalized_inputs = [string.ascii_uppercase[i] for i in range(num_inputs)]

    # Build reverse mapping: new position -> old position
    # For each new position i (which corresponds to sorted_originals[i]),
    # find where that original name was in the original inputs list.
    old_to_new_pos = {}
    for new_pos, orig_name in enumerate(sorted_originals):
        old_pos = inputs.index(orig_name)
        old_to_new_pos[new_pos] = old_pos

    # Remap truth table keys
    normalized_truth_table = {}
    for old_key, val in truth_table.items():
        new_key = tuple(old_key[old_to_new_pos[new_pos]] for new_pos in range(num_inputs))
        normalized_truth_table[new_key] = val

    return normalized_inputs, normalized_truth_table


def make_common_format(
    inputs: List[str],
    output: str,
    truth_table: Dict[Tuple[int, ...], int],
    source: str = 'unknown',
    normalize: bool = True
) -> dict:
    """Create a common-format boolean function representation.

    Parameters
    ----------
    inputs : list of str
        Ordered list of input variable names (e.g. ['x0', 'x1', 'x2']).
    output : str
        Name of the output variable (e.g. 'f').
    truth_table : dict
        Mapping from input tuple to output value. Must be complete:
        all 2^n input combinations must be present.
    source : str
        Provenance: 'csv', 'netlist', or 'expression'.
    normalize : bool
        If True (default), normalize input variable names to A-Z with
        alphabetical ordering.

    Returns
    -------
    dict
        Common-format representation.
    """
    num_inputs = len(inputs)

    # Validate truth table completeness
    expected_rows = 2 ** num_inputs
    if len(truth_table) != expected_rows:
        raise ValueError(
            f"Truth table has {len(truth_table)} rows, expected {expected_rows} "
            f"for {num_inputs} inputs"
        )

    # Validate all keys are tuples of 0/1 with correct length
    for key in truth_table:
        if len(key) != num_inputs:
            raise ValueError(
                f"Truth table key {key} has length {len(key)}, expected {num_inputs}"
            )
        for val in key:
            if val not in (0, 1):
                raise ValueError(
                    f"Truth table key {key} contains non-binary value {val}"
                )

    # Validate output values
    for key, val in truth_table.items():
        if val not in (0, 1):
            raise ValueError(
                f"Truth table output for {key} is {val}, must be 0 or 1"
            )

    # Normalize variable names to A-Z with alphabetical ordering
    if normalize:
        inputs, truth_table = normalize_variables(inputs, truth_table)
        num_inputs = len(inputs)

    return {
        'inputs': list(inputs),
        'output': output,
        'truth_table': dict(truth_table),
        'num_inputs': num_inputs,
        'source': source,
    }


def format_from_csv(
    csv_path: str,
    input_cols: List[str] = None,
    output_col: str = 'f'
) -> dict:
    """Parse a truth-table CSV file into common format.

    Expected CSV header: x0,x1,x2,...,f  (input columns then output column)
    Comment lines starting with '#' are ignored.

    Parameters
    ----------
    csv_path : str
        Path to the CSV file.
    input_cols : list of str, optional
        Names of input columns. If None, all columns except 'output_col' are
        treated as inputs (in header order).
    output_col : str
        Name of the output column.

    Returns
    -------
    dict
        Common-format representation.
    """
    import csv

    # Read file, skipping comment lines
    with open(csv_path, 'r', newline='') as f:
        lines = [line for line in f if not line.lstrip().startswith('#')]

    reader = csv.DictReader(lines)
    header = reader.fieldnames

    if header is None:
        raise ValueError(f"CSV file is empty or has no header: {csv_path}")

    if output_col not in header:
        raise ValueError(
            f"Output column '{output_col}' not found in CSV header: {header}"
        )

    if input_cols is None:
        input_cols = [c for c in header if c != output_col]

    # Validate all input columns exist
    for col in input_cols:
        if col not in header:
            raise ValueError(
                f"Input column '{col}' not found in CSV header: {header}"
            )

    rows = list(reader)

    # Build truth table
    truth_table = {}
    for row in rows:
        key = tuple(int(row[col]) for col in input_cols)
        val = int(row[output_col])
        truth_table[key] = val

    return make_common_format(
        inputs=input_cols,
        output=output_col,
        truth_table=truth_table,
        source='csv',
    )


def format_from_expression(
    expr_str: str,
    variables: List[str] = None,
    output: str = 'f'
) -> dict:
    """Parse a boolean expression string into common format.

    Uses sympy to parse and evaluate the expression for all input combinations.

    Parameters
    ----------
    expr_str : str
        Boolean expression (e.g. 'A & B | ~C', 'A AND B OR NOT C',
        'A.B + A.!B').
    variables : list of str, optional
        Variable names. If None, single uppercase letters are auto-detected.
    output : str
        Output variable name.

    Returns
    -------
    dict
        Common-format representation.
    """
    import re
    from sympy import parse_expr, Symbol, And, Or, Not

    s = expr_str.strip()

    # Strip optional 'f = ' prefix
    s = re.sub(r'^[fF]\s*=\s*', '', s)

    # EE notation: ! before variable or (
    s = s.replace('!(', '~(')
    s = re.sub(r'!(\w)', r'~\1', s)

    # EE notation: . between word characters -> &
    s = re.sub(r'(\w)\.(~?\w)', r'\1&\2', s)

    # EE notation: + -> |
    s = s.replace('+', '|')

    # Word operators
    s = re.sub(r'\bAND\b', '&', s, flags=re.IGNORECASE)
    s = re.sub(r'\bOR\b', '|', s, flags=re.IGNORECASE)
    s = re.sub(r'\bNOT\b', '~', s, flags=re.IGNORECASE)

    # Note: ^ is kept as Python's bitwise XOR operator, which works correctly
    # for 0/1 integer values (same as logical XOR for single bits)

    expr = parse_expr(s)

    # Extract variables
    if variables is None:
        vars_ = sorted(expr.atoms(Symbol), key=lambda sym: str(sym))
        variables = [str(v) for v in vars_]
    else:
        variables = list(variables)

    num_inputs = len(variables)

    # Build truth table by evaluating for all 2^n combinations
    import itertools

    truth_table = {}
    for bits in itertools.product([0, 1], repeat=num_inputs):
        assignment = dict(zip(variables, bits))
        # Substitute values into expression
        eval_expr_str = s
        for var, val in assignment.items():
            eval_expr_str = re.sub(
                r'\b' + var + r'\b',
                str(val),
                eval_expr_str
            )
        # Replace operators for Python eval
        eval_expr_str = eval_expr_str.replace('&', ' and ').replace('|', ' or ').replace('~', ' not ')
        # Note: ^ is kept as Python's bitwise XOR (works for 0/1 values)
        result = int(eval(eval_expr_str))
        truth_table[bits] = result

    return make_common_format(
        inputs=variables,
        output=output,
        truth_table=truth_table,
        source='expression',
    )


def format_from_netlist(
    netlist_path: str
) -> dict:
    """Parse a SPICE-style netlist into common format.

    The netlist is simulated for all 2^n input combinations to build the
    truth table. Only combinational gates are supported (no DFF).

    Expected netlist format:
        INPUTS x[0] x[1] ...
        OUTPUTS f
        AND x[0] x[1] n1
        OR n1 x[2] f

    Parameters
    ----------
    netlist_path : str
        Path to the netlist file.

    Returns
    -------
    dict
        Common-format representation.
    """
    import re
    import itertools

    with open(netlist_path, 'r') as f:
        lines = [line.strip() for line in f if line.strip()]

    if len(lines) < 2:
        raise ValueError("Netlist must contain at least INPUTS and OUTPUTS lines")

    # Parse INPUTS line
    input_line = lines[0]
    if not input_line.upper().startswith('INPUTS'):
        raise ValueError(f"First line must be INPUTS, got: {input_line}")
    input_nodes = input_line.split()[1:]

    # Parse OUTPUTS line
    output_line = lines[1]
    if not output_line.upper().startswith('OUTPUTS'):
        raise ValueError(f"Second line must be OUTPUTS, got: {output_line}")
    output_nodes = output_line.split()[1:]

    if len(output_nodes) != 1:
        raise ValueError(
            f"Only single-output netlists supported, got {len(output_nodes)} outputs"
        )
    output_node = output_nodes[0]

    # Parse gate lines
    gates = []
    for line in lines[2:]:
        parts = line.split()
        gate_type = parts[0].upper()
        gate_inputs = parts[1:-1]
        gate_output = parts[-1]
        gates.append((gate_type, gate_inputs, gate_output))

    # Gate implementations
    def not_gate(a):
        return 1 - a if a in (0, 1) else None

    def buffer(a):
        return a

    def and_gate(a, b):
        if a in (0, 1) and b in (0, 1):
            return a & b
        return None

    def or_gate(a, b):
        if a in (0, 1) and b in (0, 1):
            return a | b
        return None

    def nand_gate(a, b):
        if a in (0, 1) and b in (0, 1):
            return 1 - (a & b)
        return None

    def nor_gate(a, b):
        if a in (0, 1) and b in (0, 1):
            return 1 - (a | b)
        return None

    def xor_gate(a, b):
        if a in (0, 1) and b in (0, 1):
            return a ^ b
        return None

    def xnor_gate(a, b):
        if a in (0, 1) and b in (0, 1):
            return 1 - (a ^ b)
        return None

    def mux_gate(a, b, s):
        if a in (0, 1) and b in (0, 1) and s in (0, 1):
            return b if s else a
        return None

    gate_funcs = {
        'NOT': not_gate,
        'BUFF': buffer,
        'AND': and_gate,
        'OR': or_gate,
        'NAND': nand_gate,
        'NOR': nor_gate,
        'XOR': xor_gate,
        'XNOR': xnor_gate,
        'MUX2X1': mux_gate,
    }

    num_inputs = len(input_nodes)
    truth_table = {}

    for bits in itertools.product([0, 1], repeat=num_inputs):
        # Map input nodes to values
        node_values = dict(zip(input_nodes, bits))

        # Evaluate gates in order
        for gate_type, gate_inputs, gate_output in gates:
            if gate_type not in gate_funcs:
                raise ValueError(f"Unsupported gate type: {gate_type}")

            inp_vals = [node_values.get(inp) for inp in gate_inputs]
            if any(v is None for v in inp_vals):
                node_values[gate_output] = None
                continue

            result = gate_funcs[gate_type](*inp_vals)
            node_values[gate_output] = result

        truth_table[bits] = node_values.get(output_node)

    # Check for None values (unresolved)
    for key, val in truth_table.items():
        if val is None:
            raise ValueError(
                f"Netlist could not resolve output for input {key}"
            )

    return make_common_format(
        inputs=input_nodes,
        output=output_node,
        truth_table={k: int(v) for k, v in truth_table.items()},
        source='netlist',
    )


def format_truth_tables_equal(
    fmt1: dict,
    fmt2: dict
) -> bool:
    """Check if two common-format representations are functionally equivalent.

    Compares input variable sets (as sets) and truth table values.
    """
    if set(fmt1['inputs']) != set(fmt2['inputs']):
        return False

    # Reorder fmt2's truth table to match fmt1's input order
    fmt1_inputs = fmt1['inputs']
    fmt2_inputs = fmt2['inputs']
    input_map = [fmt2_inputs.index(inp) for inp in fmt1_inputs]

    for key1, val1 in fmt1['truth_table'].items():
        # Reorder key2 to match fmt1's input order
        key2 = tuple(fmt1_inputs.index(inp) for inp in fmt2_inputs)
        # Actually we need to map fmt1's key to fmt2's ordering
        # key1 is in fmt1_inputs order, we need to find corresponding key in fmt2
        key2 = tuple(key1[input_map.index(i)] for i in range(len(fmt1_inputs)))
        # Hmm, let me think again...
        # key1 is tuple of values in fmt1_inputs order
        # We need to find the equivalent key in fmt2_inputs order
        # For each position i in fmt2_inputs, find which position in fmt1_inputs it corresponds to
        key2_list = []
        for inp in fmt2_inputs:
            pos_in_fmt1 = fmt1_inputs.index(inp)
            key2_list.append(key1[pos_in_fmt1])
        key2 = tuple(key2_list)

        if key2 not in fmt2['truth_table']:
            return False
        if fmt2['truth_table'][key2] != val1:
            return False

    return True


if __name__ == '__main__':
    # Quick self-test
    fmt = make_common_format(
        inputs=['a', 'b'],
        output='f',
        truth_table={(0, 0): 0, (0, 1): 1, (1, 0): 1, (1, 1): 0},
        source='test'
    )
    print("Common format test:")
    print(f"  inputs: {fmt['inputs']}")
    print(f"  output: {fmt['output']}")
    print(f"  truth_table: {fmt['truth_table']}")
    print(f"  source: {fmt['source']}")
    print("OK")
