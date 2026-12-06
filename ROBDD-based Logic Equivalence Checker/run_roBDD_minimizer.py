"""
Interactive TUI for the ROBDD-based Logic Equivalence Checker.

Uses prompt_toolkit for interactive menus and rich for colored output.

Usage:
    python run_roBDD_minimizer.py          (interactive TUI)

The TUI guides the user through:
1. Selecting input format for circuit 1 (CSV truth table, boolean expression, or netlist)
2. Selecting input format for circuit 2
3. Running ESPRESSO-based ROBDD minimization on both circuits
4. Checking logical equivalence between the two circuits
5. If not equivalent, finding a counterexample input where they differ
"""

import sys
import os
from pathlib import Path

from prompt_toolkit import prompt
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

import pandas as pd

# Add project root to path
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from parser.common_format import (
    format_from_csv,
    format_from_expression,
    format_from_netlist,
)
from bdd.bdd_core import (
    build_roBDD,
    equivalent,
    bdd_equivalence_check,
    count_nodes,
    evaluate_bdd,
)

console = Console()


def get_input(prompt_text):
    """Read user input using prompt_toolkit in TTY mode, input() otherwise."""
    if sys.stdin.isatty():
        return prompt(prompt_text)
    else:
        return input(prompt_text)


def get_selection(title, items):
    """Display a numbered selection menu using prompt_toolkit, with input() fallback."""
    if not items:
        return None
    console.print(f"\n[bold blue]{title}:[/bold blue]")
    for i, item in enumerate(items):
        console.print(f"  {i}: {item}")

    choice = get_input("Enter the number: ")
    try:
        return items[int(choice)]
    except (ValueError, IndexError):
        console.print("[red]Invalid choice[/red]")
        return None


BUILTIN_EXAMPLES = [
    ("expr1_andb_notc", "f = A & B | ~C"),
    ("expr2_xor", "f = A ^ B ^ C"),
    ("expr3_majority", "f = A & B | B & C | A & C"),
]


def parse_expression_from_file(filepath):
    """Read an expression from a .expr file."""
    with open(filepath, 'r') as f:
        return f.read().strip()


def load_circuit_from_input():
    """Interactively select and parse a circuit from user input."""
    console.print("\n[bold blue]Select Input Format:[/bold blue]")
    console.print("  0: Truth Table CSV File")
    console.print("  1: Boolean Expression String")
    console.print("  2: SPICE-style Netlist File")
    console.print("  3: Built-in Example")
    choice = get_input("Enter the number: ").strip()

    fmt = None
    input_desc = ""

    if choice == '0':
        csv_files = sorted(Path('.').glob('*.csv')) + sorted(Path('examples').glob('*.csv'))
        if not csv_files:
            console.print("[red]No CSV files found[/red]")
            return None, None
        csv_path = get_selection("Select a truth table CSV file", csv_files)
        if not csv_path:
            return None, None
        try:
            fmt = format_from_csv(str(csv_path))
            input_desc = f"CSV: {csv_path}"
        except Exception as e:
            console.print(f"[red]Error loading CSV: {e}[/red]")
            return None, None

    elif choice == '1':
        console.print("\n[bold blue]Boolean Expression Input[/bold blue]")
        console.print("Accepted formats:")
        console.print("  Symbolic:  A & B | ~C")
        console.print("  Word ops:  A AND B OR NOT C")
        console.print("  EE notation: A.B + A.!B")
        console.print("  Variables: single letters A-Z")
        expr_str = get_input("Enter boolean expression: ").strip()
        if not expr_str:
            console.print("[red]No expression entered[/red]")
            return None, None
        try:
            fmt = format_from_expression(expr_str)
            input_desc = f"Expression: {expr_str}"
        except Exception as e:
            console.print(f"[red]Error parsing expression: {e}[/red]")
            return None, None

    elif choice == '2':
        netlist_files = sorted(Path('.').glob('*.netlist')) + sorted(Path('examples').glob('*.netlist'))
        if not netlist_files:
            console.print("[red]No netlist files found[/red]")
            return None, None
        netlist_path = get_selection("Select a netlist file", netlist_files)
        if not netlist_path:
            return None, None
        try:
            fmt = format_from_netlist(str(netlist_path))
            input_desc = f"Netlist: {netlist_path}"
        except Exception as e:
            console.print(f"[red]Error parsing netlist: {e}[/red]")
            return None, None

    elif choice == '3':
        names = [f"{name} ({desc})" for name, desc in BUILTIN_EXAMPLES]
        selected = get_selection("Select a built-in example", names)
        if not selected:
            return None, None
        idx = names.index(selected)
        name, desc = BUILTIN_EXAMPLES[idx]

        # Try CSV first, then expression, then netlist
        for ext in ['.csv', '.expr', '.netlist']:
            path = os.path.join('examples', f"{name}{ext}")
            if os.path.exists(path):
                try:
                    if ext == '.csv':
                        fmt = format_from_csv(path)
                        input_desc = f"CSV: {name}{ext}"
                    elif ext == '.expr':
                        fmt = format_from_expression(open(path).read().strip())
                        input_desc = f"Expression: {name}{ext}"
                    elif ext == '.netlist':
                        fmt = format_from_netlist(path)
                        input_desc = f"Netlist: {name}{ext}"
                    break
                except Exception as e:
                    console.print(f"[red]Error loading {name}{ext}: {e}[/red]")
                    return None, None
        else:
            console.print("[red]No example file found[/red]")
            return None, None

    else:
        console.print("[red]Invalid selection[/red]")
        return None, None

    # Show input summary
    console.print(f"\n[bold]Input Summary:[/bold]")
    console.print(f"  Source: {input_desc}")
    console.print(f"  Variables: {fmt['inputs']}")
    console.print(f"  Output: {fmt['output']}")
    console.print(f"  Num inputs: {fmt['num_inputs']}")
    console.print(f"  Truth table rows: {len(fmt['truth_table'])}")

    return fmt, input_desc


