#!/usr/bin/env python3
"""
Simple text-based SVG postprocessor.
It searches for specific substrings that correspond to the leftmost actor groups
and injects style="display:none" into their <g> start tag. Writes a new output
file and leaves the original untouched.

Usage:
  python tools/hide_left_actors_text.py in.svg out.svg
"""
import sys


REPLACEMENTS = [
    ("<g><rect x=\"400\"", "<g style=\"display:none\"><rect x=\"400\""),
    ("<g><rect x=\"200\"", "<g style=\"display:none\"><rect x=\"200\""),
    ("<g><rect x=\"0\"", "<g style=\"display:none\"><rect x=\"0\""),
    ("<g><line id=\"actor2\"", "<g style=\"display:none\"><line id=\"actor2\""),
    ("<g><line id=\"actor1\"", "<g style=\"display:none\"><line id=\"actor1\""),
    ("<g><line id=\"actor0\"", "<g style=\"display:none\"><line id=\"actor0\""),
]


def process(in_path, out_path):
    with open(in_path, 'r', encoding='utf-8') as f:
        s = f.read()

    replaced = s
    for old, new in REPLACEMENTS:
        if old in replaced:
            replaced = replaced.replace(old, new)

    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(replaced)

    changed = 0
    for old, new in REPLACEMENTS:
        if new in replaced:
            changed += 1

    print(f"Wrote {out_path} (replacements applied: {changed})")


def main():
    if len(sys.argv) != 3:
        print("Usage: hide_left_actors_text.py <in.svg> <out.svg>")
        sys.exit(2)
    process(sys.argv[1], sys.argv[2])


if __name__ == '__main__':
    main()
