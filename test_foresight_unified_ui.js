/* Local-only end-to-end joint form; no provider credentials or live deployment. */
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const origin=process.env.FORESIGHT_TEST_ORIGIN||'http://127.0.0.1:18461';
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_BIN||'/usr/bin/chromium',headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 const ctx=await browser.newContext({viewport:{width:1440,height:960}});
 const page=await ctx.newPage(), errors=[], external=[], posts=[];
 page.on('pageerror',e=>errors.push(String(e)));
 await page.route('**/*',route=>{
   const r=route.request();
   if(!r.url().startsWith(origin+'/')){external.push(r.url());return route.abort()}
   if(r.method()==='POST')posts.push(new URL(r.url()).pathname);
   return route.continue()
 });
 try{
   await page.goto(origin+'/');
   const article='This fictional research note contains a plan from the meeting organizer. The team will publish a report by 2027-01-08. This is a declared schedule, not an outcome.';
   await page.locator('#textInput').fill(article);
   await page.locator('#foresight-joint').click();
   await page.waitForURL('**/foresight?lang=uk');
   await page.locator('#joint-panel').waitFor();
   const quote=page.locator('#joint-candidates .entry').filter({hasText:'The team will publish a report by 2027-01-08.'});
   assert.equal(await quote.count(),1);
   await quote.locator('button').click();
   assert.match(await page.locator('#question').inputValue(),/The team will publish/);
   assert.equal(await page.locator('#evidence-text').inputValue(),article);
   assert.equal(await page.locator('#deadline').inputValue(),'');
   assert.equal(await page.locator('#prior').inputValue(),'');
   assert.equal(await page.locator('#evidence-pub').inputValue(),'');
   assert.equal(await page.locator('#evidence-origin').inputValue(),'');
   assert.equal(await page.locator('#prob').textContent(),'—');
   assert.equal(await page.evaluate(()=>sessionStorage.getItem('veritas-foresight-handoff-v1')),null);
   assert.equal(posts.filter(p=>p==='/api/analyze').length,1);
   assert.equal(posts.filter(p=>p==='/foresight/api/propose').length,1);
   assert.equal(posts.filter(p=>p==='/foresight/api/freeze').length,0);
   await page.locator('#yes-rule').fill('The fictional organizer publishes the report.');
   await page.locator('#no-rule').fill('The report is not published by deadline, confirmed by registry.');
   await page.locator('#deadline').fill(new Date(Date.now()+86400000).toISOString().slice(0,19));
   await page.locator('#resolution-source').fill('Fictional registry');
   await page.locator('#prior').fill('50');
   await page.locator('#evidence-origin').fill('fictional-organizer');
   await page.locator('#evidence-ref').fill('fixture:organizer');
   await page.locator('#evidence-pub').fill(new Date(Date.now()-60000).toISOString().slice(0,19));
   await page.locator('#group-name').fill('organizer');
   await page.locator('#lr').fill('4');
   await page.locator('#group-basis').fill('Explicit illustrative assumption, not inferred from Veritas');
   await page.locator('#joint-review').check();
   await page.locator('#yes-rule').fill('The fictional organizer publishes the report in the registry.');
   assert.equal(await page.locator('#joint-review').isChecked(),false);
   await page.locator('#joint-review').check();
   await page.locator('#freeze').click();
   await page.waitForFunction(()=>document.getElementById('prob').textContent==='80.0%');
   assert.equal(await page.locator('#joint-panel').isVisible(),false);
   await page.locator('#evidence-view details summary').click();
   assert.equal(await page.locator('#evidence-view').innerText().then(s=>s.includes('Veritas')),true);
   assert.equal(posts.filter(p=>p==='/foresight/api/freeze').length,1);
   // New context: do not replace the first active bundle with an unsaved reload.
   const page2=await ctx.newPage(), secondPosts=[];
   page2.on('pageerror',e=>errors.push(String(e)));
   await page2.route('**/*',r=>{if(!r.request().url().startsWith(origin+'/'))return r.abort(); if(r.request().method()==='POST')secondPosts.push(new URL(r.request().url()).pathname);return r.continue()});
   await page2.goto(origin+'/');
   await page2.locator('#textInput').fill('A factual fictional meeting took place yesterday. The documents were filed.');
   await page2.locator('#analyzeBtn').click();
   await page2.waitForFunction(()=>window._foresightRawAnalysis?.length>20);
   await page2.locator('#textInput').fill('Changed form after analysis.');
   await page2.locator('#foresight-transfer').click();
   assert.equal(new URL(page2.url()).pathname,'/');
   assert.match(await page2.locator('#foresight-transfer-status').textContent(),/форма змінилася/);
   await page2.locator('#textInput').fill('A factual fictional meeting took place yesterday. The documents were filed.');
   await page2.locator('#foresight-joint').click();
   await page2.locator('#joint-panel').waitFor();
   assert.match(await page2.locator('#joint-candidates').textContent(),/не знайдено/);
   assert.equal(await page2.locator('#question').inputValue(),'');
   assert.equal(secondPosts.filter(p=>p==='/api/analyze').length,1);
   assert.equal(secondPosts.filter(p=>p==='/foresight/api/propose').length,1);
   await page2.setViewportSize({width:390,height:844});
   assert(await page2.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   await page2.locator('#en').click();
   assert.match(await page2.locator('#joint-candidates').textContent(),/No explicit prospective phrase/);
   assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
   console.log('PASS joint: real terminal → one analysis → exact candidates → required manual calibration → freeze 80%; stale form blocked, no-match fallback, EN/UK mobile');
 }finally{await ctx.close();await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
