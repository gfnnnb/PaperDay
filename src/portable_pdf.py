"""PDFium reader and local PDF output for the bundled editions.

The layout scanner uses points relative to the visible top left. Normalize
coordinates once, including crop and rotation, before handing them to the Skill.
"""
from functools import cached_property
import io
import math
from pathlib import Path
from threading import RLock

import pypdfium2 as pdfium
from pypdfium2 import raw
from sources import UserError

# PDFium's library is process-global, even for unrelated documents. Hold this
# lock only during PDFium operations, never while waiting for Codex or printing.
_lock = RLock()
PDF_PERM_COPY = 1 << 4
TEXTFLAGS_DICT = TEXT_PRESERVE_IMAGES = 0
csGRAY = 'L'


class Rect:
    def __init__(self, *coords):
        vals = coords[0] if len(coords) == 1 else coords
        self.x0, self.y0, self.x1, self.y1 = vals if len(coords) else (0, 0, 0, 0)

    def __iter__(self):
        return iter((self.x0, self.y0, self.x1, self.y1))

    @property
    def width(self):
        return max(0, self.x1-self.x0)

    @property
    def height(self):
        return max(0, self.y1-self.y0)

    @property
    def is_empty(self):
        return not (self.width and self.height)

    def get_area(self):
        return self.width * self.height

    def __bool__(self):
        return not self.is_empty

    def __add__(self, offsets):
        return Rect(*(v+d for v,d in zip(self, offsets)))

    def __and__(self, other):
        return Rect(max(self.x0,other.x0),max(self.y0,other.y0),
                    min(self.x1,other.x1),min(self.y1,other.y1))

    def __or__(self, other):
        if self.is_empty:
            return Rect(other)
        if other.is_empty:
            return Rect(self)
        return Rect(min(self.x0,other.x0),min(self.y0,other.y0),
                    max(self.x1,other.x1),max(self.y1,other.y1))

    def __mul__(self, matrix):
        if matrix != 1:
            return NotImplemented
        return Rect(self)

    def intersects(self, other):
        return bool(self & other)

    def contains(self, other):
        return (self.x0 <= other.x0 and self.y0 <= other.y0
                and self.x1 >= other.x1 and self.y1 >= other.y1)


class _Pixmap:
    def __init__(self, image, x, y):
        self.image, self.x, self.y = image, x, y
        self.width, self.height = image.size

    @property
    def samples(self):
        return self.image.tobytes()

    def save(self, path):
        self.image.save(path)


def _layout(source, pages):
    # Collect only the line spans and geometry used by the scanner. Discard
    # per-character objects after each page to keep large papers manageable.
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LAParams, LTChar, LTCurve, LTImage, LTTextLine
    # A 90°/270° page rotation turns horizontal labels into vertical runs.
    # Keep the run intact so figure captions don't split into single letters.
    params = LAParams(char_margin=1.5, line_margin=.35, boxes_flow=None, all_texts=True,
                      detect_vertical=True)
    result = []
    for index, layout in enumerate(extract_pages(source, laparams=params)):
        page = pages[index]
        dx, dy = page.offset
        lines, images, paths = [], [], []

        def collect(obj):
            left, bottom, right, top = obj.bbox
            r = Rect(left-dx, layout.height-top-dy, right-dx, layout.height-bottom-dy)
            if isinstance(obj, LTTextLine):
                spans = []
                for c in obj:
                    if isinstance(c, LTChar):
                        vertical = abs(c.matrix[1]) > abs(c.matrix[0])
                        name, size = str(c.fontname), round(c.width if vertical else c.size, 2)
                        if not spans or (spans[-1]['font'],spans[-1]['size']) != (name,size):
                            spans.append(dict(text='', font=name, size=size,
                                              flags=16 if 'bold' in name.lower() else 0))
                    if spans:
                        spans[-1]['text'] += c.get_text().rstrip('\r\n')
                if spans and r.intersects(page.rect):
                    lines.append(dict(bbox=tuple(r),spans=spans))
            elif isinstance(obj, LTImage):
                w,h = obj.srcsize
                if r.intersects(page.rect):
                    images.append(dict(bbox=tuple(r),width=w,height=h))
            elif isinstance(obj, LTCurve):
                paths.append(dict(rect=r))
            elif hasattr(obj, '__iter__'):
                for child in obj:
                    collect(child)
        collect(layout)
        result.append((dict(blocks=[dict(type=0, lines=lines)]),images,paths))
    if len(result) != len(pages):
        raise UserError('原文页数与版面解析结果不一致，请换一份 PDF。')
    return result


