import re
import sys

if len(sys.argv) != 3:
    print('Usage: mermaid_preprocess.py <infile> <outfile>')
    sys.exit(2)

infile, outfile = sys.argv[1], sys.argv[2]
with open(infile, 'r', encoding='utf-8') as f:
    s = f.read()

# Replace node labels like: ID[stuff with ]?] -> ID["stuff"]
# Use a regex that finds ID[...], where ID consists of letters/digits/_ and ... does not contain ]
# Match node definitions like ID[Label], but avoid matching notes which use double '[['
pattern = re.compile(r'([A-Za-z0-9_]+)\[(?!\[)([^\]]+)\]')
new = pattern.sub(lambda m: f'{m.group(1)}["{m.group(2)}"]', s)

# Quote any edge labels between bars: -->|label|  or -.->|label|
def _quote_edge(match):
    arrow = match.group(1)
    label = match.group(2)
    return f'{arrow}|"{label}"|'

edge_pattern = re.compile(r'(--+>|-\.->|\.\-\.|<-+--|<\-+)<\?\>')

# A more general safe approach: replace occurrences of --...>|label| or -.->|label| by quoting the label
edge_label_pattern = re.compile(r'((?:--+>|-\.->|<--+|<\-+))\|([^|]+)\|')
new = edge_label_pattern.sub(_quote_edge, new)

# Convert double-bracket notes like noteA[[text]] into noteA["text"] to avoid parser issues
note_pattern = re.compile(r'([A-Za-z0-9_]+)\[\[([^\]]+)\]\]')
new = note_pattern.sub(lambda m: f'{m.group(1)}["{m.group(2)}"]', new)

# Quote sequenceDiagram participant labels that contain spaces or parentheses
def _quote_participant_line(line):
    # Match 'participant <id> as <label>' and convert to 'participant "<label>" as <id>'
    m = re.match(r"^\s*participant\s+([A-Za-z0-9_]+)\s+as\s+(.+)$", line)
    if m:
        id_ = m.group(1)
        label = m.group(2).strip()
        # if label already quoted, move it to left side
        if label.startswith('"') and label.endswith('"'):
            return f'participant {label} as {id_}'
        return f'participant "{label}" as {id_}'
    return line

new = '\n'.join(_quote_participant_line(l) for l in new.splitlines())

# Quote note text after 'Note over ...: ' or 'Note right of ...: '
def _quote_note_line(line):
    m = re.match(r"^(\s*Note\s+(?:over|right of|left of|top of|bottom of)\s+[^:]+:\s*)(.+)$", line)
    if m:
        prefix = m.group(1)
        text = m.group(2).strip()
        if text.startswith('"') and text.endswith('"'):
            return line
        return prefix + '"' + text + '"'
    return line

new = '\n'.join(_quote_note_line(l) for l in new.splitlines())
with open(outfile, 'w', encoding='utf-8') as f:
    # Strip any markdown code fence lines like ```mermaid, ```mermaid.flowchart, or simple ```
    new = re.sub(r'(?m)^```.*\r?\n', '', new)
    # Also remove any trailing fence left alone
    new = re.sub(r'(?m)^```\s*$', '', new)
    f.write(new)

print('Wrote', outfile)
