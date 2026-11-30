#!/usr/bin/env python3
"""find-sources.py <unit-dir> [--title "Robin Hood"] [--no-install] [--pattern URL-with-{title}]... [--listing URL]...
Looks for the unit's Teacher's Guide, VALIDATES what it finds, installs it, and records every attempt in <unit>/sources.json.
Run it after unit.json has the real title (not FILL). Read-only GET requests only.

Tried, in order:
  1. Core Knowledge Core Classics direct pattern: https://www.coreknowledge.org/wp-content/uploads/YYYY/MM/Core-Classics-<Title>-Teacher-Guide.pdf
     (YYYY 2015-2025, MM 01-12). The CK "Core Classics Teacher Guides" page does NOT list every guide (Robin Hood's is missing).
  2. Links on listing pages (default: the CK teacher-guide and Core Classics pages) whose text or URL contains the title words.
  3. Any --pattern given ({title} = Title-With-Hyphens, {title_} = Title_With_Underscores).
A hit counts only if: HTTP 200, the body starts with %PDF, and pages 1-2 contain the title words and "Teacher's Guide" (not the Reader's "teacher guides available"; a file the size of the Reader is skipped). On success it is
installed (unless --no-install) as zip member Teacher/<Title>_TG.pdf and unit.json pdfs.teacherGuide is set.
sources.json teacherGuide.state:
  found                   validated and installed (url, bytes, page-1 title recorded)
  not-found-after-search  every attempt answered, none validated. This is NOT proof of absence: a human must confirm, and the
                          README and the unit review show it
  search-failed           network errors prevented a full search: rerun it later; do not assume there is no guide"""
import concurrent.futures as cf, datetime, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.parse, urllib.request, zipfile

UA = {'User-Agent': 'Mozilla/5.0 (lesson-comic find-sources)'}
LISTINGS = ['https://www.coreknowledge.org/free-resource/core-classics-teacher-guides/', 'https://www.coreknowledge.org/free-resource/core-classics-series/']

def get(url, n=None, timeout=20):
    req = urllib.request.Request(url, headers=dict(UA, **({'Range': f'bytes=0-{n - 1}'} if n else {})))
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, r.read()

def attempt(url, words, reader_size=None):
    rec = {'url': url}
    try:
        st, head = get(url, 1024); rec['http'] = st
        if not head.startswith(b'%PDF'): rec['result'] = 'not a PDF'; return rec, None
        st, body = get(url, timeout=60); rec['bytes'] = len(body)
        if reader_size and len(body) == reader_size: rec['result'] = 'this is the Reader, not a guide'; return rec, None
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f: f.write(body); tmp = f.name
        p1 = subprocess.run(['pdftotext', '-l', '2', tmp, '-'], capture_output=True, text=True).stdout
        rec['page1'] = ' '.join(p1.split())[:160]
        low = p1.lower().replace('\u2019', "'")
        if all(w in low for w in words) and re.search(r"teacher'?s guide|teacher guide(?!s)", low): rec['result'] = 'VALID'; return rec, tmp
        rec['result'] = 'title mismatch'; os.unlink(tmp); return rec, None
    except urllib.error.HTTPError as e: rec['http'] = e.code; rec['result'] = 'not found' if e.code in (404, 410) else 'blocked or unavailable'   # 403/429/5xx = incomplete search
    except Exception as e: rec['result'] = 'network error'; rec['error'] = str(e)[:120]
    return rec, None

