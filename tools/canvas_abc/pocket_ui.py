"""Bundle UI-only offline resources for the public web and Android clients."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def translations():
    return json.loads((HERE / 'pocket.en.json').read_text('utf8'))


def inline(name, entries):
    source = (HERE / name).read_text('utf8')
    return source.replace('__POCKET_EN__', json.dumps(entries, ensure_ascii=False,
                          separators=(',', ':')).replace('<', r'\u003c'))


def attach_ui(html):
    # Protect existing records before the very first automatic resume.
    guard = (HERE / 'pocket_storage.js').read_text('utf8')
    ui = inline('pocket_lang.js', translations())
    css = (HERE / 'pocket_lang.css').read_text('utf8')
    assert html.count('</head>') == html.count('</body>') == 1
    ui += '\n' + (HERE / 'workbench.js').read_text('utf8')
    css += '\n' + (HERE / 'workbench.css').read_text('utf8')
    css += '\n' + (HERE / 'canvas.css').read_text('utf8')
    return html.replace('</head>', f'<style>{css}</style><script>{guard}</script></head>').replace(
        '</body>', f'<script>{ui}</script></body>')
