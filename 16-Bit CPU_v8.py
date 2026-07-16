
class CPUException(Exception):
    pass


class ALU:
    @staticmethod
    def to_signed16(val):
        val &= 0xFFFF
        return val if val < 0x8000 else val - 0x10000

    @staticmethod
    def evaluate(op, val1, val2=0):
        val1 &= 0xFFFF
        val2 &= 0xFFFF

        flags = {
            "Z": 0,
            "C": 0,
            "V": 0,
            "N": 0,
            "E": 0
        }

        result = 0

        if op == "ADD":
            raw = val1 + val2
            result = raw & 0xFFFF
            flags["C"] = 1 if raw > 0xFFFF else 0

        elif op == "SUB":
            raw = val1 - val2
            result = raw & 0xFFFF
            flags["C"] = 1 if val1 < val2 else 0

        elif op == "MUL":
            raw = val1 * val2
            result = raw & 0xFFFF
            flags["C"] = 1 if raw > 0xFFFF else 0

        elif op == "DIV":
            if val2 == 0:
                flags["E"] = 1
                flags["Z"] = 1  # result is 0
                return 0, flags

            result = (val1 // val2) & 0xFFFF

        elif op == "MOD":
            if val2 == 0:
                flags["E"] = 1
                flags["Z"] = 1  # result is 0
                return 0, flags

            result = (val1 % val2) & 0xFFFF

        elif op == "SADD":
            s1 = ALU.to_signed16(val1)
            s2 = ALU.to_signed16(val2)

            raw = s1 + s2
            result = raw & 0xFFFF

            if raw > 32767 or raw < -32768:
                flags["V"] = 1

        elif op == "SSUB":
            s1 = ALU.to_signed16(val1)
            s2 = ALU.to_signed16(val2)

            raw = s1 - s2
            result = raw & 0xFFFF

            if raw > 32767 or raw < -32768:
                flags["V"] = 1

        elif op == "SMUL":
            s1 = ALU.to_signed16(val1)
            s2 = ALU.to_signed16(val2)

            raw = s1 * s2
            result = raw & 0xFFFF

            if raw > 32767 or raw < -32768:
                flags["V"] = 1

        elif op == "SDIV":
            s1 = ALU.to_signed16(val1)
            s2 = ALU.to_signed16(val2)

            if s2 == 0:
                flags["E"] = 1
                flags["Z"] = 1  # result is 0
                return 0, flags

            # 16-bit signed overflow case:
            # -32768 / -1 cannot be represented in signed 16-bit.
            if s1 == -32768 and s2 == -1:
                flags["V"] = 1
                result = 0x7FFF
                flags["Z"] = 0
                flags["N"] = 0
                return result, flags

            # Integer-only truncating division (toward zero)
            raw = abs(s1) // abs(s2)

            if (s1 < 0) ^ (s2 < 0):
                raw = -raw

            result = raw & 0xFFFF

        elif op == "AND":
            result = val1 & val2

        elif op == "OR":
            result = val1 | val2

        elif op == "XOR":
            result = val1 ^ val2

        elif op == "NOT":
            result = (~val1) & 0xFFFF

        elif op == "SHL":
            # val2 already masked to 0xFFFF at top; shifts >= 16 produce 0
            if val2 == 0:
                result = val1
            elif val2 < 16:
                result = (val1 << val2) & 0xFFFF
                flags["C"] = (val1 >> (16 - val2)) & 1   # last bit shifted out
            elif val2 == 16:
                result = 0
                flags["C"] = val1 & 1                     # bit 0 exits last
            else:
                result = 0
                flags["C"] = 0

        elif op == "SHR":
            if val2 == 0:
                result = val1
            elif val2 < 16:
                result = (val1 >> val2) & 0xFFFF
                flags["C"] = (val1 >> (val2 - 1)) & 1    # last bit shifted out
            elif val2 == 16:
                result = 0
                flags["C"] = (val1 >> 15) & 1            # bit 15 exits last
            else:
                result = 0
                flags["C"] = 0

        elif op == "SAR":
            signed = ALU.to_signed16(val1)
            if val2 == 0:
                result = val1
            elif val2 < 16:
                result = (signed >> val2) & 0xFFFF
                flags["C"] = (val1 >> (val2 - 1)) & 1    # last bit shifted out
            else:
                # Saturates to sign-extended value; carry = sign bit
                result = 0xFFFF if signed < 0 else 0
                flags["C"] = (val1 >> 15) & 1

        else:
            raise CPUException(f"Unknown ALU operation: {op}")

        flags["Z"] = 1 if result == 0 else 0
        flags["N"] = 1 if (result & 0x8000) else 0

        return result, flags


class CPU16:
    RAM_SIZE = 65536

    def __init__(self):
        self.reset()

    def reset(self):
        self.A = 0
        self.B = 0
        self.C = 0
        self.D = 0

        self.PC = 0
        self.SP = self.RAM_SIZE - 1

        self.FLAG_Z = 0
        self.FLAG_C = 0
        self.FLAG_V = 0
        self.FLAG_N = 0
        self.FLAG_E = 0

        self.RAM = [0] * self.RAM_SIZE
        self.ROM = []

        self.cycles = 0
        self.halted = False

    def get_reg(self, reg):
        regs = {
            "A": self.A,
            "B": self.B,
            "C": self.C,
            "D": self.D
        }

        if reg not in regs:
            raise CPUException(f"Invalid register: {reg}")

        return regs[reg]

    def set_reg(self, reg, value):
        value &= 0xFFFF

        if reg == "A":
            self.A = value
        elif reg == "B":
            self.B = value
        elif reg == "C":
            self.C = value
        elif reg == "D":
            self.D = value
        else:
            raise CPUException(f"Invalid register: {reg}")

    def update_flags(self, flags):
        self.FLAG_Z = flags["Z"]
        self.FLAG_C = flags["C"]
        self.FLAG_V = flags["V"]
        self.FLAG_N = flags["N"]
        if flags["E"]:          # Sticky: once set, only reset() can clear it
            self.FLAG_E = 1

    def parse_value(self, token):
        if token in ["A", "B", "C", "D"]:
            return self.get_reg(token)

        try:
            return int(token, 0)
        except ValueError:
            raise CPUException(f"Invalid numeric literal: {token}")

    def push(self, value):
        if self.SP < 0:
            raise CPUException("Stack overflow")

        self.RAM[self.SP] = value & 0xFFFF
        self.SP -= 1

    def pop(self):
        if self.SP >= self.RAM_SIZE - 1:
            raise CPUException("Stack underflow")

        self.SP += 1
        return self.RAM[self.SP]

    def validate_jump_target(self, target):
        if target < 0 or target >= len(self.ROM):
            raise CPUException("Jump target out of ROM bounds")

    def require_args(self, parts, expected, syntax):
        if len(parts) != expected:
            raise CPUException(f"Syntax: {syntax}")

    def step(self):
        if self.halted:
            return False

        if self.PC < 0 or self.PC >= len(self.ROM):
            print("\nEnd of program reached.")
            self.halted = True
            return False

        instruction = self.ROM[self.PC]
        print(f"\n[PC={self.PC}] {instruction}")

        parts = instruction.split()

        if not parts:
            self.PC += 1
            return True

        mnemonic = parts[0]
        advance_pc = True

        try:
            if mnemonic == "HALT":
                self.halted = True
                self.print_state()
                return False

            elif mnemonic == "NOP":
                self.cycles += 1

            elif mnemonic == "LOAD":
                self.require_args(parts, 3, "LOAD <REG> <VALUE>")

                reg = parts[1]
                value = self.parse_value(parts[2])

                self.set_reg(reg, value)
                self.cycles += 1

            elif mnemonic == "LOADM":
                self.require_args(parts, 3, "LOADM <REG> <ADDR>")

                reg = parts[1]
                addr = self.parse_value(parts[2]) & 0xFFFF

                self.set_reg(reg, self.RAM[addr])
                self.cycles += 2

            elif mnemonic == "STOREM":
                self.require_args(parts, 3, "STOREM <REG> <ADDR>")

                reg = parts[1]
                addr = self.parse_value(parts[2]) & 0xFFFF

                self.RAM[addr] = self.get_reg(reg)
                self.cycles += 2

            elif mnemonic == "PUSH":
                self.require_args(parts, 2, "PUSH <REG>")

                reg = parts[1]
                self.push(self.get_reg(reg))
                self.cycles += 2

            elif mnemonic == "POP":
                self.require_args(parts, 2, "POP <REG>")

                reg = parts[1]
                self.set_reg(reg, self.pop())
                self.cycles += 2

            elif mnemonic == "JMP":
                self.require_args(parts, 2, "JMP <ADDR>")

                target = self.parse_value(parts[1])
                self.validate_jump_target(target)

                self.PC = target
                advance_pc = False
                self.cycles += 1

            elif mnemonic == "JZ":
                self.require_args(parts, 2, "JZ <ADDR>")

                target = self.parse_value(parts[1])

                if self.FLAG_Z:
                    self.validate_jump_target(target)
                    self.PC = target
                    advance_pc = False

                self.cycles += 1

            elif mnemonic == "JNZ":
                self.require_args(parts, 2, "JNZ <ADDR>")

                target = self.parse_value(parts[1])

                if not self.FLAG_Z:
                    self.validate_jump_target(target)
                    self.PC = target
                    advance_pc = False

                self.cycles += 1

            elif mnemonic == "CALL":
                self.require_args(parts, 2, "CALL <ADDR>")

                target = self.parse_value(parts[1])
                self.validate_jump_target(target)

                self.push(self.PC + 1)
                self.PC = target
                advance_pc = False
                self.cycles += 3

            elif mnemonic == "RET":
                self.require_args(parts, 1, "RET")

                target = self.pop()
                self.validate_jump_target(target)

                self.PC = target
                advance_pc = False
                self.cycles += 3

            elif mnemonic == "CMP":
                self.require_args(parts, 3, "CMP <VAL/REG> <VAL/REG>")

                val1 = self.parse_value(parts[1])
                val2 = self.parse_value(parts[2])

                _, flags = ALU.evaluate("SUB", val1, val2)
                self.update_flags(flags)

                self.cycles += 1

            elif mnemonic in [
                "ADD", "SUB", "MUL", "DIV", "MOD",
                "SADD", "SSUB", "SMUL", "SDIV",
                "AND", "OR", "XOR",
                "NOT", "SHL", "SHR", "SAR"
            ]:
                if mnemonic == "NOT":
                    self.require_args(parts, 2, "NOT <REG>")
                else:
                    self.require_args(parts, 3, f"{mnemonic} <REG> <VAL/REG>")

                reg = parts[1]
                val1 = self.get_reg(reg)

                if mnemonic == "NOT":
                    val2 = 0
                else:
                    val2 = self.parse_value(parts[2])

                result, flags = ALU.evaluate(mnemonic, val1, val2)

                self.set_reg(reg, result)
                self.update_flags(flags)

                cycle_costs = {
                    "ADD": 1,
                    "SUB": 1,
                    "SADD": 1,
                    "SSUB": 1,
                    "AND": 1,
                    "OR": 1,
                    "XOR": 1,
                    "NOT": 1,
                    "SHL": 1,
                    "SHR": 1,
                    "SAR": 1,
                    "MUL": 3,
                    "SMUL": 3,
                    "DIV": 4,
                    "SDIV": 4,
                    "MOD": 4
                }

                self.cycles += cycle_costs[mnemonic]

            else:
                raise CPUException(f"Unknown instruction: {mnemonic}")

            if advance_pc:
                self.PC += 1

            self.print_state()
            return True

        except Exception as e:
            self.FLAG_E = 1
            self.halted = True
            print(f"CPU ERROR: {e}")
            return False

    def load_program(self, program):
        self.reset()

        cleaned_program = []

        for line in program:
            # Remove comments
            line = line.split(";")[0].strip()

            if line:
                cleaned_program.append(line.upper())

        self.ROM = cleaned_program

    def run(self):
        while self.step():
            pass

        print("\nProgram halted.")
        print(f"Total cycles: {self.cycles}")

    def print_state(self):
        print(
            f"REGS | "
            f"A:{self.A:5} "
            f"B:{self.B:5} "
            f"C:{self.C:5} "
            f"D:{self.D:5} "
            f"SP:{self.SP:5}"
        )

        print(
            f"FLAGS | "
            f"Z:{self.FLAG_Z} "
            f"C:{self.FLAG_C} "
            f"V:{self.FLAG_V} "
            f"N:{self.FLAG_N} "
            f"E:{self.FLAG_E}"
        )


def show_instructions():
    print("\n===== 16-BIT CPU INSTRUCTION SET =====")

    instructions = [
        ("LOAD <REG> <VAL>",          "Load immediate value into register"),
        ("LOADM <REG> <ADDR|REG>",    "Load from RAM at literal address, or at address held in register (indirect)"),
        ("STOREM <REG> <ADDR|REG>",   "Store register to RAM at literal address, or at address held in register (indirect)"),
        ("PUSH <REG>",                "Push register onto stack"),
        ("POP <REG>",                 "Pop stack into register"),
        ("ADD <REG> <VAL/REG>",       "Unsigned addition"),
        ("SUB <REG> <VAL/REG>",       "Unsigned subtraction"),
        ("MUL <REG> <VAL/REG>",       "Unsigned multiplication"),
        ("DIV <REG> <VAL/REG>",       "Unsigned division"),
        ("MOD <REG> <VAL/REG>",       "Unsigned modulo"),
        ("SADD <REG> <VAL/REG>",      "Signed addition"),
        ("SSUB <REG> <VAL/REG>",      "Signed subtraction"),
        ("SMUL <REG> <VAL/REG>",      "Signed multiplication"),
        ("SDIV <REG> <VAL/REG>",      "Signed division"),
        ("AND <REG> <VAL/REG>",       "Bitwise AND"),
        ("OR <REG> <VAL/REG>",        "Bitwise OR"),
        ("XOR <REG> <VAL/REG>",       "Bitwise XOR"),
        ("NOT <REG>",                 "Bitwise inversion"),
        ("SHL <REG> <N>",             "Logical left shift"),
        ("SHR <REG> <N>",             "Logical right shift"),
        ("SAR <REG> <N>",             "Arithmetic right shift"),
        ("CMP <VAL/REG> <VAL/REG>",   "Compare values and set flags"),
        ("JMP <ADDR>",                "Jump to instruction"),
        ("JZ <ADDR>",                 "Jump if zero flag set"),
        ("JNZ <ADDR>",                "Jump if zero flag not set"),
        ("CALL <ADDR>",               "Call subroutine"),
        ("RET",                       "Return from subroutine"),
        ("NOP",                       "No operation"),
        ("HALT",                      "Stop execution")
    ]

    for syntax, desc in instructions:
        print(f"{syntax:<35} -> {desc}")

    print("\n--- INDIRECT ADDRESSING EXAMPLES ---")
    print()
    print("  Direct (literal address):")
    print("    STOREM A 200        ; store A at RAM[200]")
    print("    LOADM  B 200        ; load RAM[200] into B")
    print()
    print("  Indirect (address in register):")
    print("    LOAD   B 200        ; B = 200  (pointer)")
    print("    STOREM A B          ; store A at RAM[B] = RAM[200]")
    print("    LOADM  C B          ; load RAM[B] = RAM[200] into C")
    print()
    print("  Walking an array (pointer increment):")
    print("    LOAD   B 300        ; B = base address of array")
    print("    LOADM  A B          ; A = array[0]")
    print("    ADD    B 1          ; B = 301")
    print("    LOADM  A B          ; A = array[1]")


def interactive_menu():
    while True:
        print("\n===== 16-BIT CPU SIMULATOR =====")
        print("1. Write Custom Program")
        print("2. Run Example Program")
        print("3. View Instructions")
        print("4. Exit")

        choice = input("Option: ").strip()

        if choice == "1":
            custom_program = []

            print("\nEnter instructions one per line.")
            print("Type RUN to execute the program.")
            print("Type CANCEL to return to menu.\n")

            while True:
                line = input(f"0x{len(custom_program):04X}: ").strip().upper()

                if line == "RUN":
                    break

                if line == "CANCEL":
                    custom_program = []
                    break

                if not line:
                    continue

                custom_program.append(line)

            if custom_program:
                cpu = CPU16()
                cpu.load_program(custom_program)
                cpu.run()

        elif choice == "2":
            program = [
                "LOAD A 10",
                "LOAD B 3",
                "CALL 8",
                "STOREM A 100",
                "LOAD C -5",
                "SADD C 2",
                "AND C 255",
                "HALT",
                "MUL A B",
                "RET"
            ]

            cpu = CPU16()
            cpu.load_program(program)
            cpu.run()

        elif choice == "3":
            show_instructions()

        elif choice == "4":
            print("Exiting 16-Bit CPU Simulator.")
            break

        else:
            print("Invalid option.")


if __name__ == "__main__":
    interactive_menu()
