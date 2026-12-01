#!/usr/bin/env python3
"""Тестовые архивы для приёма моделей поставщика (этап 3). Все модели и картинки ВЫДУМАНЫ здесь же
(простые коробки), настоящих файлов поставщика в тестах нет.
python3 make_test_archives.py <папка>
Создаёт:
  kollekcii.zip      3 коллекции (одна вложенная) × 5–10 моделей, текстуры в разном регистре и папках, конфликт имён,
                     картинка без привязки (для «Это текстура для…»), битые модели, мусорные файлы, опасные пути,
                     слишком глубокая папка; имена папок по-русски в кодировке Windows (CP866, без флага UTF-8)
  kollekcii_v2.zip   повторная загрузка: одна модель изменена, одна новая, остальные те же
  bez_tekstur.zip    коллекция без картинок (модели просят текстуры)
  bomba_razmer.zip   «бомба»: 6 файлов по 95 МБ нулей (сжатие в сотни раз), в сумме больше предела архива
  bomba_lozh.zip     «бомба» с ложным размером в оглавлении (записано 2 КБ, распаковывается 150 МБ) + 1 нормальная модель
"""
import io, os, random, struct, sys, zlib

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
PH = '0.35 0.56 0.88'      # цвет-заглушка «под текстурой», как у поставщика


def box(x0, y0, z0, x1, y1, z1, tex=None, color='0.7 0.7 0.7', name=''):
    p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 4, 7, 3), (1, 2, 6, 5), (3, 7, 6, 2), (0, 1, 5, 4)]
    pts = ', '.join('%.4f %.4f %.4f' % v for v in p)
    app = 'appearance Appearance { material Material { diffuseColor %s } %s }' % (PH if tex else color, 'texture ImageTexture { url "%s" }' % tex if tex else '')
    tc = ''
    if tex:   # UV «по метрам», как в файлах поставщика: по двум осям грани
        uv, ti = [], []
        for f in faces:
            a, b, c = p[f[0]], p[f[1]], p[f[2]]
            n = [abs((b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1])), abs((b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])), abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))]
            ax = n.index(max(n)); u, v = [(1, 2), (0, 2), (0, 1)][ax]
            ti.append([])
            for k in f:
                ti[-1].append(len(uv)); uv.append('%.4f %.4f' % (p[k][u], p[k][v]))
        tc = 'texCoord TextureCoordinate { point [ %s ] } texCoordIndex [ %s ]' % (', '.join(uv), ', '.join(' '.join(map(str, t)) + ' -1' for t in ti))
    idx = ', '.join(' '.join(map(str, f)) + ' -1' for f in faces)
    return 'DEF %s Shape { %s geometry IndexedFaceSet { coord Coordinate { point [ %s ] } coordIndex [ %s ] %s } }' % (name or 'S', app, pts, idx, tc)


def wrl(shapes, extra=''):
    return ('#VRML V2.0 utf8\n# выдуманная тестовая модель\nDEF _OutlineObject Transform { children [\n' + '\n'.join(shapes) +
            '\nShape { geometry IndexedLineSet { coord Coordinate { point [0 0 0, 1 0 0] } coordIndex [0 1 -1] } }\n] }\n' + extra).encode('utf-8')


def desk(w, d, h, tex, leg='panel'):
    t = 0.025; s = [box(-w / 2, h - t, -d / 2, w / 2, h, d / 2, tex, name='TOP')]
    s += [box(-w / 2, 0.01, -d / 2, -w / 2 + t, h - t, d / 2, tex, name='SIDE_L'), box(w / 2 - t, 0.01, -d / 2, w / 2, h - t, d / 2, tex, name='SIDE_R')]
    s += [box(-w / 2 + t, 0.3, -d / 2 + 0.05, w / 2 - t, h - t, -d / 2 + 0.068, tex, name='MODESTY')]
    for x in (-w / 2 + 0.012, w / 2 - 0.012):
        for z in (-d / 2 + 0.05, d / 2 - 0.05):
            s.append(box(x - 0.01, 0, z - 0.02, x + 0.01, 0.01, z + 0.02, color='0.1 0.1 0.1', name='FOOT'))
    return wrl(s)


def pedestal(w, d, h, tex, n=3, anim=False):
    t = 0.016; s = [box(-w / 2, 0.03, -d / 2, w / 2, h, d / 2 - 0.018, tex, name='BODY')]
    fh = (h - 0.03) / n
    for i in range(n):
        y0 = 0.03 + i * fh + 0.002
        s.append('DEF DRAWER%d Transform { children [ %s %s ] }' % (i, box(-w / 2 + 0.002, y0, d / 2 - 0.018, w / 2 - 0.002, y0 + fh - 0.004, d / 2, tex, name='FRONT%d' % i),
                                                               box(-0.05, y0 + fh - 0.04, d / 2, 0.05, y0 + fh - 0.028, d / 2 + 0.025, color='0.75 0.75 0.78', name='HANDLE%d' % i)))
    extra = 'DEF TS TouchSensor {}\nDEF PI PositionInterpolator { key [0 1] keyValue [0 0 0, 0 0 0.3] }\nROUTE TS.touchTime TO PI.set_fraction\n' if anim else ''
    return wrl(s, extra)


