// Render frames of main.mjs in headless Chrome and save them as PNG. No window is opened.
import { createServer } from 'node:http';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright-core';

const { values } = parseArgs({ options: {
  effect: { type: 'string', default: 'arc' }, out: { type: 'string', default: 'out/arc' },
  frames: { type: 'string', default: '36' }, fps: { type: 'string', default: '24' },
  width: { type: 'string', default: '960' }, height: { type: 'string', default: '540' },
  channel: { type: 'string', default: 'chrome' },
} });

const root = resolve(fileURLToPath(new URL('.', import.meta.url)));
const types = { '.html': 'text/html', '.mjs': 'text/javascript', '.js': 'text/javascript' };
const server = createServer(async (request, response) => {
  const path = normalize(join(root, decodeURIComponent(new URL(request.url, 'http://x').pathname)));
  try {
    if (!path.startsWith(root + sep)) throw new Error('outside root');
    const body = await readFile(path);
    response.writeHead(200, { 'content-type': types[extname(path)] || 'application/octet-stream' });
    response.end(body);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));

const width = Number(values.width), height = Number(values.height);
const browser = await chromium.launch({ channel: values.channel, headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });   // CPU GL: same pixels everywhere
try {
  const page = await browser.newPage({ viewport: { width, height } });
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') problems.push(message.text()); });
  await page.goto(`http://127.0.0.1:${server.address().port}/index.html?effect=${values.effect}&w=${width}&h=${height}`);
  await page.waitForFunction(() => window.ready === true, undefined, { timeout: 60000 }).catch((error) => {
    throw new Error(`page did not start: ${problems.join('; ') || error.message}`);
  });
  await mkdir(values.out, { recursive: true });
  for (let i = 0; i < Number(values.frames); i++) {
    const data = await page.evaluate((t) => {
      window.renderAt(t);
      return document.querySelector('canvas').toDataURL('image/png');
    }, i / Number(values.fps));
    await writeFile(join(values.out, `frame_${String(i).padStart(4, '0')}.png`),
      Buffer.from(data.split(',')[1], 'base64'));
  }
  if (problems.length) throw new Error(problems.join('; '));
  console.log(`${values.out}: ${values.frames} frames at ${width}x${height}`);
} finally {
  await browser.close();
  server.close();
}
