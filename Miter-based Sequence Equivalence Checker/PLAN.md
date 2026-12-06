# Architectural Plan: Miter-based Sequence Equivalence Checker

## Problem
The current tool needs to compare two Finite State Machines (FSMs) for sequential equivalence - i.e., determine if two circuits produce identical output sequences for all possible input sequences. Each FSM may be specified in different formats (CSV truth table, JSON, or SPICE netlist).

## Proposed Architecture

### 1. Unified Input Parsing Layer
A modular parsing system that converts different FSM input formats into a standardized internal representation:
- **Truth Table CSV:** Parse state transition/output tables (columns: x, PS, NS, z)
- **JSON FSM:** Parse JSON representation of states, inputs, transitions, outputs
- **Netlist (txt):** Extract state bits, next-state logic, and output logic from SPICE-style netlist

All inputs are normalized to a common internal representation:
- List of states
- List of input variables
- List of output variables
- Transition table: (present_state, input) → (next_state, output)
- Variable names normalized to A-Z alphabetically

### 2. Miter Construction (Product FSM)
Construct a miter circuit from the two FSMs:
- **Product State Space:** Cartesian product of the two FSM state sets: S₁ × S₂
- **Next-State Logic:** For each product state (s₁, s₂) and input i:
  - s₁' = δ₁(s₁, i)
  - s₂' = δ₂(s₂, i)
  - Next product state = (s₁', s₂')
- **Output Miter Logic:** For each product state and input:
  - z₁ = λ₁(s₁, i)
  - z₂ = λ₂(s₂, i)
  - Miter output = z₁ XOR z₂ (1 = mismatch)

### 3. Equivalence Checker (BFS)
Explore the reachable state space of the product FSM starting from the initial state:
- **Start:** Initial state pair (s₁₀, s₂₀)
- **BFS:** For each reachable state pair, check if outputs match (miter output = 0)
- **Counterexample:** If any reachable state has miter output = 1, the circuits are NOT equivalent. The input sequence leading to that state is a counterexample.
- **Equivalence:** If all reachable state pairs have matching outputs (miter = 0), the circuits are equivalent.

## Implementation Steps

1. **Parser:** Implement unified input parsing for CSV truth tables, JSON FSM, and SPICE netlists into a common internal representation
2. **Miter Constructor:** Build the product FSM with XOR output miter logic from two input FSMs
3. **Equivalence Solver:** Implement BFS state-space traversal to check if any reachable state has mismatched outputs
4. **Counterexample Generator:** When mismatch found, backtrack BFS tree to produce the input sequence that causes divergence
5. **Integration:** Link with the suite's netlist format and other tools

## Benefits
- **Correct approach:** Sequential equivalence checking via product machine + BFS, not ESPRESSO on combinational logic
- **Diagnostic:** Provides counterexample input sequence when circuits are not equivalent
- **Modularity:** Reuses parsing infrastructure from other tools in the suite
- **Compatibility:** Input formats compatible with FSM State Minimizer and Combinational Logic Minimizer
