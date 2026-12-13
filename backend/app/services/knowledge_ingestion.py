"""Bounded local extraction; documents cannot run macros or fetch remote resources."""
import base64
import hashlib
from io import BytesIO
from pathlib import PurePath
import re
from xml.etree import ElementTree
from zipfile import ZipFile

MAX_FILE = 3 * 1024 * 1024
MAX_TEXT = 80000


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def extract(filename: str, encoded: str) -> tuple[list[tuple[str, str]], str]:
    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception:
        raise ValueError('文件编码不正确。') from None
    if not raw or len(raw) > MAX_FILE:
        raise ValueError('文件为空或超过 3MB。')
    suffix = PurePath(filename.lower()).suffix
    try:
        if suffix in {'.txt', '.md'}:
            pages = [('正文', raw.decode('utf-8-sig'))]
        elif suffix == '.docx':
            with ZipFile(BytesIO(raw)) as archive:
                infos = archive.infolist()
                if len(infos) > 500 or sum(i.file_size for i in infos) > 8 * 1024 * 1024:
                    raise ValueError('Word 文件解压体积过大。')
                if any('vbaProject' in i.filename or i.flag_bits & 1 for i in infos):
                    raise ValueError('不支持带宏或加密的 Word 文件。')
                xml = archive.read('word/document.xml')
                if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:
                    raise ValueError('Word 文件包含不支持的 XML 声明。')
                tree = ElementTree.fromstring(xml)
                namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                text = '\n'.join(''.join(p.itertext()) for p in tree.findall('.//w:p', namespace))
                pages = [('Word 段落', text)]
        elif suffix == '.pdf':
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(raw), strict=True)
            if reader.is_encrypted or len(reader.pages) > 80:
                raise ValueError('不支持加密或超过 80 页的 PDF。')
            pages = []
            total = 0
            for number, page in enumerate(reader.pages, 1):
                text = page.extract_text() or ''
                total += len(text)
                if total > MAX_TEXT:
                    raise ValueError('提取文字超过 80000 字，请拆分资料。')
                pages.append((f'PDF 第 {number} 页', text))
        else:
            raise ValueError('仅支持 UTF-8 TXT、Markdown、DOCX 和文本型 PDF。')
    except ValueError:
        raise
    except Exception:
        raise ValueError('无法提取文件，请检查格式；扫描件需先完成文字识别。') from None
    pages = [(anchor, text.replace('\x00', '').strip()) for anchor, text in pages if text.strip()]
    if sum(len(text) for _, text in pages) > MAX_TEXT:
        raise ValueError('提取文字超过 80000 字，请拆分资料。')
    if sum(len(text) for _, text in pages) < 20:
        raise ValueError('未提取到足够文字；扫描件需先识别，不能发布空资料。')
    return pages, suffix.lstrip('.')


HEADING = re.compile(r'(?m)^(?:#{1,6}[ \t]+[^\n]+|第[一二三四五六七八九十百\d]+[章节篇][^\n]{0,60}|[一二三四五六七八九十]+、[^\n。！？]{1,50})[ \t]*$')
SENTENCE = re.compile(r'[。！？!?][”’」』]?|\.(?=\s)|\n+')
TOPICS = (
    ('烟气', '浓烟', '门洞', '房门', '玄关'), ('水源', '供水', '水带', '喷水'),
    ('清点', '到场', '集合', '缺员'), ('岗位', '值守', '护送', '接应', '会合'),
    ('电话', '敲门', '通知', '广播', '联系'), ('道路', '车道', '封路', '车辆', '路段'),
    ('断气', '燃气', '阀门'), ('电池', '充电', '断电'), ('复盘', '评分', '归档', '档案'),
)


def _features(text):
    words = {part[i:i+2] for part in re.findall(r'[\u4e00-\u9fff]+', text) for i in range(len(part)-1)}
    words.update(re.findall(r'[a-z0-9_]+', text.lower()))
    topics = {i for i, group in enumerate(TOPICS) if any(key in text for key in group)}
    return words, topics


def _units(section):
    start = 0
    for match in SENTENCE.finditer(section):
        end = match.end()
        if end > start:
            yield section[start:end]
        start = end
    if start < len(section):
        yield section[start:]


def _passages(section):
    """Detect topic drift without sending draft text to an embedding provider."""
    buffer = ''
    words, topics = set(), set()
    for unit in _units(section):
        if not unit.strip():
            buffer += unit
            continue
        current, cues = _features(unit)
        similarity = len(words & current) / max(1, (len(words) * len(current)) ** .5)
        boundary = (len(buffer.strip()) >= 40 and buffer.endswith('\n\n') and similarity < .12
                    and not topics & cues)
        drift = (len(buffer) >= 90 and cues and topics and not topics & cues and similarity < .06)
        continuation = unit.lstrip().startswith(('否则', '但是', '同时', '因此', '其中', '只有', '此时', '如未', '若未'))
        if buffer.strip() and (len(buffer + unit) > 700 or
                (not continuation and (boundary or drift or len(buffer) >= 440 and similarity < .08))):
            yield buffer.strip()
            buffer = ''
            words, topics = set(), set()
        # Hard cuts are reserved for overlong sentences or unpunctuated input.
        while len(unit) > 700:
            cut = max(unit.rfind(mark, 300, 700) for mark in '，；,; ') + 1 or 700
            if unit[:cut].strip():
                yield unit[:cut].strip()
            unit = unit[cut:]
        buffer += unit
        words.update(current)
        topics.update(cues)
    if buffer.strip():
        yield buffer.strip()


def chunks(pages: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Page → section → cohesive passages. Headings remain in the cited text."""
    result = []
    for anchor, text in pages:
        text = re.sub(r'\n{3,}', '\n\n', text.replace('\r\n', '\n')).strip()
        headings = {m.start(): m.group().lstrip('#').strip() for m in HEADING.finditer(text)}
        starts = sorted({0, *headings})
        number = 0
        for start, end in zip(starts, starts[1:] + [len(text)]):
            heading = headings.get(start, '')
            label = f'{anchor[:85]} · {heading[:90]}' if heading else anchor[:175]
            for part in _passages(text[start:end].strip()):
                number += 1
                result.append((f'{label} · 段 {number}', part))
    return result
