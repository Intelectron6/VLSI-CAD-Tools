# Architectural Plan: SAT-based LTL Property Checker

## Problem
Given a Finite State Machine (FSM) and a Linear Temporal Logic (LTL) property, determine whether the FSM satisfies the property. If not, provide a counterexample input sequence that demonstrates the violation. Support assume/assert/cover property classifications.

## Current State
The directory is empty — this is a new project to be built from scratch.

## Proposed Architecture

### 1. Unified Input Parsing Layer
Parse different input formats into a standardized internal representation:
- **Truth Table CSV:** Parse state transition/output tables (columns: x, PS, NS, z)
- **JSON FSM:** Parse JSON representation of states, inputs, transitions, outputs
- **Netlist (txt):** Extract state bits, next-state logic, and output logic from SPICE-style netlist

All inputs are normalized to a common internal representation:
- List of states
- List of input variables
- List of output variables
- Transition table: (present_state, input) → (next_state, output)
- Variable names normalized to A-Z alphabetically

### 2. LTL Expression Parser
Parse boolean temporal logic expressions into an internal representation:
- **Boolean operators:** AND, OR, NOT
- **Temporal operators:**
  - `X` (next): φ holds at the next time step
  - `F` (eventually): φ holds at some future time step
  - `G` (globally/always): φ holds at all future time steps
  - `U` (until): φ₁ U φ₂ means φ₁ holds until φ₂ becomes true
- **Property classification:** assume, assert, cover
  - **Assume:** Assumptions about the environment (restrict input space)
  - **Assert:** Properties that must hold (verification targets)
  - **Cover:** Properties that should be observed to occur at least once

### 3. Bounded Model Checking (BMC) Engine
Convert the LTL model checking problem into a SAT problem:
- **Unrolling:** Unroll the FSM transition relation for k time steps
- **State encoding:** Encode each state variable as a Boolean variable for each time step
- **Transition constraints:** For each time step, encode next-state logic as CNF clauses
- **Property encoding:** Convert the LTL property into constraints over time steps
- **Initial state constraint:** Constrain the initial state to the reset state

### 4. DPLL SAT Solver
Implement a DPLL (Davis-Putnam-Logemann-Loveland) SAT solver:
- **CNF input:** Conjunctive Normal Form formula
- **Unit propagation:** Iteratively assign forced literals
- **Pure literal elimination:** Remove satisfied clauses containing pure literals
- **Decision:** Choose an unassigned variable and assign a truth value
- **Backtracking:** On conflict, backtrack and try the opposite value
- **Conflict analysis:** (Optional) Learn clauses to avoid repeating conflicts

### 5. Counterexample Generator
When the SAT solver finds a satisfying assignment for "property violated":
- **Extract witness:** Read the variable assignments from the SAT model
- **Trace back:** Reconstruct the input sequence and state trajectory
- **Format output:** Display the counterexample as a sequence of (input, state, output) tuples

## Implementation Steps

1. **Parser:** Implement unified input parsing for CSV truth tables, JSON FSM, and SPICE netlists into a common internal representation
2. **LTL Parser:** Implement LTL expression parser supporting X, F, G, U operators with assume/assert/cover classification
3. **BMC Encoder:** Implement bounded model checking encoder: unroll FSM, encode transitions and properties as CNF
4. **DPLL SAT Solver:** Implement DPLL SAT solver with unit propagation, pure literal elimination, and backtracking
5. **Counterexample Generator:** Extract counterexample witness from SAT model
6. **Integration:** Link with the suite's netlist format and other tools
7. **TUI:** Interactive interface for selecting input files, properties, and viewing results

## Implementation Details

### BMC Encoding Details
For a property to hold at time step t:
- **Safety property** (¬f must never hold): Encode ¬f at each time step; SAT satisfiable means violation found
- **Liveness property** (f must eventually hold): For bounded checking, encode that f must hold within k steps

### Variable Assignment for BMC
For k time steps:
- Input variables: x[t] for t = 0..k-1
- State variables: s[t] for t = 0..k
- Output variables: z[t] for t = 0..k-1
- Property literals: p[t] for each property literal p at each time step

### Example: Checking `f = G(x → X y)` (whenever x is true, y must be true next cycle)
Unrolled for k steps:
- For each t = 0..k-1: (x[t] → y[t+1]) must hold
- SAT query: Is there an assignment where (x[t] ∧ ¬y[t+1]) is true for some t?
- If SAT: counterexample found at time t
- If UNSAT: property holds for all t = 0..k-1

## Implementation Roadmap

1. **Parser:** Implement unified input parsing for CSV truth tables, JSON FSM, and SPICE netlists
2. **LTL Parser:** Implement LTL expression parser supporting X, F, G, U operators with assume/assert/cover classification
3. **BMC Encoder:** Implement bounded model checking encoder: unroll FSM for k steps, encode transition and property constraints as CNF
4. **DPLL SAT Solver:** Implement DPLL SAT solver with unit propagation, pure literal elimination, decision heuristic, and backtracking
5. **Counterexample Generator:** Extract counterexample witness from SAT model (input sequence + state trajectory)
6. **Integration:** Link with the suite's netlist format and other tools
7. **TUI:** Interactive interface for selecting input files, properties, and viewing results

## Benefits
- **Formal verification:** Provides mathematical proof of property satisfaction (up to bound k)
- **Diagnostic:** Provides concrete counterexample input sequence when properties are violated
- **Modularity:** Reuses parsing infrastructure from FSM State Minimizer and Combinational Logic Minimizer
- **Educational:** Demonstrates SAT-based model checking, LTL semantics, and DPLL algorithm
- **Property classification:** Supports assume/assert/cover distinctions for design intent documentation
