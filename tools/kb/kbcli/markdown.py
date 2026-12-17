"""离线页面共用的最小 Markdown 渲染。"""
import re

def _html_escape(s):
    return (str('' if s is None else s).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


_INLINE = re.compile(
    r'\x60([^\x60]+)\x60|\*\*([^*]+)\*\*|(?<!!)\[([^\]\n]+)\]\((https?://[^\s<>()]+)\)')


def _inline(s):
    """Support explicit web links, leaving images, untrusted schemes and code inert."""
    pieces, start = [], 0
    for match in _INLINE.finditer(s):
        pieces.append(_html_escape(s[start:match.start()]))
        code, bold, label, href = match.groups()
        if code:
            pieces.append('<code>' + _html_escape(code) + '</code>')
        elif bold:
            pieces.append('<strong>' + _html_escape(bold) + '</strong>')
        else:
            pieces.append('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>'.format(
                _html_escape(href), _html_escape(label)))
        start = match.end()
    return ''.join(pieces) + _html_escape(s[start:])


def render_md(text):
    if not text:
        return ''
    lines, out, i = text.split('\n'), [], 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('```'):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].startswith('```'):
                buf.append(_html_escape(lines[i])); i += 1
            i += 1
            out.append('<pre class="code"><code>%s</code></pre>' % '\n'.join(buf))
            continue
        m = re.match(r'^(#{1,4})\s+(.*)$', line)
        if m:
            lv = len(m.group(1))
            out.append('<h%d>%s</h%d>' % (lv, _inline(m.group(2)), lv)); i += 1; continue
        if line.strip().startswith('|') and i + 1 < len(lines) and re.match(r'^\|[\s:|-]+\|$', lines[i + 1].strip()):
            head = [c.strip() for c in line.strip().strip('|').split('|')]
            i += 2; rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
            t = ['<table><thead><tr>'] + ['<th>%s</th>' % _inline(c) for c in head] + ['</tr></thead><tbody>']
            for r in rows:
                t.append('<tr>' + ''.join('<td>%s</td>' % _inline(c) for c in r) + '</tr>')
            t.append('</tbody></table>'); out.append(''.join(t)); continue
        m = re.match(r'^\s*([-*]|\d+\.)\s+(.*)$', line)
        if m:
            ordered = m.group(1)[0].isdigit(); items = []
            while i < len(lines):
                mm = re.match(r'^\s*([-*]|\d+\.)\s+(.*)$', lines[i])
                if not mm: break
                items.append('<li>%s</li>' % _inline(mm.group(2))); i += 1
            tag = 'ol' if ordered else 'ul'
            out.append('<%s>%s</%s>' % (tag, ''.join(items), tag)); continue
        if not line.strip():
            i += 1; continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r'^(#{1,4}\s|```|\s*[-*]\s|\s*\d+\.\s|\|)', lines[i]):
            buf.append(_inline(lines[i].strip())); i += 1
        if not buf:
            buf.append(_inline(lines[i])); i += 1
        out.append('<p>%s</p>' % '<br>'.join(buf))
    return '\n'.join(out)