def find_counterexample(fmt1, fmt2):
    """Find an input assignment where the two functions differ."""
    # Get variables from fmt1 (they should match fmt2 after normalization)
    inputs = fmt1['inputs']
    tt1 = fmt1['truth_table']
    tt2 = fmt2['truth_table']

    # Build ROBDDs for evaluation
    from bdd.bdd_core import build_roBDD, evaluate_bdd

    root1 = build_roBDD(fmt1)
    root2 = build_roBDD(fmt2)

    import itertools
    for bits in itertools.product([0, 1], repeat=len(inputs)):
        assignment = dict(zip(inputs, bits))
        val1 = evaluate_bdd(root1, assignment, inputs)
        val2 = evaluate_bdd(root2, assignment, inputs)
        if val1 != val2:
            return assignment, val1, val2

    return None, None, None  # Should not happen if circuits differ


def run_interactive_minimizer():
    console.print(Panel.fit(
        "[bold cyan]ESPRESSO ROBDD-based Logic Equivalence Checker[/bold cyan]",
        border_style="cyan"
    ))
    console.print()
    console.print("[bold]This tool checks if two boolean functions are logically equivalent.[/bold]")
    console.print("[bold]It reads both circuits, builds ROBDDs, and compares them.[/bold]")
    console.print()

    # --- Step 1: Circuit 1 ---
    console.print("[bold blue]Step 1: Circuit 1 Input[/bold blue]")
    fmt1, desc1 = load_circuit_from_input()
    if fmt1 is None:
        return

    # --- Step 2: Circuit 2 ---
    console.print("\n[bold blue]Step 2: Circuit 2 Input[/bold blue]")
    fmt2, desc2 = load_circuit_from_input()
    if fmt2 is None:
        return

    # Check same number of inputs
    if fmt1['num_inputs'] != fmt2['num_inputs']:
        console.print(f"\n[red]Error: Different number of input variables![/red]")
        console.print(f"  Circuit 1: {fmt1['num_inputs']} inputs ({fmt1['inputs']})")
        console.print(f"  Circuit 2: {fmt2['num_inputs']} inputs ({fmt2['inputs']})")
        console.print("[red]Circuits with different numbers of inputs cannot be equivalent.[/red]")
        return

    # --- Step 3: Run minimization ---
    console.print("\n[bold]Building ROBDDs and checking equivalence...[/bold]")
    try:
        result = bdd_equivalence_check(fmt1, fmt2)
    except Exception as e:
        console.print(f"[red]Error during minimization: {e}[/red]")
        return

    # --- Step 4: Display Results ---
    table = Table(title="Logic Equivalence Check Result")
    table.add_column("Property", style="bold cyan")
    table.add_column("Value", style="green")

    table.add_row("Circuit 1", desc1)
    table.add_row("Circuit 2", desc2)
    table.add_row("Variables", ", ".join(fmt1['inputs']))
    table.add_row("Num Variables", str(fmt1['num_inputs']))
    table.add_row("ROBDD Nodes (Circuit 1)", str(result['nodes1']))
    table.add_row("ROBDD Nodes (Circuit 2)", str(result['nodes2']))
    table.add_row("Equivalent", "YES" if result['equivalent'] else "NO",
                  style="green" if result['equivalent'] else "red")
    console.print(table)

    # --- Step 5: Counterexample if not equivalent ---
    if not result['equivalent']:
        console.print("\n[bold red]The circuits are NOT functionally equivalent.[/bold red]")
        console.print("\n[bold]Finding a counterexample...[/bold]")
        assignment, val1, val2 = find_counterexample(fmt1, fmt2)
        if assignment is not None:
            console.print("\n[bold red]Counterexample found:[/bold red]")
            counter_table = Table(title="Counterexample Input Assignment")
            counter_table.add_column("Variable", style="bold cyan")
            counter_table.add_column("Value", style="yellow")
            counter_table.add_column("Circuit 1 Output", style="green")
            counter_table.add_column("Circuit 2 Output", style="red")
            for var in fmt1['inputs']:
                counter_table.add_row(
                    var,
                    str(assignment[var]),
                    str(val1),
                    str(val2)
                )
            console.print(counter_table)
            console.print()
            console.print(f"[bold red]With this input assignment:[/bold red]")
            console.print(f"  Circuit 1 output: {val1}")
            console.print(f"  Circuit 2 output: {val2}")
            console.print("[bold red]The circuits produce different outputs -> NOT equivalent.[/bold red]")
    else:
        console.print("\n[bold green]The circuits ARE functionally equivalent.[/bold green]")
        console.print("[bold green]Both circuits produce identical outputs for all input combinations.[/bold green]")

    console.print("\n[green]Done![/green]")


if __name__ == '__main__':
    run_interactive_minimizer()
