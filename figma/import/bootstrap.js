const out = [];
for (const page of figma.root.children) if (page.name === 'Jobs') await page.loadAsync();  // the pictures that carry the jobs live there
for (const hash of ['HASH']) {
  const b = await figma.getImageByHash(hash).getBytesAsync(), z = new Uint8Array(b.length), raw = new Uint8Array(b.length);
  let p = 8, n, size = 0, q = 2, end = 0, last, d = 0, s = '';
  for (; p < b.length; p += 12 + n) { n = (b[p] << 24 | b[p + 1] << 16 | b[p + 2] << 8 | b[p + 3]) >>> 0; if (b[p + 4] === 73 && b[p + 5] === 68) { z.set(b.subarray(p + 8, p + 8 + n), size); size += n; } }
  do { last = z[q] & 1; n = z[q + 1] | z[q + 2] << 8; raw.set(z.subarray(q + 5, q + 5 + n), end); end += n; q += 5 + n; } while (!last);
  const data = new Uint8Array(end); for (let y = 0; y < end; y += 769) { data.set(raw.subarray(y + 1, y + 769), d); d += 768; }
  n = (data[0] << 24 | data[1] << 16 | data[2] << 8 | data[3]) >>> 0;
  for (let i = 4; i < 4 + n; i += 8192) s += String.fromCharCode(...data.subarray(i, Math.min(i + 8192, 4 + n)));
  const job = JSON.parse(decodeURIComponent(escape(s))), G = eval(job.builder);
  out.push(await new Function('job', 'G', 'return (async () => {' + job.run + '})()')(job, G));
}
return out;
