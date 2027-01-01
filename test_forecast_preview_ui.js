/* Local-only end-to-end UI test. Requires Playwright/Chromium; no live service. */
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const os=require('node:os');
const path=require('node:path');
const {chromium}=require('playwright');
const origin=process.env.FORESIGHT_TEST_ORIGIN||'http://127.0.0.1:18451';
const off=process.env.FORESIGHT_OFF_ORIGIN||'http://127.0.0.1:18452';
const currentUTC=()=>new Date().toISOString().slice(0,19);
(async()=>{
 const baseline=await fetch(off+'/');assert.equal(baseline.status,200);assert.equal(await baseline.text(),await fs.readFile(path.join(__dirname,'index.html'),'utf8'));
 assert.equal((await fetch(off+'/foresight')).status,404);
 assert.equal((await fetch(off+'/foresight/api/version')).status,404);
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_BIN||'/usr/bin/chromium',headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 const ctx=await browser.newContext({viewport:{width:1440,height:960},acceptDownloads:true});
 const page=await ctx.newPage();let errors=[],external=[];
 page.on('pageerror',e=>errors.push(String(e)));
 await page.route('**/*',route=>{if(route.request().url().startsWith(origin+'/'))return route.continue();external.push(route.request().url());return route.abort()});
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'foresight-browser-'));
 try{
 const expectedVersion=(await (await fetch(origin+'/api/analyze')).json()).version;
 await page.goto(origin+'/');await page.locator('#apiStatus').filter({hasText:'API '+expectedVersion}).waitFor();
 assert(await page.locator('#foresight-nav').isVisible());
 // Real terminal analysis, then explicit transfer of its actual in-memory result.
 await page.locator('#textInput').fill('This fictional research note describes a scheduled meeting. The meeting has a specified date and the organizers provided a written agenda.');
 await page.locator('#analyzeBtn').click();
 await page.waitForFunction(()=>window._lastVeritasResult?.article_text?.length>20,{},{timeout:20000});
 const original=await page.evaluate(()=>window._lastVeritasResult.article_text);
 await page.locator('#foresight-transfer').click();
 await page.waitForURL('**/foresight?lang=uk');
 await page.locator('#transfer-panel').waitFor();
 await page.waitForFunction(()=>document.getElementById('prob').textContent==='28.6%');
 await page.locator('#accept-transfer').click();
 await page.locator('#veritas-attached').filter({hasText:'Veritas'}).waitFor();
 assert.equal(await page.locator('#evidence-text').inputValue(),original);
 assert.equal(await page.evaluate(()=>sessionStorage.getItem('veritas-foresight-handoff-v1')),null);
 // Full prospective and immutable evidence chain through actual controls.
 await page.locator('#question').fill('Will the fictional test milestone be recorded?');
 await page.locator('#yes-rule').fill('Explicit statement that it occurred');
 await page.locator('#no-rule').fill('Explicit statement that it did not occur');
 await page.locator('#deadline').fill(new Date(Date.now()+86400000).toISOString().slice(0,19));
 await page.locator('#resolution-source').fill('fictional source register');
 await page.locator('#evidence-origin').fill('fictional-origin-1');
 await page.locator('#evidence-ref').fill('https://example.invalid/fixture1');
 await page.locator('#evidence-pub').fill(new Date(Date.now()-60000).toISOString().slice(0,19));
 await page.locator('#evidence-known').fill(currentUTC());
 await page.locator('#group-name').fill('primary');
 await page.locator('#lr').fill('4');
 await page.locator('#group-basis').fill('Declared illustrative LR and separate fixture source');
 await page.locator('#freeze').click();
 await page.waitForFunction(()=>document.getElementById('prob').textContent==='80.0%');
 const oldBase=await page.locator('#base-pin').textContent();
 assert.equal(await page.locator('#revision-count').textContent(),'0');
 await page.waitForTimeout(1200); // strict new evidence timestamp must be later
 await page.locator('#revision-reason').fill('New contradictory fixture evidence');
 await page.locator('#evidence-text').fill('A new independent fictional counterexample was documented.');
 await page.locator('#evidence-origin').fill('fictional-origin-2');
 await page.locator('#evidence-ref').fill('https://example.invalid/fixture2');
 await page.locator('#evidence-pub').fill(currentUTC());
 await page.locator('#evidence-known').fill(currentUTC());
 await page.locator('#group-name').fill('counter');
 await page.locator('#lr').fill('0.1');
 await page.locator('#group-basis').fill('Declared illustrative counterevidence LR');
 await page.locator('#unresolved').check();
 const revisionResponseP=page.waitForResponse(r=>r.url().endsWith('/foresight/api/revise'));
 await page.locator('#revise-form button[type=submit]').click();
 const revisionResponse=await revisionResponseP;assert(revisionResponse.ok(),JSON.stringify(await revisionResponse.json()));
 await page.waitForFunction(()=>document.getElementById('prob').textContent==='28.6%');
 assert.equal(await page.locator('#revision-count').textContent(),'1');
 assert.equal(await page.locator('#base-pin').textContent(),oldBase);
 const head=await page.locator('#head-pin').textContent();assert.notEqual(head,oldBase);
 await page.locator('[data-tab=archive]').click();
 const downloadP=page.waitForEvent('download');await page.locator('#export').click();
 const download=await downloadP;const bundlePath=path.join(dir,'bundle.json');await download.saveAs(bundlePath);
 const packet=JSON.parse(await fs.readFile(bundlePath,'utf8'));assert.equal(packet.snapshot.sha256,oldBase);assert.equal(packet.chain.at(-1).sha256,head);
 // Imported file cannot choose its own proof.
 await page.locator('#import-file').setInputFiles(bundlePath);
 await page.locator('#import-base').fill(oldBase);await page.locator('#import-head').fill('0'.repeat(64));
 await page.locator('#import-form button[type=submit]').click();
 await page.locator('#error').waitFor();assert.match(await page.locator('#error').textContent(),/head/i);
 await page.locator('#import-head').fill(head);await page.locator('#import-form button[type=submit]').click();
 await page.locator('#forecast').waitFor();assert.equal(await page.locator('#prob').textContent(),'28.6%');
 // Language and synthetic sensor UI.
 await page.locator('#en').click();assert.equal(await page.locator('h1').textContent(),'Decision horizon');
 await page.locator('[data-tab=sensors]').click();await page.locator('#sensor-n').filter({hasText:'1461'}).waitFor();
 assert.equal(await page.locator('#sensor-brier').textContent(),'0.07198');
 await page.locator('#sensor-demo').click();await page.locator('#sensor-case h3').waitFor();
 if(process.env.FORESIGHT_SCREENSHOT_DIR)await page.screenshot({path:path.join(process.env.FORESIGHT_SCREENSHOT_DIR,'sensors.png'),fullPage:true});
 // Mobile viewport: no horizontal overflow in either view.
 await page.setViewportSize({width:390,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await page.locator('[data-tab=forecast]').click();assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await page.locator('#uk').click();assert.equal(await page.locator('h1').textContent(),'Горизонт рішень');
 await page.locator('#demo').click();await page.waitForFunction(()=>document.getElementById('cohort-title').textContent.includes('Фіктивний'));
 assert(await page.locator('#score-view').innerText().then(s=>s.includes('0.24250')));
 if(process.env.FORESIGHT_SCREENSHOT_DIR){await page.screenshot({path:path.join(process.env.FORESIGHT_SCREENSHOT_DIR,'mobile.png'),fullPage:true});await page.setViewportSize({width:1440,height:960});await page.screenshot({path:path.join(process.env.FORESIGHT_SCREENSHOT_DIR,'forecast.png'),fullPage:true})}
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: off exact; opt-in terminal actual analysis → explicit transfer → freeze → revise → export/import pin rejection + pass → sensors → EN/UK → mobile; no page errors or external browser requests');
 }finally{await ctx.close();await browser.close();await fs.rm(dir,{recursive:true,force:true})}
})().catch(err=>{console.error(err);process.exitCode=1});
