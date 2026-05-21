#!/usr/bin/env python3
"""
Read the generated sequence SVG and hide the leftmost three actor groups
by setting style="display:none" on their <g> parent elements.

Usage:
    python tools/hide_left_actors.py \
        docs/04_architecture/d4_command_sequence.sequence.svg \
        docs/04_architecture/d4_command_sequence.sequence.hiddenleft.svg

This script is non-destructive: it writes a new output file and leaves the
original SVG untouched.
"""
import sys
from xml.etree import ElementTree as ET


def hide_left_actors(in_path: str, out_path: str) -> int:
    ET.register_namespace('', "http://www.w3.org/2000/svg")
    tree = ET.parse(in_path)
    root = tree.getroot()

    # Strategy:
    # - Find top-level <g> elements that represent actor-bottom or actor-top groups
    # - Heuristics: look for child <rect> elements with x in {"0","200","400"}
    #   which correspond to the leftmost three actors in the generated SVG.
    # - Also hide corresponding actor-line <g> groups that contain a <line> with id actor0/1/2.

    hide_count = 0

    # Hide groups by rect x position
    for g in root.findall('.//g'):
        # Look for rect child
        for child in g:
            if child.tag.endswith('rect'):
                x = child.get('x')
                if x in ('0', '200', '400'):
                    # set style attr
                    style = g.get('style', '')
                    if 'display:none' not in style:
                        if style and not style.strip().endswith(';'):
                            style = style + ';'
                        style = style + 'display:none'
                        g.set('style', style)
                        hide_count += 1
                    break

    # Also hide groups that contain a <line id="actor0"/..> or actor1/2
    for line_id in ('actor0', 'actor1', 'actor2'):
        # find line with id
        for line in root.findall('.//line'):
            if line.get('id') == line_id:
                # search for g that has this line as child
                for g in root.findall('.//g'):
                    for child in g:
                        if child is line:
                            style = g.get('style', '')
                            if 'display:none' not in style:
                                if style and not style.strip().endswith(';'):
                                    style = style + ';'
                                style = style + 'display:none'
                                g.set('style', style)
                                hide_count += 1
                            break

    # If nothing was found via rect coordinates, try hiding by actor ids inside name attributes
    if hide_count == 0:
        for g in root.findall('.//g'):
            text = ''.join(ET.tostring(e, encoding='unicode') for e in g)
            if 'Host PC (GUI)' in text or 'Raspberry Pi (HIL Agent)' in text or 'Inverter (DUT)' in text:
                style = g.get('style', '')
                if 'display:none' not in style:
                    if style and not style.strip().endswith(';'):
                        style = style + ';'
                    style = style + 'display:none'
                    g.set('style', style)
                    hide_count += 1

    tree.write(out_path, encoding='utf-8', xml_declaration=True)
    print(f"Wrote {out_path} (hidden groups: {hide_count})")
    return 0


def main():
    if len(sys.argv) != 3:
        print("Usage: hide_left_actors.py <in.svg> <out.svg>")
        sys.exit(2)
    sys.exit(hide_left_actors(sys.argv[1], sys.argv[2]))


if __name__ == '__main__':
    main()
