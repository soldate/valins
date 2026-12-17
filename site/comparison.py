"""Render the first README table into the static site."""

from html import escape
from pathlib import Path

folder = Path(__file__).resolve().parent
page = folder / "index.html"
readme = (folder.parent / "README.md").read_text()
table = readme.split("\n\n| ", 1)[1].split("\n\n", 1)[0]
labels, _, *rows = [
    [escape(cell.strip()) for cell in line.strip("|").split("|")]
    for line in table.splitlines()
]
html = [
    "<thead><tr>"
    + "".join(f'<th scope="col">{label}</th>' for label in labels)
    + "</tr></thead>",
    "<tbody>",
]
for title, *values in rows:
    cells = "".join(
        f'<td data-label="{label}">{value}</td>'
        for label, value in zip(labels[1:], values, strict=True)
    )
    html.append(f'<tr><th scope="row">{title}</th>{cells}</tr>')
html.append("</tbody>")
source = page.read_text()
page.write_text(
    source.split("<!-- comparison -->")[0]
    + "<!-- comparison -->\n"
    + "\n".join(html)
    + "\n</table>"
    + source.split("</table>", 1)[1]
)