class Page:
    # Geometry and raster coordinates already include display rotation.
    rotation_matrix = derotation_matrix = 1

    def __init__(self, doc, number):
        self.doc, self.number = doc, number
        with _lock:
            page = doc.reader[number]
            try:
                self.rect = Rect(0,0,*page.get_size())
                l,b,r,t = page.get_mediabox()
                x,y,w,h = page.get_bbox()
                self.offset = {0:(x-l,t-h),90:(y-b,x-l),
                               180:(r-w,y-b),270:(t-h,r-w)}[page.get_rotation()]
            finally:
                page.close()

    def get_text(self, mode='text', flags=None):
        if mode == 'dict':
            return self.doc.layout[self.number][0]
        with _lock:
            page = self.doc.reader[self.number]
            try:
                text = page.get_textpage()
                try:
                    return text.get_text_bounded().replace('\r\n','\n')
                finally:
                    text.close()
            finally:
                page.close()

    def get_image_info(self):
        return self.doc.layout[self.number][1]

    def get_drawings(self):
        return self.doc.layout[self.number][2]

    def get_pixmap(self, *, clip, dpi=72, colorspace=None, alpha=False):
        area = clip & self.rect
        scale = dpi / 72
        if not area or scale <= 0 or area.get_area()*scale*scale > 24000000:
            raise UserError('插图尺寸异常，无法安全提取，请检查原文。')
        x,y = math.floor(area.x0*scale), math.floor(area.y0*scale)
        crop = (x/scale, math.floor((self.rect.height-area.y1)*scale)/scale,
                math.floor((self.rect.width-area.x1)*scale)/scale, y/scale)
        with _lock:
            page = self.doc.reader[self.number]
            try:
                bitmap = page.render(scale=scale, crop=crop, grayscale=colorspace==csGRAY)
                try:
                    return _Pixmap(bitmap.to_pil().copy(), x, y)
                finally:
                    bitmap.close()
            finally:
                page.close()


class Document:
    is_pdf = True
    needs_pass = False
    reader = None
    writer = None

    def __init__(self, path=None, *, stream=None, filetype='pdf'):
        self.name = str(path) if path is not None else ''
        self.source = Path(path) if path is not None else stream
        self._pages = {}
        if self.source is None:
            from pypdf import PdfWriter
            self.writer = PdfWriter()
            return
        with _lock:
            try:
                self.reader = pdfium.PdfDocument(self.source)
            except pdfium.PdfiumError as e:
                if getattr(e, 'err_code', None) == raw.FPDF_ERR_PASSWORD:
                    raise UserError('请先解锁 PDF 文档。') from e
                raise
            try:
                self.page_count = len(self.reader)
                self.permissions = raw.FPDF_GetDocUserPermissions(self.reader)
                self.metadata = {k.lower():v for k,v in self.reader.get_metadata_dict().items()}
            except Exception:
                self.close()
                raise

    def __len__(self):
        return self.page_count if self.reader is not None else len(self.writer.pages)

    def __getitem__(self, index):
        if index < 0:
            index += len(self)
        if not 0 <= index < len(self):
            raise IndexError(index)
        if index not in self._pages:
            self._pages[index] = Page(self, index)
        return self._pages[index]

    @cached_property
    def layout(self):
        data = io.BytesIO(self.source) if isinstance(self.source,bytes) else self.source
        return _layout(data, self)

    def get_toc(self):
        entries = []
        with _lock:
            for item in self.reader.get_toc():
                dest = item.get_dest()
                index = dest.get_index() if dest else None
                if index is not None:
                    entries.append([item.level+1,item.get_title(),index+1])
        return entries

    def insert_pdf(self, src):
        source = io.BytesIO(src.source) if isinstance(src.source,bytes) else src.source
        self.writer.append(source, import_outline=False)

    def set_toc(self, entries):
        parents = {}
        for level,title,page in entries:
            parent = parents.get(level-1)
            parents[level] = self.writer.add_outline_item(title=title, page_number=page-1, parent=parent)

    def set_metadata(self, fields):
        self.writer.add_metadata({'/'+key.capitalize():value for key,value in fields.items()})

    def save(self, path, **kwargs):
        self.writer.write(str(path))

    def close(self):
        with _lock:
            if self.reader is not None:
                self.reader.close()
                self.reader = None
            if self.writer is not None:
                self.writer.close()
                self.writer = None
            self._pages.clear()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


open = Document
