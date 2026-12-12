import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const require = createRequire(import.meta.url);
const browser = await require('puppeteer-core').launch({
  executablePath: process.env.HYPERFRAMES_BROWSER_PATH, headless:'shell',
  args: process.env.AMS_CONTAINER_CHROME === '1' ? ['--enable-unsafe-swiftshader', '--no-sandbox'] : []
});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('http://127.0.0.1:8765');
  const canvas = await page.$('canvas');
  const open = async path => {
    await (await page.$('#file')).uploadFile(path);
    await page.waitForSelector('#file:enabled', {timeout:15000});
    const status = await page.$eval('#info', n => n.textContent);
    console.log(status);
    assert.match(status, /triangles/);
    return status;
  };
  const animate = async path => {
    const first = await canvas.screenshot();
    await page.click('#play');
    await page.waitForFunction(() => document.querySelector('[type=range]').valueAsNumber > .32);
    await page.click('#play');
    const second = await canvas.screenshot({path});
    assert(!first.equals(second), 'Animation produced identical screenshots');
  };
  const status = await open(process.argv[2]);
  assert.match(status,/576 triangles · 24 bones · fox_material · 1024×1024/);
  await animate(process.argv[3]);
  if (process.argv[4]) {
    assert.match(await open(process.argv[4]), /41 bones.*12 meshes · 76 clips/);
    const walk = await page.$eval('#clips', s => [...s.options].find(o => o.text === 'Walking_A').value);
    await page.select('#clips',walk);
    await animate();
    const initial = await canvas.screenshot();
    const rect = await canvas.boundingBox();
    await page.mouse.move(rect.x+200,rect.y+150);
    await page.mouse.down();
    await page.mouse.move(rect.x+320,rect.y+170,{steps:4});
    await page.mouse.up();
    const rotated = await canvas.screenshot();
    assert(!initial.equals(rotated), 'Orbit failed');
    await page.mouse.wheel({deltaY:-200});
    await new Promise(resolve => setTimeout(resolve,150));
    assert(!rotated.equals(await canvas.screenshot()), 'Zoom failed');
    await page.click('#frame');

    // Use a three-vertex static fixture with no material, indices or textures.
    await page.evaluate(() => {
      const points = new Float32Array([-1,-1,0, 1,-1,0, 0,1,0]);
      const doc = {asset:{version:'2.0'},scene:0,scenes:[{nodes:[0]}],nodes:[{mesh:0}],
        meshes:[{primitives:[{attributes:{POSITION:0}}]}],buffers:[{byteLength:36}],
        bufferViews:[{buffer:0,byteLength:36}],accessors:[{bufferView:0,componentType:5126,
          count:3,type:'VEC3',min:[-1,-1,0],max:[1,1,0]}]};
      const json = JSON.stringify(doc);
      const padded = json.padEnd(Math.ceil(json.length/4)*4);
      const bytes = new Uint32Array([0x46546c67,2,64+padded.length,padded.length,0x4E4F534A]);
      const f = new File([bytes,padded,new Uint32Array([36,0x004E4942]),points],'triangle.glb');
      const files = new DataTransfer();
      files.items.add(f);
      const input = document.querySelector('#file');
      input.files = files.files;
      input.dispatchEvent(new Event('change'));
    });
    await page.waitForSelector('#file:enabled');
    assert.match(await page.$eval('#info', n=>n.textContent),/^1 triangles · 0 bones · 1 meshes · 0 clips$/);
    assert(await page.$eval('#play', b => b.disabled));
    assert.match(await open(process.argv[5]), /65 bones.*9 meshes · 1 clips/);
    await animate(process.argv[6]);
  }
  assert.deepEqual(errors,[]);
  console.log('Browser checks passed');
} finally { await browser.close(); }
