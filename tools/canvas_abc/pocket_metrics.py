"""Optional instrumentation of the public Pocket artifact only. No remote script."""
from pathlib import Path
from uuid import UUID

HERE = Path(__file__).resolve().parent
ENDPOINT = 'https://gateway.umami.is/api/send'
REPO = 'https://github.com/Amano-Tooko/cae-lanes'
# Match once in the final HTML. A renamed lifecycle hook must fail the opt-in
# build rather than silently changing counts or touching the APK/offline JS.
HOOKS = (
    ('worker.postMessage({p:params,refine:project.refine||0})', '!restoring', 'plate_start'),
    ('if(review.complete)finishRun(restoring)', 'review.complete&&!restoring', 'plate_complete'),
    ('w.postMessage(m)', '!resume', 'free_start'),
    ('cancel();result=data', '!resume', 'free_complete'),
    ('worker.postMessage({params:p,wasm,grids})', 'true', 'solid_start'),
    ("check(fields,'wasm');record.fields={wasm:fields}", 'true', 'solid_complete'),
)


def public_id(value):
    try:
        identifier = UUID(value)
    except (AttributeError, ValueError, TypeError):
        identifier = None
    if not identifier or str(identifier) != value or not identifier.int:
        raise ValueError('Expected a canonical public Umami website UUID, never an API key')
    return value


def instrument(html, site):
    site = public_id(site)

    def once(before, after):
        nonlocal html
        if html.count(before) != 1:
            raise ValueError('Expected one Pocket hook: ' + before)
        html = html.replace(before, after, 1)

    once("default-src 'none';", f"default-src 'none'; connect-src {ENDPOINT};")
    for line, condition, event in HOOKS:
        emit = f"window.dispatchEvent(new Event('pocket:{event}'))"
        once(line, line + f"\n    if({condition}){{try{{{emit}}}catch{{}}}}")

    once('<a href="../">预计算回放</a>', f'''<a href="../">预计算回放</a>
<a id="trial-repo" href="{REPO}" target="_blank" rel="noopener noreferrer">GitHub</a>
<a id="trial-feedback" href="{REPO}/issues/new/choose" target="_blank" rel="noopener noreferrer">反馈</a>''')
    once('</footer>\n<small>仅限公开算例', '''</footer>
<details id="trial-privacy" hidden>
<summary>访问统计 · <b id="trial-pref"></b></summary>
<small>仅统计访问、来源平台、求解次数和链接点击。工程、参数与计算结果留在本机。Umami Cloud 会处理 IP 与浏览器信息以估算访客数。关闭后停止发送，不影响试算。</small>
<label><input type="checkbox" id="trial-opt">允许使用统计</label>
</details>
<small>仅限公开算例''')
    once('</style>\n<div id="trial">', '''@media(max-width:430px){
#trial footer{gap:0 8px;justify-content:space-between}
#trial footer a{font-size:13px;min-height:44px}
}
#trial-privacy{color:#d9f9f5;font-size:13px}
#trial-privacy summary,#trial-privacy label{color:inherit;cursor:pointer;line-height:40px;font-size:13px}
#trial-privacy label{display:flex;align-items:center;min-height:44px}
#trial-privacy summary b{font-weight:500;color:#9debd8}
#trial-privacy summary:focus-visible{outline:2px solid #ffce7a}
#trial-privacy input{accent-color:#86ead2;width:19px;min-height:0;height:19px;margin:0 9px 0 0}
</style>
<div id="trial">''')
    js = (HERE / 'pocket_metrics.js').read_text('utf8')
    events = ','.join(repr(name) for _, _, name in HOOKS)
    once('</body>', f"<script>\n{js}\n('{site}', '{ENDPOINT}', [{events}])\n</script></body>")
    return html
