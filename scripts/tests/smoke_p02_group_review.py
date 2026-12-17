"""Exercise the standalone review page with a temporary Chromium profile."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile


CHECK = '''<script>
(async () => {
  function check(ok, label) { if (!ok) throw Error(label); }
  try {
    check(el('cards').querySelectorAll('article').length === 2, 'cards');
    const form = el('decisions');
    form.querySelector('[name=apartment][value=different]').click();
    form.querySelector('[name=building][value=same]').click();
    el('note').value = 'Test note';
    el('note').dispatchEvent(new Event('input', {bubbles:true}));
    check(el('progress').value === 1, 'progress');
    const saved = JSON.parse(localStorage.getItem(storageKey));
    check(saved.decisions[data.pairs[0].id].note === 'Test note', 'storage');
    el('next').click();
    check(el('pair').selectedIndex === 1, 'next');
    el('previous').click();
    check(el('note').value === 'Test note' && form.elements.building.value === 'same', 'restore form');
    let blob;
    URL.createObjectURL = value => { blob = value; return 'blob:test'; };
    HTMLAnchorElement.prototype.click = function() {};
    el('export').click();
    const exported = JSON.parse(await blob.text());
    check(exported.batch === data.batch && exported.decisions[data.pairs[0].id].apartment === 'different', 'export');
    async function upload(doc) {
      const transfer = new DataTransfer();
      transfer.items.add(new File([JSON.stringify(doc)], 'test.json'));
      el('file').files = transfer.files;
      await el('file').onchange();
    }
    await upload({version:1, batch:data.batch, decisions:{[data.pairs[1].id]:{apartment:'unknown',building:'unknown',note:'Imported'}}});
    check(el('progress').value === 2, 'import');
    await upload({version:1, batch:'wrong', decisions:{}});
    check(el('progress').value === 2 && el('message').textContent.includes('JSON') === false, 'reject wrong batch');
    document.body.dataset.smoke = 'PASS';
  } catch (error) { document.body.dataset.smoke = 'FAIL ' + error.message; }
})();
</script>'''


def main(browser, page):
    content = page.read_text(encoding='utf-8')
    payload = json.loads(re.search(r'id="dataset">(.*?)</script>', content).group(1))
    assert len(payload['pairs']) == 30 and len(payload['cards']) == 57
    assert all(re.fullmatch(r'https://999\.md/ru/[0-9]+', c['url']) and c['history'] for c in payload['cards'].values())
    with tempfile.TemporaryDirectory(dir=page.parent) as directory:
        temp = Path(directory).resolve()
        fixture = temp / 'ui-smoke.html'
        fixture.write_text(content.replace('</body>', CHECK + '</body>'), encoding='utf-8')
        result = subprocess.run([browser, '--headless', '--disable-gpu', '--no-first-run',
                                 '--disable-background-networking', f'--user-data-dir={temp / "profile"}',
                                 '--virtual-time-budget=5000', '--dump-dom', fixture.as_uri()], check=False,
                                capture_output=True, encoding='utf-8', errors='replace', timeout=25)
        marker = re.search(r'<body[^>]*data-smoke="([^"]+)"', result.stdout)
        if result.returncode or not marker or marker.group(1) != 'PASS':
            raise RuntimeError((result.returncode, marker.group(1) if marker else result.stderr[-1200:]))
    print('PASS: cards, navigation, decisions, autosave, JSON import/export, mismatched batch rejection')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', required=True)
    parser.add_argument('--page', type=Path, default=Path('runtime/exports/p02-duplicate-review-20261118.html'))
    options = parser.parse_args()
    main(options.browser, options.page)
