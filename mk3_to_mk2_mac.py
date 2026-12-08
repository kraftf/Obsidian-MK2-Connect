"""MK2 in the MK3 slot (Intel Macs only): Maschine 3 connects the MK2 where it would connect an MK3.
The Jam is left untouched. Variant of patch_mk2_mac.py (nexushouser92/Obsidian-MK2-Connect, MIT).

Only a COPY is modified; the installed application or plugin is only read.

    python3 mk3_to_mk2_mac.py check      analyze the installed app, change nothing
    python3 mk3_to_mk2_mac.py copy       make the patched copy of the app in ~/Applications
    python3 mk3_to_mk2_mac.py copy SOURCE DEST
                                         the same for another bundle (VST3 / AU), see MK3-SLOT.md
"""
import os
import re
import shutil
import subprocess
import sys

import patch_mk2_mac as up

SOURCE = "/Applications/Native Instruments/Maschine 3/Maschine 3.app"
COPY = os.path.expanduser("~/Applications/Maschine 3 MK2.app")
EXE = "Contents/MacOS/Maschine 3"
MK3_PID, MK2_PID = 0x1600, 0x1140

SYMBOLS = {
    "vt_mk2": up.SYMBOL_PATTERNS["vt_mk2"],
    "mk3_subscribe": rb"__ZN[^\0]*22ControllerSubscription[^\0]*11MaschineMK312Subscription[^\0]*17subscribeToDevice[^\0]*\0",
    "mk3_ctor": rb"__ZN[^\0]*22ControllerSubscription[^\0]*11MaschineMK312Subscription[^\0]*EC[12]ERN[^\0]*17HardwareInterfaceE\0",
}


def find_symbols(data, base, symtab):
    saved, up.SYMBOL_PATTERNS = up.SYMBOL_PATTERNS, SYMBOLS
    try:
        return up.find_symbols(data, base, symtab)
    finally:
        up.SYMBOL_PATTERNS = saved


def calls_to(tb, addr, target):
    return [m.start() for m in re.finditer(b"\xE8", tb)
            if addr + m.start() + 5 + int.from_bytes(tb[m.start() + 1:m.start() + 5], "little", signed=True) == target]


def mk2_offset(tb, addr, vtable):
    """Offset of the MK2 object, from the constructor code that stores its vtable pointer."""
    found = set()
    for m in up.LEA_RIP.finditer(tb):
        i = m.start()
        if addr + i + 7 + int.from_bytes(tb[i + 3:i + 7], "little", signed=True) != vtable + 16:
            continue
        reg = ((tb[i + 2] >> 3) & 7) | (8 if tb[i] == 0x4C else 0)
        st = tb[i + 7:i + 14]
        if (len(st) == 7 and st[0] in (0x48, 0x49, 0x4C, 0x4D) and st[1] == 0x89 and st[2] & 0xC0 == 0x80
                and st[2] & 7 != 4 and ((st[2] >> 3) & 7) | (8 if st[0] & 4 else 0) == reg):
            found.add(int.from_bytes(st[3:7], "little", signed=True))
    return up.single(found, "MK2 object offset")


