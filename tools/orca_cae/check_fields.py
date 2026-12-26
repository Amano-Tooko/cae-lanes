"""Compare every decoded scalar with viewer_demo in an offline Chromium page."""
import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins" / "orca-cae-lanes"
DEMO = ROOT / "viewer_demo"
OUT = ROOT / "build" / "orca-c1"

# Instead of starting the UI, call the packaged decoder in its own closure.
# This hook exists only in the in-memory test document.
HOOK = """
window.readStudy = async (name, i) => {
  const report = cases[name];
  return decode(await loadPackets(name+i), report.initial || report.plate, report.levels[i]);
};
"""

COMPARE = """
async ({study, level, sources}) => {
  async function original(text) {
    const bytes = Uint8Array.from(atob(text), c => c.charCodeAt(0));
    const body = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Response(body).json();
  }
  function compare(path, a, b) {
    if (typeof b === 'number') {
      if (!Number.isFinite(b) || !Object.is(a,b)) throw Error(path + ': ' + a + ' vs ' + b);
      return 1;
    }
    if (!Array.isArray(a) || a.length !== b.length) throw Error('Shape mismatch at ' + path);
    let count = 0;
    for (let i=0; i<b.length; i++) count += compare(path + '[' + i + ']', a[i], b[i]);
    return count;
  }
  const [mesh, ips] = await window.readStudy(study, level);
  const [reference, points] = await Promise.all(sources.map(original));
  const counts = {};
  for (const key of Object.keys(reference)) {
    counts[key] = compare(key, mesh[key], reference[key]);
  }
  if (points) counts.ip = compare('IP', ips, points);
  return counts;
}
"""


def check(browser):
    page = browser.new_page(offline=True)
    html = (PLUGIN / "index.html").read_text(encoding="utf-8")
    startup = "\nstartStudy(false);\n"
    if html.count(startup) != 1:
        raise ValueError("Check the panel startup hook")
    page.set_content(html.replace(startup, HOOK))
    totals = {}
    sizes = {"beam": 0, "plate": 0, "plate_ip": 0}
    for study, levels in (("beam", 5), ("plate", 7)):
        for level in range(levels):
            name = f"{study}{level}"
            sources = []
            for key in ([name, name+"ip"] if study == "plate" else [name]):
                packet = (DEMO / f"{key}.js").read_text("ascii").strip()
                sources.append(re.fullmatch(r'packet\("' + key + r'","([^"]+)"\)', packet)[1])
                kind = "plate_ip" if key.endswith("ip") else study
                sizes[kind] += page.locator("#"+key).evaluate("el => el.textContent.length")
            counts = page.evaluate(COMPARE, dict(study=study, level=level, sources=sources))
            for k, count in counts.items():
                totals[k] = totals.get(k, 0) + count
    # Damage one payload only in this disposable test page. Truncated gzip
    # must fail before it can produce any recovered nodal stresses.
    rejected = page.evaluate("""async () => {
      const element = document.getElementById('plate0ip');
      element.textContent = element.textContent.slice(0,-8);
      try { await window.readStudy('plate',0); } catch { return true; }
      return false;
    }""")
    if not rejected:
        raise AssertionError("Truncated integration-point data accepted")
    page.close()
    sizes["shell"] = len(html.encode()) - sum(sizes.values())
    return dict(browser=browser.version, identical_numbers=totals, bytes=sizes,
                total_bytes=sum(sizes.values()), truncated_ip_rejected=rejected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="chrome")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, args=[
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader"
        ])
        result = check(browser)
        browser.close()
    print(json.dumps(result, indent=2))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fields.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
