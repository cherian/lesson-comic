#!/usr/bin/env python3
"""validate-content.py <school-root|unit|chapter|file> [...]

Validate strict lesson JSON, chapter/map strings, rendered manifest fields, and
chapter SVGs before any build or browser tool handles contributed content. No data is run.
"""
import argparse
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from lesson_data import load_lesson

HTML_TAGS = {'b', 'i', 'em', 'strong', 'br', 'span', 'a', 'sup', 'sub', 'small', 'p', 'ol', 'ul', 'li'}
SVG_NS = 'http://www.w3.org/2000/svg'
XLINK_NS = 'http://www.w3.org/1999/xlink'
XML_NS = 'http://www.w3.org/XML/1998/namespace'
SVG_TAGS = {
    'svg', 'g', 'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon',
    'text', 'tspan', 'textPath', 'defs', 'linearGradient', 'radialGradient', 'stop',
    'clipPath', 'mask', 'marker', 'symbol', 'use', 'title', 'desc', 'style', 'image',
}
SVG_ATTRIBUTES = {
    'id', 'class', 'style', 'viewBox', 'width', 'height', 'preserveAspectRatio',
    'x', 'y', 'x1', 'y1', 'x2', 'y2', 'cx', 'cy', 'r', 'rx', 'ry', 'd', 'points',
    'dx', 'dy', 'rotate', 'transform', 'fill', 'fill-opacity', 'fill-rule',
    'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray',
    'stroke-dashoffset', 'stroke-opacity', 'stroke-miterlimit', 'opacity',
    'font-family', 'font-size', 'font-style', 'font-weight', 'letter-spacing',
    'text-anchor', 'dominant-baseline', 'alignment-baseline', 'textLength',
    'lengthAdjust', 'paint-order', 'clip-path', 'clip-rule', 'clipPathUnits',
    'mask', 'maskUnits', 'maskContentUnits', 'marker-start', 'marker-mid', 'marker-end',
    'markerWidth', 'markerHeight', 'markerUnits', 'refX', 'refY', 'orient',
    'offset', 'stop-color', 'stop-opacity', 'gradientUnits', 'gradientTransform',
    'spreadMethod', 'fx', 'fy', 'fr', 'href', 'startOffset', 'method', 'spacing',
    'role', 'aria-label', 'aria-hidden', 'focusable',
}


def safe_link(value):
    value = html.unescape(value)
    if re.search(r'[\x00-\x20\x7f\\]', value) or value.startswith('//'):
        return False
    try:
        scheme = urlsplit(value).scheme.lower()
    except ValueError:
        return False
    return scheme in ('', 'https', 'mailto')


class FragmentParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.output = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        self.start(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self.start(tag, attrs, True)

    def start(self, tag, attrs, closed):
        if tag not in HTML_TAGS:
            raise ValueError(f'HTML element <{tag}> is not allowed')
        if closed and tag != 'br':
            raise ValueError(f'<{tag}/> is not a void HTML element')
        names = set()
        rendered = []
        for key, value in attrs:
            if key in names:
                raise ValueError(f'duplicate HTML attribute {key}')
            names.add(key)
            if key != 'class' and not (tag == 'a' and key == 'href'):
                raise ValueError(f'HTML attribute {key} is not allowed on <{tag}>')
            if value is None:
                raise ValueError(f'HTML attribute {key} requires a value')
            if key == 'href' and not safe_link(value):
                raise ValueError('href must be https:, mailto:, or a relative URL')
            rendered.append(f' {key}="{html.escape(value, quote=True)}"')
        self.output.append('<' + tag + ''.join(rendered) + ('/>' if closed else '>'))
        if tag != 'br':
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            raise ValueError(f'unmatched HTML closing tag </{tag}>')
        self.stack.pop()
        self.output.append(f'</{tag}>')

    def handle_data(self, data):
        self.output.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        self.output.append('&' + name + ';')

    def handle_charref(self, name):
        self.output.append('&#' + name + ';')

    def handle_comment(self, data):
        raise ValueError('HTML comments are not allowed')

    def handle_decl(self, decl):
        raise ValueError('HTML declarations are not allowed')

    def handle_pi(self, data):
        raise ValueError('HTML processing instructions are not allowed')

    def unknown_decl(self, data):
        raise ValueError('HTML declarations are not allowed')


def validate_fragment(source):
    parser = FragmentParser()
    parser.feed(source)
    # close() can turn an unfinished tag into ordinary data. Record that unparsed
    # suffix first as well as checking rawdata after close(), so it cannot vanish.
    remainder = parser.rawdata
    parser.close()
    if parser.rawdata or '<' in remainder:
        raise ValueError('unfinished HTML markup remains unparsed')
    if parser.stack:
        raise ValueError(f'unclosed HTML element <{parser.stack[-1]}>')
    if html.unescape(''.join(parser.output)) != html.unescape(source):
        raise ValueError('HTML does not round-trip through the allowed fragment format')


def strings(value, field='$'):
    if isinstance(value, str):
        yield field, value
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f'{field}[{index}]')
    elif isinstance(value, dict):
        for key, child in value.items():
            yield f'{field} (key {key!r})', key
            yield from strings(child, f'{field}.{key}')


def manifest_strings(data):
    # Keep this list aligned with build-page.py, build-index.py, and
    # build-teacher.py. Source and extraction metadata is never rendered.
    for field in ('unit', 'series', 'grade', 'unitNumber', 'subject',
                  'sectionWord', 'readerName', 'speechNote'):
        yield from strings(data.get(field), f'$.{field}')
    license = data.get('license')
    if isinstance(license, dict):
        for field in ('noticeHtml', 'extraHtml'):
            yield from strings(license.get(field), f'$.license.{field}')
    for index, chapter in enumerate(data['chapters']):
        for field in ('n', 'title', 'slug', 'cover'):
            yield from strings(chapter.get(field), f'$.chapters[{index}].{field}')