def analyze(data):
    """Returns (state, patches) for the x86_64 slice; raises ValueError on anything unexpected."""
    slices = [s for s in up.macho_slices(data) if s[0] == up.CPU_X86_64]
    if len(slices) != 1:
        raise ValueError("no single x86_64 slice")
    base = slices[0][1]
    text, symtab = up.load_commands(data, base)
    if not text or not symtab:
        raise ValueError("no __text section or symbol table")
    syms = find_symbols(data, base, symtab)
    addr, size, off = text
    tb = bytes(data[base + off:base + off + size])
    mk2 = mk2_offset(tb, addr, syms["vt_mk2"])

    sites = [(m.start(), pid) for pid in (MK3_PID, MK2_PID)
             for m in re.finditer(re.escape(b"\xBE" + pid.to_bytes(4, "little") + up.X86_ARGS), tb)]
    # The upstream (Jam slot) patch would add a second MK2 block somewhere else.
    if len(sites) != 1:
        raise ValueError(f"MK3/MK2 PID block found {len(sites)} times, expected 1 (is the Jam patch applied?)")
    site, pid = sites[0]
    func = syms["mk3_subscribe"]
    if not 0 <= addr + site - func < up.FUNC_WINDOW:
        raise ValueError("the PID block is not inside the MK3 subscribeToDevice")

    calls = calls_to(tb, addr, func)
    if len(calls) != 1:
        raise ValueError(f"MK3 subscribeToDevice is called from {len(calls)} places, expected 1")
    lea = tb[calls[0] - 7:calls[0]]
    if lea[0] not in (0x48, 0x49) or lea[1] != 0x8D or lea[2] & 0xF8 != 0xB8 or lea[2] & 7 == 4:
        raise ValueError("the call is not preceded by lea disp32(%reg),%rdi")
    disp = int.from_bytes(lea[3:7], "little", signed=True)

    # The MK3 object offset, independently: lea disp32(%reg),%rXX shortly before the MK3 constructor call.
    ctor = calls_to(tb, addr, syms["mk3_ctor"])
    if len(ctor) != 1:
        raise ValueError(f"MK3 constructor is called from {len(ctor)} places, expected 1")
    window = tb[ctor[0] - 20:ctor[0]]
    offsets = {int.from_bytes(m.group(1), "little")
               for m in re.finditer(rb"[\x48\x4c]\x8d[\x83\x8b\x93\x9b\xab\xb3\xbb](.{4})", window, re.S)}
    mk3 = up.single(offsets, "MK3 object offset")

    if pid == MK3_PID and disp == mk3 and mk3 != mk2:
        state = "original"
    elif pid == MK2_PID and disp == mk2:
        state = "patched"
    else:
        raise ValueError(f"unexpected PID {pid:#x} / object offset {disp:#x}")

    def le(x):
        return x.to_bytes(4, "little")

    return state, [
        (base + off + calls[0] - 4, le(mk3), le(mk2), f"MK3 object {mk3:#x} -> MK2 object {mk2:#x}"),
        (base + off + site + 1, le(MK3_PID), le(MK2_PID), "MK3 PID 0x1600 -> MK2 PID 0x1140"),
    ]


def read(app):
    with open(os.path.join(app, EXE), "rb") as f:
        return analyze(f.read())


def make_copy(source=SOURCE, dest=COPY):
    state, patches = read(source)
    if state != "original":
        sys.exit(f"ABORTED: {source} is not original")
    if os.path.exists(dest):
        sys.exit(f"ABORTED: {dest} already exists; delete it first")
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    try:
        subprocess.run(["cp", "-Rpc", source, dest], check=True)
        up.apply_in_place(os.path.join(dest, EXE), patches, revert=False)
        subprocess.run(["codesign", "--force", "--sign", "-", "--preserve-metadata=entitlements", dest], check=True)
        if read(dest)[0] != "patched":
            raise ValueError("the copy did not pass the final check")
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    print(f"written {dest}")


def apple_silicon():
    # sysctl, not platform.machine(): that says x86_64 under Rosetta.
    return subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True).stdout.strip() == "1"


if __name__ == "__main__":
    if apple_silicon():
        sys.exit("ABORTED: Intel Macs only. Nothing was changed.")
    if sys.argv[1:] == ["check"]:
        state, patches = read(SOURCE)
        print(state)
        for off, orig, new, desc in patches:
            print(f"  {off:#x}: {orig.hex(' ')} -> {new.hex(' ')}  {desc}")
    elif sys.argv[1:2] == ["copy"] and len(sys.argv) in (2, 4):
        make_copy(*sys.argv[2:])
    else:
        sys.exit(__doc__)
