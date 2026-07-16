# 16-Bit CPU Simulator

A 16-bit CPU simulator written from scratch in pure Python. It models the core of a simple processor — an ALU, a register file, main memory, a stack, and a status register — and executes assembly-style programs through a full fetch–decode–execute cycle. No external dependencies; runs anywhere Python runs.

## Features

- **Complete instruction set (~29 instructions)** spanning data movement, unsigned and signed arithmetic, bitwise logic, shifts, comparisons, control flow, and subroutines.
- **Full CPU state**: four general-purpose registers (A, B, C, D), a program counter (PC), a stack pointer (SP), 64 KB of addressable RAM, and a separate ROM holding the loaded program.
- **Five-flag status register**: Zero (Z), Carry (C), Overflow (V), Negative (N), and a sticky Error (E) flag that stays set until the CPU is reset.
- **Signed and unsigned arithmetic** using two's-complement representation, with correct carry and overflow detection — including the `-32768 / -1` signed-division overflow edge case that cannot be represented in 16 bits.
- **Hardware-style stack** with `PUSH`/`POP` and stack overflow/underflow detection, used to implement `CALL`/`RET` subroutines.
- **Direct and register-indirect addressing** — load and store to a literal RAM address, or to an address held in a register (pointer), enabling array traversal.
- **Per-instruction cycle counting** (e.g. multiply costs 3 cycles, divide 4), with a running total reported at the end of each run.
- **Interactive interface** to write a custom program, run a built-in example, or view the full instruction set, with live register and flag output printed after every instruction.

## Getting started

Requires Python 3.6+.

```bash
python 16-Bit_CPU_v8.py
```

You'll get a menu:

```
===== 16-BIT CPU SIMULATOR =====
1. Write Custom Program
2. Run Example Program
3. View Instructions
4. Exit
```

Choose **1** to type instructions one per line, then enter `RUN` to execute (or `CANCEL` to go back). Choose **2** to run a bundled demo program, or **3** to print the full instruction set with addressing examples.

## Instruction set

| Category | Instructions |
|---|---|
| Data movement | `LOAD`, `LOADM`, `STOREM`, `PUSH`, `POP` |
| Unsigned arithmetic | `ADD`, `SUB`, `MUL`, `DIV`, `MOD` |
| Signed arithmetic | `SADD`, `SSUB`, `SMUL`, `SDIV` |
| Bitwise logic | `AND`, `OR`, `XOR`, `NOT` |
| Shifts | `SHL`, `SHR`, `SAR` |
| Comparison & control flow | `CMP`, `JMP`, `JZ`, `JNZ`, `CALL`, `RET` |
| System | `NOP`, `HALT` |

Programs support comments (everything after `;` on a line is ignored) and are case-insensitive.

## Example

```asm
LOAD A 10        ; A = 10
LOAD B 3         ; B = 3
CALL 8           ; call subroutine at ROM index 8
STOREM A 100     ; store A into RAM[100]
LOAD C -5        ; C = -5 (stored as two's-complement)
SADD C 2         ; signed add: C = -3
AND C 255        ; mask low byte
HALT
MUL A B          ; subroutine: A = A * B
RET
```

### Addressing

```asm
; Direct — literal address
STOREM A 200     ; RAM[200] = A
LOADM  B 200     ; B = RAM[200]

; Indirect — address held in a register (pointer)
LOAD   B 300     ; B = 300 (base address)
LOADM  A B       ; A = RAM[300]  (array[0])
ADD    B 1       ; advance pointer
LOADM  A B       ; A = RAM[301]  (array[1])
```

## Design notes

- **`ALU`** is a stateless unit: its `evaluate(op, val1, val2)` method takes an operation and operands and returns a result plus a fresh flag dictionary, keeping arithmetic logic isolated from CPU state.
- **`CPU16`** holds all machine state and implements `step()` (execute one instruction), `run()` (execute to completion), and the stack, register, and flag helpers.
- The Error flag is intentionally **sticky** — a divide-by-zero or invalid operation sets it, and only `reset()` clears it, mirroring how a real fault condition persists.

## Possible extensions

- Assemble labels instead of raw ROM indices for jump/call targets.
- Add a simple pipeline model to explore hazards and stalls.
- Support memory-mapped I/O or a larger register set.

---

Built as a Computer Architecture course project.