def split_name(name):
    if name.startswith('{'):
        namespace, local = name[1:].split('}', 1)
        return namespace, local
    return '', name


def validate_css(css):
    # Existing SVGs use CSS animations and local paint servers. Exclude imports,
    # escaped tokens and external resources, including inside inline style values.
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.DOTALL)
    if '\\' in css or re.search(r'(?i)expression\s*\(|-moz-binding|behavior\s*:', css):
        raise ValueError('unsafe SVG CSS')
    if any(rule.lower() not in ('media', 'keyframes') for rule in re.findall(r'@([\w-]+)', css)):
        raise ValueError('SVG CSS permits only media and keyframes rules')
    for match in re.finditer(r'(?i)url\s*\((.*?)\)', css, re.DOTALL):
        target = match.group(1).strip().strip('\'"')
        if not re.fullmatch(r'#[\w.:-]+', target):
            raise ValueError('SVG CSS URLs must be local #fragments')
    if re.search(r'(?i)url\s*\(', re.sub(r'(?i)url\s*\(.*?\)', '', css, flags=re.DOTALL)):
        raise ValueError('unfinished SVG CSS URL')


def validate_svg(path):
    source = path.read_text(encoding='utf-8')
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)', source, re.IGNORECASE):
        raise ValueError('SVG declarations and entities are not allowed')
    if re.search(r'<\?(?!xml\s)', source, re.IGNORECASE):
        raise ValueError('SVG processing instructions are not allowed')
    root = ET.fromstring(source)
    if root.tag != '{' + SVG_NS + '}svg':
        raise ValueError('SVG root must use the SVG namespace')
    for element in root.iter():
        namespace, tag = split_name(element.tag)
        if namespace != SVG_NS or tag not in SVG_TAGS:
            raise ValueError(f'SVG element {element.tag} is not allowed')
        if tag == 'style':
            validate_css(element.text or '')
        for name, value in element.attrib.items():
            namespace, attr = split_name(name)
            if attr.lower().startswith('on'):
                raise ValueError(f'SVG event attribute {attr} is not allowed')
            if namespace == XML_NS and attr == 'space':
                continue
            if namespace and not (namespace == XLINK_NS and attr == 'href'):
                raise ValueError(f'SVG attribute namespace {namespace} is not allowed')
            if attr not in SVG_ATTRIBUTES:
                raise ValueError(f'SVG attribute {attr} is not allowed')
            if attr == 'href':
                local = re.fullmatch(r'#[\w.:-]+', value)
                raster = tag == 'image' and re.fullmatch(r'data:image/(?:png|webp);base64,[A-Za-z0-9+/=\s]+', value)
                if not (local or raster):
                    raise ValueError('SVG href must be a #fragment or an embedded PNG/WebP image')
            elif attr == 'style':
                validate_css(value)
            elif '\\' in value or re.search(r'(?i)url\s*\(', value):
                validate_css(value)


def content_files(target):
    target = target.resolve()
    if target.is_file():
        return {target}
    files = set()
    if (target / 'data.js').is_file():
        unit = target.parent
        files.add(target / 'data.js')
        files.update(target.glob('*.svg'))
        for path in (unit / 'unit.json', unit / 'work' / target.name[:4] / 'maps.pins.json'):
            if path.is_file():
                files.add(path)
    elif (target / 'unit.json').is_file():
        files.add(target / 'unit.json')
        for chapter in target.glob('ch*/data.js'):
            files.update(content_files(chapter.parent))
        files.update(target.glob('work/ch*/maps.pins.json'))
    else:
        for manifest in target.glob('grade-*/*/*/unit.json'):
            files.update(content_files(manifest.parent))
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', type=Path, nargs='+')
    args = parser.parse_args(argv)
    files = set()
    for target in args.paths:
        found = content_files(target)
        if not found:
            parser.error(f'no content found at {target}')
        files.update(found)
    errors = []
    for path in sorted(files):
        try:
            if path.suffix == '.svg':
                validate_svg(path)
                continue
            if path.suffix == '.js':
                data = load_lesson(path)
                if not isinstance(data.get('panels'), list) or any(not isinstance(p, dict) for p in data['panels']):
                    raise ValueError('lesson.panels must be an array of objects')
            else:
                data = json.loads(path.read_text(encoding='utf-8'))
            if path.name == 'unit.json':
                if not isinstance(data, dict) or not isinstance(data.get('chapters'), list):
                    raise ValueError('unit.chapters must be an array of chapter objects')
                for index, chapter in enumerate(data['chapters']):
                    slug = chapter.get('slug') if isinstance(chapter, dict) else None
                    if not isinstance(slug, str) or not re.fullmatch(r'ch[0-9]{2}-[a-z0-9]+(?:-[a-z0-9]+)*', slug):
                        raise ValueError(f'$.chapters[{index}].slug must be a local chNN-slug directory name')
            rendered = manifest_strings(data) if path.name == 'unit.json' else strings(data)
            for field, value in rendered:
                try:
                    validate_fragment(value)
                except ValueError as exc:
                    errors.append(f'{path}:{field}: {exc}')
        except (OSError, ValueError, ET.ParseError) as exc:
            errors.append(f'{path}: {exc}')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    chapters = sum(p.name == 'data.js' for p in files)
    svgs = sum(p.suffix == '.svg' for p in files)
    print(f'validated {chapters} chapters, {len(files) - chapters - svgs} JSON files, {svgs} SVGs')
    return 0


if __name__ == '__main__':
    sys.exit(main())