def main(a):
    if not a or a[0] in ('-h', '--help'): sys.exit(__doc__)
    U = os.path.abspath(a[0]); M = json.load(open(os.path.join(U, 'unit.json')))
    def opts(name): return [a[i + 1] for i, x in enumerate(a) if x == name]
    title = (opts('--title') or [M.get('unit', '')])[0]
    if not title or 'FILL' in title: sys.exit('set the real unit title in unit.json (or --title) first')
    words = [w.lower() for w in re.findall(r'[A-Za-z]{3,}', title)]; hy = '-'.join(re.findall(r'[A-Za-z0-9]+', title)); us = hy.replace('-', '_')
    builtin = os.environ.get('FIND_SOURCES_NO_DEFAULTS') != '1'      # tests turn the live CK patterns/listings off
    urls = [f'https://www.coreknowledge.org/wp-content/uploads/{y}/{m:02d}/Core-Classics-{hy}-Teacher-Guide.pdf' for y in range(2015, 2026) for m in range(1, 13)] if builtin else []
    urls += [p.replace('{title}', hy).replace('{title_}', us) for p in opts('--pattern')]
    log = []
    for L in (opts('--listing') or (LISTINGS if builtin else [])):
        rec = {'url': L, 'kind': 'listing'}
        try:
            st, html = get(L); rec['http'] = st; page = html.decode(errors='replace')
            anchors = re.findall(r'<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', page, re.S | re.I)
            links = {urllib.parse.urljoin(L, h): re.sub(r'<[^>]+>|\s+', ' ', t).strip() for h, t in anchors if '.pdf' in h.lower()}
            flat = lambda x: re.sub(r'[^a-z0-9]+', ' ', x.lower())
            hits = [u for u, t in links.items() if all(w in flat(u) for w in words) or all(w in flat(t) for w in words)]
            rec['result'] = f'{len(links)} pdf links, {len(hits)} match the title'; urls = hits + urls
        except urllib.error.HTTPError as e: rec['http'] = e.code; rec['result'] = 'not found' if e.code in (404, 410) else 'blocked or unavailable'
        except Exception as e: rec['result'] = 'network error'; rec['error'] = str(e)[:120]
        log.append(rec)
    found = None
    try:
        with zipfile.ZipFile(os.path.join(U, M['zip'])) as z: rsize = z.getinfo(M['pdfs']['reader']).file_size
    except Exception: rsize = None
    with cf.ThreadPoolExecutor(12) as ex:
        for rec, tmp in ex.map(lambda u: attempt(u, words, rsize), dict.fromkeys(urls)):
            log.append(rec)
            if tmp and not found: found = (rec, tmp)
            elif tmp: os.unlink(tmp)
    now = datetime.datetime.now().isoformat(timespec='seconds')
    errors = sum(1 for r in log if r.get('result') in ('network error', 'blocked or unavailable'))
    if found:
        rec, tmp = found; tg = {'state': 'found', 'url': rec['url'], 'bytes': rec['bytes'], 'page1': rec['page1'], 'checked': now}
        if '--no-install' not in a:
            member = f'Teacher/{us}_TG.pdf'; zp = os.path.join(U, M['zip'])
            with zipfile.ZipFile(zp) as z: have = member in z.namelist()
            if not have:
                with zipfile.ZipFile(zp, 'a') as z: z.write(tmp, member)
            M.setdefault('pdfs', {})['teacherGuide'] = member
            json.dump(M, open(os.path.join(U, 'unit.json'), 'w'), indent=1, ensure_ascii=False); tg['installed'] = member
        os.unlink(tmp)
    else:
        tg = {'state': 'search-failed' if errors else 'not-found-after-search', 'checked': now}
    tg['searched'] = log
    sj = os.path.join(U, 'sources.json'); S = json.load(open(sj)) if os.path.exists(sj) else {}
    S['teacherGuide'] = tg; json.dump(S, open(sj, 'w'), indent=1, ensure_ascii=False)
    print(f"teacherGuide: {tg['state']}" + (f" {tg['url']}" if tg.get('url') else '') + f"  ({len(log)} attempts, {errors} network errors) -> {sj}")
    if tg['state'] == 'not-found-after-search': print('NOT proof of absence: search the web for "<title> teacher guide" and confirm by hand before building without one.')
    sys.exit(0 if tg['state'] == 'found' else (3 if tg['state'] == 'search-failed' else 0))

if __name__ == '__main__':
    main(sys.argv[1:])
