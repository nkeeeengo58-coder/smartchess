#!/usr/bin/env python3
"""
Sync docs and mermaid assets from Python code.

This script scans `host_client/` for Python modules, extracts top-level
classes/functions and their signatures, and updates corresponding
Markdown files under `doc_myself/host_client_docs/` and Mermaid class
diagrams under `doc_myself/host_client_docs/assets/`.

It will replace or insert an auto-generated API block between
<!-- AUTO-API-START:{module} --> and <!-- AUTO-API-END:{module} --> markers
in the target Markdown. If the Markdown doesn't exist, it will be created.

It also writes/overwrites `{module}_class.mmd` with a Mermaid classDiagram
for the found classes and methods.

Exit code: 0 on success. Prints modified files to stdout, one per line.
"""
import ast
import os
import sys
from typing import List, Tuple


def sig_from_args(args: ast.arguments) -> str:
    parts = []
    # positional-only not handled specially
    for a in args.posonlyargs + args.args:
        parts.append(a.arg)
    # vararg
    if args.vararg:
        parts.append("*" + args.vararg.arg)
    # kw-only
    for a in args.kwonlyargs:
        parts.append(a.arg)
    if args.kwarg:
        parts.append("**" + args.kwarg.arg)
    return ", ".join(parts)


def extract_api(py_path: str) -> Tuple[List[Tuple[str, str, List[str]]], List[Tuple[str, str]]]:
    """Return (classes, functions)

    classes: list of (class_name, class_docstring, methods:list of signatures)
    functions: list of (func_name, signature)
    """
    with open(py_path, "r", encoding="utf-8") as f:
        src = f.read()
    tree = ast.parse(src, filename=py_path)
    classes = []
    functions = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = []
            for b in node.body:
                if isinstance(b, ast.FunctionDef):
                    s = sig_from_args(b.args)
                    methods.append(f"{b.name}({s})")
            cls_doc = ast.get_docstring(node) or ""
            classes.append((node.name, cls_doc, methods))
        elif isinstance(node, ast.FunctionDef):
            s = sig_from_args(node.args)
            functions.append((node.name, f"{node.name}({s})"))
    return classes, functions


def update_md(module: str, md_path: str, classes, functions) -> bool:
    """Update or create md file. Returns True if file changed."""
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    if os.path.exists(md_path):
        with open(md_path, "r", encoding="utf-8") as f:
            text = f.read()
    else:
        text = f"# {module}.py\n\n"

    start_marker = f"<!-- AUTO-API-START:{module} -->"
    end_marker = f"<!-- AUTO-API-END:{module} -->"

    block_lines = [start_marker, "", "### Auto-generated API (from code)", ""]
    if classes:
        for cname, cdoc, methods in classes:
            block_lines.append(f"- Class `{cname}`")
            for m in methods:
                block_lines.append(f"  - `{m}`")
        block_lines.append("")
    if functions:
        block_lines.append("- Functions:")
        for fname, sig in functions:
            block_lines.append(f"  - `{sig}`")
    block_lines.append("")
    block_lines.append(end_marker)
    block = "\n".join(block_lines)

    if start_marker in text and end_marker in text:
        pre = text.split(start_marker, 1)[0]
        post = text.split(end_marker, 1)[1]
        new_text = pre + block + post
    else:
        # Insert before first H2 or at end
        insert_after = "\n## "
        idx = text.find(insert_after)
        if idx != -1:
            # insert at idx
            new_text = text[:idx] + "\n" + block + "\n" + text[idx:]
        else:
            new_text = text + "\n" + block

    if new_text != text:
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(new_text)
        return True
    return False


def write_mmd_class(module: str, mmd_path: str, classes) -> bool:
    os.makedirs(os.path.dirname(mmd_path), exist_ok=True)
    lines = ["classDiagram"]
    for cname, cdoc, methods in classes:
        lines.append(f"    class {cname} {{")
        for m in methods:
            lines.append(f"        +{m}")
        lines.append("    }")
    content = "\n".join(lines) + "\n"
    if os.path.exists(mmd_path):
        with open(mmd_path, "r", encoding="utf-8") as f:
            old = f.read()
    else:
        old = None
    if content != old:
        with open(mmd_path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    return False


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    host_client_dir = os.path.join(repo_root, "host_client")
    docs_dir = os.path.join(repo_root, "doc_myself", "host_client_docs")
    assets_dir = os.path.join(docs_dir, "assets")

    # also support gui/ docs
    gui_dir = os.path.join(repo_root, "gui")
    gui_docs_dir = os.path.join(repo_root, "doc_myself", "gui")
    gui_assets_dir = os.path.join(gui_docs_dir, "assets")

    if not os.path.isdir(host_client_dir) and not os.path.isdir(gui_dir):
        print("host_client/ and gui/ not found, nothing to do", file=sys.stderr)
        return 0

    modified = []
    # helper to process a source dir -> target docs dir
    def process_dir(source_dir, target_docs_dir, target_assets_dir, source_root_name):
        if not os.path.isdir(source_dir):
            return
        for root, _, files in os.walk(source_dir):
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                py_path = os.path.join(root, fn)
                rel = os.path.relpath(py_path, source_dir)
                module = rel.replace(os.sep, "_").rsplit('.', 1)[0]
                classes, functions = extract_api(py_path)

                md_name = os.path.join(target_docs_dir, fn.replace('.py', '.md'))
                mmd_name = os.path.join(target_assets_dir, f"{module}_class.mmd")

                changed_md = update_md(fn.replace('.py', ''), md_name, classes, functions)
                changed_mmd = write_mmd_class(fn.replace('.py', ''), mmd_name, classes)
                if changed_md:
                    modified.append(md_name)
                if changed_mmd:
                    modified.append(mmd_name)

    # process host_client and gui
    process_dir(host_client_dir, docs_dir, assets_dir, 'host_client')
    process_dir(gui_dir, gui_docs_dir, gui_assets_dir, 'gui')

    for p in modified:
        print(p)

    return 0


if __name__ == '__main__':
    sys.exit(main())