def cabinet(w, d, h, tex):
    s = [box(-w / 2, 0.0, -d / 2, w / 2, h, d / 2 - 0.018, tex, name='BODY')]
    s += [box(-w / 2 + 0.002, 0.06, d / 2 - 0.018, -0.002, h - 0.002, d / 2, tex, name='DOOR_L'), box(0.002, 0.06, d / 2 - 0.018, w / 2 - 0.002, h - 0.002, d / 2, tex, name='DOOR_R')]
    s += [box(-0.03, h / 2 - 0.08, d / 2, -0.018, h / 2 + 0.08, d / 2 + 0.025, color='0.75 0.75 0.78', name='H1'), box(0.018, h / 2 - 0.08, d / 2, 0.03, h / 2 + 0.08, d / 2 + 0.025, color='0.75 0.75 0.78', name='H2')]
    return wrl(s)


def wood_jpg(seed, base, size=(512, 620), fmt='JPEG'):
    from PIL import Image, ImageFilter
    r = random.Random(seed); w, h = size; im = Image.new('RGB', (w, h)); px = im.load()
    lines = [r.uniform(0, w) for _ in range(40)]
    for x in range(w):
        k = sum(1 for L in lines if abs(L - x) < 1.5)
        for y in range(h):
            c = [max(0, min(255, int(b - 26 * k + r.uniform(-6, 6)))) for b in base]; px[x, y] = tuple(c)
    im = im.filter(ImageFilter.GaussianBlur(0.6)); b = io.BytesIO(); im.save(b, fmt, **({'quality': 92} if fmt == 'JPEG' else {})); return b.getvalue()


# ---------- свой писатель zip: нужен для имён в CP866 без флага UTF-8 и для «бомбы» с ложным размером ----------
class Zip:
    def __init__(self): self.buf = io.BytesIO(); self.cd = []

    def add(self, name, data, enc='utf-8', lie=None, store=False):
        nb = name.encode(enc); flag = 0x800 if enc == 'utf-8' and any(ord(c) > 127 for c in name) else 0
        comp = data if store else zlib.compress(data, 9)[2:-4]; method = 0 if store else 8
        crc = zlib.crc32(data) & 0xffffffff; usize = lie if lie is not None else len(data)
        off = self.buf.tell()
        self.buf.write(struct.pack('<IHHHHHIIIHH', 0x04034b50, 20, flag, method, 0, 0x21, crc, len(comp), usize, len(nb), 0) + nb + comp)
        self.cd.append(struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, 20, 20, flag, method, 0, 0x21, crc, len(comp), usize, len(nb), 0, 0, 0, 0, 0, off) + nb)

    def add_stream_zeros(self, name, n):          # большой файл из нулей, сжатый по частям (не держим в памяти)
        co = zlib.compressobj(9, zlib.DEFLATED, -15); comp = bytearray(); crc = 0; z = bytes(1 << 20)
        for _ in range(n >> 20): comp += co.compress(z); crc = zlib.crc32(z, crc)
        comp += co.flush(); nb = name.encode(); off = self.buf.tell()
        self.buf.write(struct.pack('<IHHHHHIIIHH', 0x04034b50, 20, 0, 8, 0, 0x21, crc & 0xffffffff, len(comp), n, len(nb), 0) + nb + comp)
        self.cd.append(struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, 20, 20, 0, 8, 0, 0x21, crc & 0xffffffff, len(comp), n, len(nb), 0, 0, 0, 0, 0, off) + nb)

    def save(self, path):
        cdo = self.buf.tell(); cd = b''.join(self.cd); self.buf.write(cd)
        self.buf.write(struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, len(self.cd), len(self.cd), len(cd), cdo, 0))
        open(path, 'wb').write(self.buf.getvalue()); print(path, len(self.buf.getvalue()), 'байт,', len(self.cd), 'файлов')


def gzip_bytes(b):
    import gzip as G
    return G.compress(b, mtime=0)


OAK = wood_jpg(1, (214, 182, 140)); OAK2 = wood_jpg(2, (200, 170, 130)); WAL = wood_jpg(3, (120, 84, 55), fmt='PNG')
GREY = wood_jpg(4, (190, 190, 192), size=(256, 256), fmt='BMP'); BUK = wood_jpg(5, (232, 214, 190), size=(1000, 1208))


