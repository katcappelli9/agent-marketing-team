#!/usr/bin/env python3
"""
Lightweight Markdown Viewer for Mac
Opens any .md file as a readable HTML page in your default browser (Safari).
No installation required — uses only Python built-ins.

Usage:
    python3 view_md.py                   # opens a file picker
    python3 view_md.py path/to/file.md   # opens that file directly
"""

import sys
import os
import re
import tempfile
import webbrowser


# ---------------------------------------------------------------------------
# Markdown → HTML conversion (no external libraries)
# ---------------------------------------------------------------------------

def md_to_html(text):
    lines = text.split("\n")
    html_lines = []
    in_code_block = False
    in_list = False
    in_ordered_list = False

    i = 0
    while i < len(lines):
        line = lines[i]

        # Fenced code blocks (``` ... ```)
        if line.strip().startswith("```"):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if in_ordered_list:
                html_lines.append("</ol>")
                in_ordered_list = False
            if in_code_block:
                html_lines.append("</code></pre>")
                in_code_block = False
            else:
                lang = line.strip()[3:].strip()
                cls = f' class="language-{lang}"' if lang else ""
                html_lines.append(f"<pre><code{cls}>")
                in_code_block = True
            i += 1
            continue

        if in_code_block:
            html_lines.append(escape_html(line))
            i += 1
            continue

        # Blank line — close open lists, add spacing
        if line.strip() == "":
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if in_ordered_list:
                html_lines.append("</ol>")
                in_ordered_list = False
            html_lines.append("")
            i += 1
            continue

        # Headings
        heading = re.match(r"^(#{1,6})\s+(.*)", line)
        if heading:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if in_ordered_list:
                html_lines.append("</ol>")
                in_ordered_list = False
            level = len(heading.group(1))
            content = inline(heading.group(2))
            anchor = re.sub(r"[^a-z0-9]+", "-", content.lower()).strip("-")
            html_lines.append(f"<h{level} id=\"{anchor}\">{content}</h{level}>")
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^[-*_]{3,}\s*$", line):
            html_lines.append("<hr>")
            i += 1
            continue

        # Blockquote
        if line.startswith(">"):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            content = inline(line[1:].strip())
            html_lines.append(f"<blockquote>{content}</blockquote>")
            i += 1
            continue

        # Unordered list
        ul_match = re.match(r"^[\*\-\+]\s+(.*)", line)
        if ul_match:
            if in_ordered_list:
                html_lines.append("</ol>")
                in_ordered_list = False
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            html_lines.append(f"<li>{inline(ul_match.group(1))}</li>")
            i += 1
            continue

        # Ordered list
        ol_match = re.match(r"^\d+\.\s+(.*)", line)
        if ol_match:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if not in_ordered_list:
                html_lines.append("<ol>")
                in_ordered_list = True
            html_lines.append(f"<li>{inline(ol_match.group(1))}</li>")
            i += 1
            continue

        # Table (simple — header + rows)
        if "|" in line and i + 1 < len(lines) and re.match(r"^[\|\s\-:]+$", lines[i + 1]):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if in_ordered_list:
                html_lines.append("</ol>")
                in_ordered_list = False
            header_cells = [c.strip() for c in line.strip("|").split("|")]
            i += 2  # skip separator row
            html_lines.append("<table>")
            html_lines.append("<thead><tr>" +
                "".join(f"<th>{inline(c)}</th>" for c in header_cells) +
                "</tr></thead>")
            html_lines.append("<tbody>")
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                row_cells = [c.strip() for c in lines[i].strip("|").split("|")]
                html_lines.append("<tr>" +
                    "".join(f"<td>{inline(c)}</td>" for c in row_cells) +
                    "</tr>")
                i += 1
            html_lines.append("</tbody></table>")
            continue

        # Regular paragraph line
        if in_list:
            html_lines.append("</ul>")
            in_list = False
        if in_ordered_list:
            html_lines.append("</ol>")
            in_ordered_list = False

        html_lines.append(f"<p>{inline(line)}</p>")
        i += 1

    # Close any open blocks
    if in_code_block:
        html_lines.append("</code></pre>")
    if in_list:
        html_lines.append("</ul>")
    if in_ordered_list:
        html_lines.append("</ol>")

    return "\n".join(html_lines)


