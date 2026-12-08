"""Inspect existing PlatformIO outputs; never build or upload. Run with PlatformIO Python."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from elftools.elf.elffile import ELFFile


CONDITIONS = {"xiao_esp32c6": 0, "c6_budget_0": 0, "c6_budget_a": 6552,
              "c6_budget_b": 13104, "c6_budget_c": 25776}


def inspect(directory, expected, gdb):
    app = directory / "firmware.bin"
    binary = app.read_bytes()
    mapping = (directory / "firmware.map").read_text(errors="replace")
    with (directory / "firmware.elf").open("rb") as stream:
        elf = ELFFile(stream)
        sizes = {}
        for name in (".dram0.data", ".dram0.bss"):
            size = elf.get_section_by_name(name)["sh_size"]
            match = re.search(rf"^{re.escape(name)}\s+0x[\da-f]+\s+(0x[\da-f]+)", mapping, re.M)
            if not match or int(match[1], 16) != size:
                raise ValueError(f"{directory}: ELF/map differ: {name}")
            sizes[name] = size
        symbols = list(elf.get_section_by_name(".symtab").iter_symbols())
        reserves = [s for s in symbols if "functionChainReserve" in s.name]
        placement = None
        if len(reserves) != int(bool(expected)):
            raise ValueError(f"{directory}: wrong number of reservations")
        if expected:
            symbol = reserves[0]
            addr = symbol["st_value"]
            section = elf.get_section(symbol["st_shndx"]).name
            if (symbol["st_size"] != expected or section != ".dram0.bss" or addr % 4
                    or symbol.name not in mapping):
                raise ValueError(f"{directory}: incorrect placement of {symbol.name}")
            placement = {"address": hex(addr), "size": expected, "section": section}
        diag = directory.name != "xiao_esp32c6"
        if (b"C6 BUDGET bytes=" in binary) != diag or (b"BUDGET %s intLow=" in binary) != diag:
            raise ValueError(f"{directory}: wrong diagnostic strings")
        if not diag and any("savemem" in s.name for s in symbols):
            raise ValueError(f"{directory}: diagnostic symbols in normal build")
    types = ["Action", "Chain", "Config", "Engine", "Engine::Invocation", "InvocationFrames"]
    command = [gdb, "-nx", "--batch", str(directory / "firmware.elf"), "-ex", "set language c++",
               "-ex", "set max-value-size unlimited"]
    # Use the linked pool instance; nested private type-name lookup varies by GDB.
    for expr in ["Action", "Chain", "Config", "engine", "engine.jobs[0]", "InvocationFrames", "engine.jobs"]:
        command += ["-ex", f"p sizeof(chimera::{expr})"]
    text = subprocess.check_output(command, text=True)
    values = [int(n) for n in re.findall(r"^\$\d+ = (\d+)$", text, re.M)]
    if values != [352, 5636, 82652, 9548, 296, 282, 9472]:
        raise ValueError(f"{directory}: unexpected layout: {text}")
    return {**sizes, "static": sum(sizes.values()), "reservation": placement,
            "layout": dict(zip(types + ["jobs"], values)), "appSHA256": hashlib.sha256(binary).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=Path(".pio/build"))
    parser.add_argument("--gdb", default=str(Path.home() /
                        ".platformio/packages/tool-riscv32-esp-elf-gdb/bin/riscv32-esp-elf-gdb.exe"))
    args = parser.parse_args()
    rows = {name: inspect(args.build / name, size, args.gdb) for name, size in CONDITIONS.items()}
    for row in rows.values():
        row["deltaFromDiagnosticZero"] = row["static"] - rows["c6_budget_0"]["static"]
    print(json.dumps(rows, indent=2))