def build(v2=False):
    z = Zip(); A = 'Офис Альфа'; B = 'Бета'; G = 'Гамма'; enc = 'cp866'
    # Альфа: модели просят «oak_light.jpg», картинка лежит в подпапке tex с другим регистром
    z.add(A + '/tex/Oak_Light.JPG', OAK, enc)
    for i, (w, d) in enumerate([(1200, 600), (1400, 700), (1600, 800), (1800, 900)]):
        z.add(A + '/ALFA_ST_%d.wrl' % w, desk(w / 1000, d / 1000, 0.75, '../personal/oak_light.jpg' if not (v2 and w == 1400) else '../personal/OAK_LIGHT.JPG'), enc)
    z.add(A + '/ALFA_ST_1400_KOPIA.wrl.gz', gzip_bytes(desk(1.4, 0.7, 0.75, '../personal/oak_light.jpg')), enc)
    # вложенная коллекция Альфа / Тумбы: тумбы с ящиками (анимация в файле есть, скриптов нет)
    for n in (2, 3, 4):
        z.add(A + '/Тумбы/ALFA_TB_%dY.WRL' % n, pedestal(0.42, 0.5, 0.6 if n < 4 else 0.72, 'oak_light.JPG', n, anim=True), enc)
    if v2:
        z.add(A + '/Тумбы/ALFA_TB_5Y.WRL', pedestal(0.42, 0.5, 0.75, 'oak_light.JPG', 5), enc)   # новая модель
    # Бета: орех в общей папке textures в корне архива (PNG вместо JPG в имени), серый BMP рядом с моделью; конфликт: свой Oak_Light с другим содержимым
    z.add('textures/Walnut.png', WAL, enc)
    z.add(B + '/grey.bmp', GREY, enc)
    z.add(B + '/sub/Oak_Light.jpg', OAK2, enc)
    for i in range(6):
        w = 0.8 + 0.2 * i
        if i % 3 == 0: z.add(B + '/BETA_SH_%02d.wrl' % i, cabinet(w, 0.45, 1.9, 'walnut.JPG'), enc)
        elif i % 3 == 1: z.add(B + '/BETA_ST_%02d.wrl' % i, desk(w + 0.4, 0.7, 0.75, 'GREY.bmp'), enc)
        else: z.add(B + '/sub/BETA_TB_%02d.wrl' % i, pedestal(0.4, 0.45, 0.6, 'oak_light.jpg', 3), enc)
    # Гамма: просят «buk.JPG», а в архиве картинка называется иначе (для ручной привязки)
    z.add(G + '/buk_gamma_new2.jpg', BUK, 'utf-8')
    for i in range(7):
        z.add(G + '/GAMMA_%d.wrl' % (i + 1), (desk(1.2 + 0.1 * i, 0.6, 0.75, 'buk.JPG') if i < 4 else cabinet(0.9, 0.42, 0.8 + 0.3 * i, 'buk.JPG')), 'utf-8')
    # битые модели, мусор, опасные пути, глубокая папка
    z.add(G + '/GAMMA_BITAYA.wrl', b'#VRML V2.0 utf8\nShape { geometry IndexedFaceSet { coord Coordinate { point [ 0 0 0, 1 0 0 ] } coordIndex [ 0 1 7 -1 ] } }', 'utf-8')
    z.add(G + '/GAMMA_NE_VRML.wrl', 'это не модель, а текст'.encode(), 'utf-8')
    z.add(G + '/obrezan.wrl.gz', gzip_bytes(desk(1.2, 0.6, 0.75, None))[:60], 'utf-8')
    z.add('readme.txt', b'junk', 'utf-8'); z.add('Thumbs.db', b'junk', 'utf-8'); z.add('__MACOSX/' + A + '/._ALFA_ST_1200.wrl', b'junk', 'utf-8')
    z.add('setup.exe', b'MZ junk', 'utf-8'); z.add('../vne_arhiva.wrl', desk(1, 0.5, 0.75, None), 'utf-8')
    z.add('/abs/path.wrl', desk(1, 0.5, 0.75, None), 'utf-8')
    z.add('a/b/c/d/e/f/g/h/i/j/gluboko.wrl', desk(1, 0.5, 0.75, None), 'utf-8')
    return z


build().save(os.path.join(OUT, 'kollekcii.zip'))
build(True).save(os.path.join(OUT, 'kollekcii_v2.zip'))
z = Zip()
for i in range(5): z.add('Дельта/DELTA_%d.wrl' % (i + 1), desk(1.2 + 0.2 * i, 0.7, 0.75, 'dub_sonoma.jpg'), 'utf-8')
z.save(os.path.join(OUT, 'bez_tekstur.zip'))
z = Zip()
for i in range(6): z.add_stream_zeros('bomba/nuli_%d.wrl' % i, 95 << 20)
z.save(os.path.join(OUT, 'bomba_razmer.zip'))
z = Zip(); co = zlib.compressobj(9, zlib.DEFLATED, -15); comp = bytearray(); chunk = b'#VRML V2.0 utf8\n' + bytes(1 << 20)
for _ in range(150): comp += co.compress(chunk)
comp += co.flush()
nb = 'lozh/LOZH.wrl'.encode(); off = z.buf.tell()
z.buf.write(struct.pack('<IHHHHHIIIHH', 0x04034b50, 20, 0, 8, 0, 0x21, 0, len(comp), 2048, len(nb), 0) + nb + comp)
z.cd.append(struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, 20, 20, 0, 8, 0, 0x21, 0, len(comp), 2048, len(nb), 0, 0, 0, 0, 0, off) + nb)
z.add('lozh/NORMALNAYA.wrl', desk(1.2, 0.6, 0.75, None))
z.save(os.path.join(OUT, 'bomba_lozh.zip'))
