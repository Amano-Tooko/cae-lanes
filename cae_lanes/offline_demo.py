# -*- coding: utf-8 -*-
"""cae-lanes offline demo — runs with no COMSOL / Abaqus / Creo installed.

Usage:
    cae-lanes-demo
    python -m cae_lanes.offline_demo
"""
import sys


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    from .comsol import k_comsol, health_check, eig_freq_q
    from .mcp_server import TOOLS, SERVER_INFO

    print("cae-lanes offline demo (no COMSOL / Abaqus / Creo needed)")
    print("server: %s %s | MCP tools: %d" % (SERVER_INFO["name"], SERVER_INFO["version"], len(TOOLS)))
    print()

    print("1) COMSOL-consistent wavenumber  k = 2*pi*f / (c0*(1+i*eta))")
    for f in (700, 900, 1200):
        print("   f=%4d Hz -> k = %s" % (f, k_comsol(f)))
    print()

    print("2) health_check: normal sweep -> PASS")
    print("   ", health_check(3, [700, 900, 1200],
                            S11_abs=[0.31, 0.38, 0.29],
                            A=[0.904, 0.856, 0.916]))
    print("3) health_check: pathological A == 1.0000 -> SUSPECT")
    print("   ", health_check(3, [700, 900, 1200], A=[0.904, 1.0, 0.916]))
    print()

    print("4) thermoacoustic eigenvalues -> (f_Hz, decay_1/s, Q)")
    import math
    for row in eig_freq_q([complex(-5.0, 2 * math.pi * 700),
                           complex(-3.0, 2 * math.pi * 900)]):
        print("   f=%.1f Hz  decay=%.1f 1/s  Q=%.0f" % row)
    print()

    print("5) MCP tools (%d):" % len(TOOLS))
    print("   " + ", ".join(t["name"] for t in TOOLS))
    print()
    print("This demo only exercises the pure-Python helpers. The solving lanes need the real")
    print("software: run `cae-lanes-doctor` to see what is missing on this machine.")


if __name__ == "__main__":
    main()
