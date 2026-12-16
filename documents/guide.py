from pathlib import Path
import markdown
from playwright.sync_api import sync_playwright

text = Path("PROJE_TURU.md").read_text()
version = "V2 · Team"
html = markdown.markdown(text, extensions=["tables", "fenced_code"])
style = """
@page { size:A4; margin:18mm 18mm 20mm }
body {font:10.7pt/1.33 Lato, sans-serif;color:#13243e;margin:0}
h1 {font-size:21pt;margin-top:0;color:#145944}
h2 {font-size:17pt;margin:16px 0 9px;break-after:avoid}
h3 {font-size:13pt;color:#14664b;break-after:avoid;margin:14px 0 6px}
ol {padding-left:23px} li {padding:0 0 6px 5px;break-inside:avoid}
p {margin:5px 0 9px;orphans:3;widows:3}
li::marker {color:#ce5a17;font-weight:700}
a {color:#144eb4;text-decoration:none}
td:first-child {width:27%} code {font:9pt "Liberation Mono";color:#084f55;overflow-wrap:anywhere}
pre {background:#f0f5fa;padding:12px;white-space:pre-wrap}
table {width:100%;border-collapse:collapse;font-size:10pt}
th {background:#173b37;color:white;text-align:left}
th,td {padding:7px} tr:nth-child(even) {background:#eff5ee}
tr {break-inside:avoid}
"""
for title in [
    "1 ·",
    "3 ·",
    "Sunucu dosyalarının haritası",
    "Tarayıcı dosyalarının haritası",
    "Hoca sorarsa",
]:
    html = html.replace(
        "<h2>" + title, '<h2 style="break-before:page;margin-top:0">' + title
    )
html = html.replace("<h3>3 •", '<h3 style="break-before:page;margin-top:0">3 •')
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome")
    page = b.new_page()
    page.set_content(
        '<html lang="tr"><meta charset="utf-8"><style>'
        + style
        + "</style>"
        + html
        + "</html>"
    )
    page.pdf(
        path="delivery/Takim25_Proje_Turu.pdf",
        print_background=True,
        prefer_css_page_size=True,
        display_header_footer=True,
        header_template="<div></div>",
        footer_template='<div style="width:100%;margin:0 18mm;font:10px sans-serif;color:#37517c;display:flex;justify-content:space-between"><span>TAKIM 25     /     PROJE TURU     •     '
        + version
        + '</span><span class="pageNumber"></span></div>',
    )
    b.close()
