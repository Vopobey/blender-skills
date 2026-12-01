/* Чтение .zip в браузере без внешних библиотек (распаковка встроена в браузер: DecompressionStream 'deflate-raw').
 * Архив не грузится в память целиком: читается оглавление в конце файла, затем нужные файлы по одному.
 * Защита: число файлов, общий распакованный размер, глубина папок, без «..» и абсолютных путей, только разрешённые расширения,
 * проверка «бомбы» (степень сжатия и фактический размер при распаковке), зашифрованные архивы и zip64 не принимаются.
 *   const z = await WRLZIP.open(file, {maxFiles, maxTotal, maxDepth, allow:/\.(wrl|gz|jpe?g|png|bmp)$/i});
 *   z.entries -> [{path, dir, name, size, csize, method}],  z.skipped -> [{path, why}]
 *   const u8 = await z.read(entry, maxBytes);
 */
(function (root) {
  'use strict';
  const LIM = { maxFiles: 2000, maxTotal: 500 * 1048576, maxDepth: 8, maxEntry: 96 * 1048576, maxRatio: 200 };
  // кодовая страница 866 (так «Сжатая ZIP-папка» Windows записывает русские имена без флага UTF-8)
  const CP866 = 'АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдежзийклмнопрстуфхцчшщъыьэюя';
  function dec866(u8) { let s = ''; for (const b of u8) { if (b < 128) s += String.fromCharCode(b); else if (b < 176) s += CP866[b - 128]; else if (b >= 224 && b < 240) s += CP866[b - 224 + 48]; else if (b === 240) s += 'Ё'; else if (b === 241) s += 'ё'; else s += '_'; } return s; }
  const decName = (u8, utf) => { if (utf) return new TextDecoder('utf-8').decode(u8); try { return new TextDecoder('utf-8', { fatal: true }).decode(u8); } catch (_) { return dec866(u8); } };
  const rd = async (file, a, b) => new Uint8Array(await file.slice(a, b).arrayBuffer());

  async function open(file, opt) {
    const L = Object.assign({}, LIM, opt || {});
    const size = file.size; if (size < 22) throw new Error('это не zip-архив (файл слишком мал)');
    const tailLen = Math.min(size, 65557); const tail = await rd(file, size - tailLen, size); const tv = new DataView(tail.buffer);
    let e = -1; for (let i = tail.length - 22; i >= 0; i--) { if (tv.getUint32(i, true) === 0x06054b50) { e = i; break; } }
    if (e < 0) throw new Error('это не zip-архив или архив повреждён (нет оглавления)');
    const count = tv.getUint16(e + 10, true), cdSize = tv.getUint32(e + 12, true), cdOff = tv.getUint32(e + 16, true);
    if (count === 0xffff || cdOff === 0xffffffff) throw new Error('архив в формате zip64 (больше 4 ГБ или 65 тысяч файлов): перепакуйте частями');
    if (count > L.maxFiles) throw new Error('в архиве ' + count + ' файлов, можно не больше ' + L.maxFiles + ': разбейте на несколько архивов');
    if (cdOff + cdSize > size) throw new Error('архив повреждён (оглавление за концом файла)');
    const cd = await rd(file, cdOff, cdOff + cdSize); const v = new DataView(cd.buffer);
    const entries = [], skipped = []; let p = 0, total = 0;
    for (let i = 0; i < count; i++) {
      if (p + 46 > cd.length || v.getUint32(p, true) !== 0x02014b50) throw new Error('архив повреждён (оглавление)');
      const flags = v.getUint16(p + 8, true), method = v.getUint16(p + 10, true), csize = v.getUint32(p + 20, true), usize = v.getUint32(p + 24, true);
      const nl = v.getUint16(p + 28, true), xl = v.getUint16(p + 30, true), cl = v.getUint16(p + 32, true), loc = v.getUint32(p + 42, true);
      let path = decName(cd.subarray(p + 46, p + 46 + nl), flags & 0x800).replace(/\\/g, '/'); p += 46 + nl + xl + cl;
      if (path.endsWith('/')) continue;                                     // папка
      const segs = path.split('/').filter((s) => s !== '' && s !== '.');
      const bad = path.startsWith('/') || /^[a-z]:/i.test(path) || segs.includes('..');
      const name = segs[segs.length - 1] || '';
      if (/^__MACOSX$/.test(segs[0]) || /^\._/.test(name) || /^(thumbs\.db|desktop\.ini|\.ds_store)$/i.test(name)) { skipped.push({ path, why: 'служебный файл' }); continue; }
      if (bad) { skipped.push({ path, why: 'опасный путь (выход из папки)' }); continue; }
      if (segs.length - 1 > L.maxDepth) { skipped.push({ path, why: 'слишком глубоко во вложенных папках (больше ' + L.maxDepth + ')' }); continue; }
      if (!L.allow.test(name)) { skipped.push({ path, why: 'не модель и не картинка' }); continue; }
      if (flags & 1) { skipped.push({ path, why: 'файл зашифрован паролем' }); continue; }
      if (method !== 0 && method !== 8) { skipped.push({ path, why: 'неизвестный способ сжатия (' + method + '): перепакуйте обычным zip' }); continue; }
      if (usize === 0xffffffff || csize === 0xffffffff) { skipped.push({ path, why: 'файл больше 4 ГБ' }); continue; }
      if (usize > L.maxEntry) { skipped.push({ path, why: 'после распаковки больше ' + Math.round(L.maxEntry / 1048576) + ' МБ' }); continue; }
      if (csize > 0 && usize / csize > L.maxRatio && usize > 10 * 1048576) { skipped.push({ path, why: 'подозрительно сильно сжат (похоже на «бомбу»)' }); continue; }
      total += usize; if (total > L.maxTotal) throw new Error('после распаковки архив больше ' + Math.round(L.maxTotal / 1048576) + ' МБ: похоже на «бомбу» или слишком большой архив, разбейте на части');
      entries.push({ path: segs.join('/'), dir: segs.slice(0, -1).join('/'), name, size: usize, csize, method, loc });
    }
    let used = 0;
    async function read(en, max) {
      const h = await rd(file, en.loc, en.loc + 30); const hv = new DataView(h.buffer);
      if (hv.getUint32(0, true) !== 0x04034b50) throw new Error('архив повреждён (' + en.name + ')');
      const start = en.loc + 30 + hv.getUint16(26, true) + hv.getUint16(28, true);
      const raw = await rd(file, start, start + en.csize); const lim = Math.min(max || L.maxEntry, en.size + 1);
      let out;
      if (en.method === 0) out = raw;
      else {
        const r = new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader(); const ch = []; let n = 0;
        try { for (;;) { const { done, value } = await r.read(); if (done) break; n += value.byteLength; if (n > lim) { try { r.cancel(); } catch (_) { } throw new Error('распаковывается больше, чем записано в архиве: похоже на «бомбу»'); } ch.push(value); } }
        catch (err) { throw new Error(/бомб/.test(err.message) ? err.message : 'не распаковывается (' + en.name + '): архив повреждён'); }
        out = new Uint8Array(n); let o = 0; for (const c of ch) { out.set(c, o); o += c.byteLength; }
      }
      used += out.byteLength; if (used > L.maxTotal) throw new Error('распаковано больше ' + Math.round(L.maxTotal / 1048576) + ' МБ: остановлено');
      return out;
    }
    return { entries, skipped, read, total };
  }
  const WRLZIP = { open, LIM };
  if (typeof module !== 'undefined' && module.exports) module.exports = WRLZIP; else root.WRLZIP = WRLZIP;
})(typeof self !== 'undefined' ? self : this);
