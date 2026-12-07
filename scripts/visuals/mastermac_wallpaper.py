"""Draw the mastermac's (#0) desktop wallpaper: the Mac mini cluster as a star.

One switch, so every node is one hop from the head: #0 in the middle, #1-#30 on a ring
around it. #29 and #30 are drawn hollow (out of use, no power cables). Catppuccin Mocha
colors, with peach as the accent (the OCS orange). 1920x1080, the room monitor's mode.

    python3 scripts/visuals/mastermac_wallpaper.py
    -> infra/macmini/ansible/files/desktop/ocs-cluster-wallpaper.svg

The playbook (tasks/desktop_look.yml) copies the SVG to #0; GNOME renders it with librsvg.
"""
import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "infra/macmini/ansible/files/desktop/ocs-cluster-wallpaper.svg"

W, H = 1920, 1080
CX, CY = 1310, 520          # ring centre, right of middle: windows usually sit left
R = 300                     # worker ring
NODES = 30                  # #1-#30
OUT_OF_USE = {29, 30}

# Catppuccin Mocha
CRUST, MANTLE, BASE = "#11111b", "#181825", "#1e1e2e"
SURFACE0, SURFACE1, OVERLAY0 = "#313244", "#45475a", "#6c7086"
TEXT, SUBTEXT0 = "#cdd6f4", "#a6adc8"
PEACH, LAVENDER, MAUVE = "#fab387", "#b4befe", "#cba6f7"


def pos(i: int, r: float) -> tuple[float, float]:
    """Node i (1-based) on a circle of radius r, starting at 12 o'clock, clockwise."""
    a = -math.pi / 2 + 2 * math.pi * (i - 1) / NODES
    return CX + r * math.cos(a), CY + r * math.sin(a)


def svg() -> str:
    p: list[str] = []
    add = p.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    add("<defs>")
    add(f'<radialGradient id="bg" cx="{CX / W:.3f}" cy="{CY / H:.3f}" r="0.75">'
        f'<stop offset="0" stop-color="{BASE}"/><stop offset="0.55" stop-color="{MANTLE}"/>'
        f'<stop offset="1" stop-color="{CRUST}"/></radialGradient>')
    add(f'<radialGradient id="glow"><stop offset="0" stop-color="{PEACH}" stop-opacity="0.55"/>'
        f'<stop offset="0.35" stop-color="{PEACH}" stop-opacity="0.16"/>'
        f'<stop offset="1" stop-color="{PEACH}" stop-opacity="0"/></radialGradient>')
    add(f'<radialGradient id="halo"><stop offset="0" stop-color="{MAUVE}" stop-opacity="0.10"/>'
        f'<stop offset="1" stop-color="{MAUVE}" stop-opacity="0"/></radialGradient>')
    # spokes fade from the head outwards
    add(f'<radialGradient id="spoke" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">'
        f'<stop offset="0" stop-color="{PEACH}" stop-opacity="0.55"/>'
        f'<stop offset="1" stop-color="{LAVENDER}" stop-opacity="0.10"/></radialGradient>')
    add(f'<pattern id="dots" width="32" height="32" patternUnits="userSpaceOnUse">'
        f'<circle cx="16" cy="16" r="1" fill="{SURFACE0}"/></pattern>')
    add("</defs>")

    add(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
    add(f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity="0.55"/>')
    add(f'<circle cx="{CX}" cy="{CY}" r="{R * 1.9:.0f}" fill="url(#halo)"/>')

    # guide rings
    add(f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="none" stroke="{SURFACE1}" stroke-width="1" opacity="0.7"/>')
    add(f'<circle cx="{CX}" cy="{CY}" r="{R + 70}" fill="none" stroke="{SURFACE0}" stroke-width="1" '
        f'stroke-dasharray="2 10" opacity="0.9"/>')
    add(f'<circle cx="{CX}" cy="{CY}" r="{R * 0.42:.0f}" fill="none" stroke="{SURFACE0}" stroke-width="1" opacity="0.8"/>')

    # spokes: head -> every node in use
    for i in range(1, NODES + 1):
        if i in OUT_OF_USE:
            continue
        x, y = pos(i, R - 12)
        add(f'<line x1="{CX}" y1="{CY}" x2="{x:.1f}" y2="{y:.1f}" stroke="url(#spoke)" stroke-width="1.2"/>')

    # worker nodes and their numbers
    for i in range(1, NODES + 1):
        x, y = pos(i, R)
        lx, ly = pos(i, R + 34)
        if i in OUT_OF_USE:
            add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{CRUST}" stroke="{OVERLAY0}" '
                f'stroke-width="1.5" stroke-dasharray="3 3"/>')
            col, op = OVERLAY0, 0.6
        else:
            add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{LAVENDER}" opacity="0.12"/>')
            add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6.5" fill="{LAVENDER}"/>')
            col, op = SUBTEXT0, 0.75
        add(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" font-family="JetBrains Mono" '
            f'font-size="12" fill="{col}" opacity="{op}">{i:02d}</text>')

    # the head
    add(f'<circle cx="{CX}" cy="{CY}" r="90" fill="url(#glow)"/>')
    add(f'<circle cx="{CX}" cy="{CY}" r="26" fill="{BASE}" stroke="{PEACH}" stroke-width="2.5"/>')
    add(f'<circle cx="{CX}" cy="{CY}" r="15" fill="{PEACH}"/>')
    add(f'<rect x="{CX - 48}" y="{CY + 40}" width="96" height="26" rx="13" fill="{BASE}" '
        f'stroke="{SURFACE1}" stroke-width="1"/>')
    add(f'<text x="{CX}" y="{CY + 58}" text-anchor="middle" font-family="JetBrains Mono" font-size="14" '
        f'font-weight="bold" fill="{PEACH}" letter-spacing="2">#0 HEAD</text>')

    # caption, bottom left
    x0, y0 = 120, 900
    add(f'<rect x="{x0}" y="{y0 - 52}" width="4" height="96" fill="{PEACH}"/>')
    add(f'<text x="{x0 + 24}" y="{y0 - 26}" font-family="JetBrains Mono" font-size="15" font-weight="bold" '
        f'fill="{PEACH}" letter-spacing="5">OCS INTELLIGENCE</text>')
    add(f'<text x="{x0 + 22}" y="{y0 + 16}" font-family="Inter" font-size="40" font-weight="300" '
        f'fill="{TEXT}" letter-spacing="-0.5">mastermac</text>')
    add(f'<text x="{x0 + 24}" y="{y0 + 42}" font-family="JetBrains Mono" font-size="13" fill="{OVERLAY0}" '
        f'letter-spacing="1">cluster head · 1 switch · {NODES - len(OUT_OF_USE)} workers · ray</text>')
    add("</svg>")
    return "\n".join(p) + "\n"


if __name__ == "__main__":
    OUT.write_text(svg())
    print(f"wrote {OUT}")