def escape_html(text):
    return (text
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;"))


def inline(text):
    """Handle inline markdown: bold, italic, code, links, images."""
    # Inline code
    text = re.sub(r"`([^`]+)`", lambda m: f"<code>{escape_html(m.group(1))}</code>", text)
    # Bold + italic
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", text)
    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    text = re.sub(r"_(.+?)_", r"<em>\1</em>", text)
    # Strikethrough
    text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)
    # Images (before links)
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1">', text)
    # Links
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


# ---------------------------------------------------------------------------
# HTML wrapper
# ---------------------------------------------------------------------------

CSS = """
    * { box-sizing: border-box; }
    body {
        font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
        font-size: 16px;
        line-height: 1.7;
        color: #222;
        background: #fafafa;
        margin: 0;
        padding: 0;
    }
    .container {
        max-width: 820px;
        margin: 0 auto;
        background: #fff;
        padding: 48px 56px 72px;
        box-shadow: 0 1px 4px rgba(0,0,0,.08);
        min-height: 100vh;
    }
    h1 { font-size: 2em; border-bottom: 2px solid #eee; padding-bottom: .3em; margin-top: 0; }
    h2 { font-size: 1.5em; border-bottom: 1px solid #eee; padding-bottom: .2em; }
    h3 { font-size: 1.2em; }
    h1, h2, h3, h4, h5, h6 { margin-top: 1.5em; margin-bottom: .5em; }
    p { margin: .8em 0; }
    a { color: #0066cc; }
    code {
        font-family: "SF Mono", Menlo, Monaco, Consolas, monospace;
        font-size: .9em;
        background: #f0f0f0;
        padding: .1em .35em;
        border-radius: 3px;
    }
    pre {
        background: #f6f6f6;
        border: 1px solid #ddd;
        border-radius: 5px;
        padding: 16px;
        overflow-x: auto;
        font-size: .88em;
    }
    pre code {
        background: none;
        padding: 0;
        border-radius: 0;
    }
    blockquote {
        border-left: 4px solid #ccc;
        margin: 1em 0;
        padding: .5em 1em;
        color: #555;
        background: #f9f9f9;
    }
    table {
        border-collapse: collapse;
        width: 100%;
        margin: 1em 0;
        font-size: .95em;
    }
    th, td {
        border: 1px solid #ddd;
        padding: 8px 12px;
        text-align: left;
    }
    th { background: #f2f2f2; font-weight: 600; }
    tr:nth-child(even) { background: #fafafa; }
    ul, ol { padding-left: 1.6em; margin: .6em 0; }
    li { margin: .25em 0; }
    hr { border: none; border-top: 1px solid #ddd; margin: 2em 0; }
    img { max-width: 100%; }
    del { color: #888; }
    .filename {
        font-size: .8em;
        color: #888;
        margin-bottom: 2em;
        font-family: "SF Mono", Menlo, Monaco, monospace;
    }
"""

def wrap_html(body_html, title, filepath):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape_html(title)}</title>
  <style>{CSS}</style>
</head>
<body>
  <div class="container">
    <div class="filename">{escape_html(filepath)}</div>
    {body_html}
  </div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# File picker (macOS dialog via osascript — no extra libs needed)
# ---------------------------------------------------------------------------

def pick_file_mac():
    import subprocess
    script = (
        'tell application "Finder"\n'
        '  activate\n'
        'end tell\n'
        'set f to choose file with prompt "Choose a Markdown file:" '
        'of type {"md", "markdown", "txt"}\n'
        'POSIX path of f'
    )
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True
        )
        path = result.stdout.strip()
        if path:
            return path
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def view(filepath):
    filepath = os.path.abspath(filepath)
    if not os.path.isfile(filepath):
        print(f"Error: file not found — {filepath}")
        sys.exit(1)

    with open(filepath, "r", encoding="utf-8") as f:
        md_text = f.read()

    title = os.path.basename(filepath)
    body = md_to_html(md_text)
    full_html = wrap_html(body, title, filepath)

    # Write to a temp file and open in browser
    tmp = tempfile.NamedTemporaryFile(
        delete=False, suffix=".html", prefix="md_view_"
    )
    tmp.write(full_html.encode("utf-8"))
    tmp.close()

    print(f"Opening: {filepath}")
    webbrowser.open(f"file://{tmp.name}")


def main():
    if len(sys.argv) > 1:
        view(sys.argv[1])
    else:
        # No argument — show macOS file picker
        path = pick_file_mac()
        if path:
            view(path)
        else:
            print("Usage: python3 view_md.py path/to/file.md")
            print("       python3 view_md.py          (opens file picker)")
            sys.exit(1)


if __name__ == "__main__":
    main()
