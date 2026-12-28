// Exercise the Stage 3 A DOM-only authorization preview. This driver runs
// only the file page and the ordinary disposable localhost evidence viewer.
// It never starts a Stage 3 lab, submits evidence, or calls a real model.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {pathToFileURL} = require('node:url');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const fileUrl = pathToFileURL(path.resolve(__dirname,'../index.html')).href;
const section = '#stage3-preview';
const photoDir = process.env.STA_STAGE3_PREVIEW_SCREENSHOT_DIR;
const output = (page,name) => photoDir ? page.screenshot({
  path:path.join(path.resolve(photoDir),name),animations:'disabled'
}) : Promise.resolve();
function findChrome(){
  return [process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome','/usr/bin/chromium','/usr/bin/chromium-browser']
    .find(p=>p&&fs.existsSync(p));
}
async function demo(browser,origin){
  const context=await browser.newContext({serviceWorkers:'block',viewport:{width:1440,height:1000}});
  const page=await context.newPage();
  const errors=[],blocked=[],requests=[],checks=[];
  page.setDefaultTimeout(10000);
  page.on('pageerror',err=>errors.push(err.message));
  // For the local viewer allow just the ordinary startup reads, not any POST.
  const startup=['/','/api/status','/api/registry','/api/contract-workbench'];
  await context.route('**/*',route=>{
    const req=route.request(),u=new URL(req.url());
    if(req.method()!=='GET'||(origin?(u.origin!==origin||!startup.includes(u.pathname)):u.protocol!=='file:')){
      blocked.push(req.method()+' '+u.protocol+' '+u.pathname);
      return route.abort();
    }
    requests.push(req.method()+' '+u.pathname);
    return route.continue();
  });
  function step(label){checks.push(label);}
  async function initial(){
    assert.equal(await page.locator('#s3-case').inputValue(),'');
    assert.equal(await page.locator('#s3-preview-button').isEnabled(),false);
    assert.equal(await page.locator('#s3-plan').isVisible(),false);
    assert.equal(await page.locator('#s3-reviewed').textContent(),'尚未核对');
    assert.equal(await page.locator('#s3-execute').isEnabled(),false);
  }
  async function plan(){
    await page.locator('#s3-case').selectOption('library-read-preview');
    assert.equal(await page.locator('#s3-preview-button').isEnabled(),true);
    await page.locator('#s3-preview-button').click();
    assert.equal(await page.locator('#s3-plan').isVisible(),true);
    const text=await page.locator('#s3-plan').textContent();
    for(const key of ['PREVIEW_ONLY','正常成员读取','仅自有本机教学服务','GET · 只读','1 次（拟议）','未创建','未分配','未生成 · 没有可复制的实际审批摘要']){
      assert(text.includes(key),key);
    }
    assert(!/[0-9a-f]{64}/i.test(text),'prototype must not generate approval digest');
    assert.equal(await page.locator('#s3-reviewed').textContent(),'待本人核对');
    assert.equal(await page.locator('#s3-ack').isChecked(),false);
    assert.equal(await page.locator('#s3-confirm').isEnabled(),false);
    assert.equal(await page.locator('#s3-execute').isEnabled(),false);
  }
  async function review(){
    await page.locator('#s3-ack').check();
    assert.equal(await page.locator('#s3-confirm').isEnabled(),true);
    assert.equal(await page.locator('#s3-reviewed').textContent(),'待本人核对');
    await page.locator('#s3-confirm').click();
    assert.equal(await page.locator('#s3-reviewed').textContent(),'已核对原型（无真实授权效力）');
    assert.equal(await page.locator('#s3-confirm').isEnabled(),false);
    assert.equal(await page.locator('#s3-execute').isEnabled(),false);
    assert((await page.locator('#s3-feedback').textContent()).includes('未授权、未执行'));
  }

  try{
    await page.goto((origin?origin+'/':fileUrl)+'#stage3-preview',
      {waitUntil:'domcontentloaded'});
    if(origin){
      await page.waitForFunction(()=>document.querySelector('#wb-status')?.textContent.includes('本机工作台已连接'));
      await page.waitForFunction(()=>!document.querySelector('#load-teaching-demo').disabled);
    }
    await page.waitForLoadState('networkidle');
    // Interactions below cannot request any API. Count every permitted
    // request as well as blocked attempts to separate startup from work.
    const before=requests.length;
    assert.equal(await page.locator('nav a[href="#stage3-preview"]').count(),1);
    await page.locator('nav a[href="#stage3-preview"]').click();
    await initial();
    const allOptions=await page.locator('#s3-case option').allTextContents();
    assert.deepEqual(allOptions,['请选择案例','图书馆 · 正常成员读取']);
    assert.equal(await page.locator(section+' input:not([type=checkbox])').count(),0);
    const state=await page.locator(section).textContent();
    for(const word of ['PREVIEW_ONLY','未接入 / 未测量','未生成 / 无 / 未签署','NOT_REPERFORMED']){
      assert(state.includes(word),word);
    }
    step('initial disabled controls / fixed case / honest state');
    if(origin)await output(page,'01-阶段3授权原型-初始.png');
    await plan();
    step('case preview / scope+budget / no real digest');
    await page.locator('#s3-ack').check();
    await page.locator('#s3-ack').uncheck();
    assert.equal(await page.locator('#s3-confirm').isEnabled(),false);
    step('manual acknowledgement not inferred');
    await review();
    step('manual confirmation is page review only; real execution disabled');
    if(origin){
      await page.locator(section).evaluate(e=>e.scrollIntoView({block:'start'}));
      await output(page,'02-阶段3授权原型-人工核对.png');
      if(photoDir)await page.locator(section).screenshot({path:path.join(path.resolve(photoDir),'03-阶段3授权原型-完整.png'),animations:'disabled'});
    }
    await page.locator('#s3-ack').uncheck();
    assert.equal(await page.locator('#s3-reviewed').textContent(),'待本人核对');
    assert.equal(await page.locator('#s3-confirm').isEnabled(),false);
    step('withdraw acknowledgement');
    await review();
    await page.locator('#s3-preview-button').click();
    assert.equal(await page.locator('#s3-reviewed').textContent(),'待本人核对');
    assert.equal(await page.locator('#s3-ack').isChecked(),false);
    assert.equal(await page.locator('#s3-confirm').isEnabled(),false);
    step('regenerate invalidates review');
    await review();
    await page.locator('#s3-reset').click();
    await initial();
    step('reset clears page-local review');
    await plan();
    await review();
    if(origin){
      await page.locator('#s3-review-link').click();
      assert.equal(await page.locator('#contract-review-kind').inputValue(),'contract-live-lab-stage3');
      assert.equal(await page.locator('#contract-live-inputs').isVisible(),true);
      assert.equal(await page.locator('#contract-live-inputs input[type=file]').count(),12);
      assert.equal(await page.locator('#contract-review-submit').textContent(),'核对十一份原件');
      assert.equal(await page.locator('#contract-review-result').isVisible(),false);
      await output(page,'04-阶段3只读证据入口.png');
      assert.equal(await page.locator('#wb-preview').isEnabled(),true);
      step('navigate to existing eleven-original read-only review; Stage 2 remains available');
    }
    // No prototype interaction attempted a transfer, including a possible
    // call to an ordinary startup route (not merely zero outgoing targets).
    assert.equal(requests.length,before,'prototype sends no requests');
    assert.deepEqual(blocked,[]);
    step('no network requests during prototype interactions');
    await page.reload({waitUntil:'domcontentloaded'});
    await page.waitForLoadState('networkidle');
    await initial();
    step('reload loses review state');
    await page.setViewportSize({width:390,height:844});
    await page.locator('nav a[href="#stage3-preview"]').click();
    await plan();
    await review();
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2));
    const white=await page.evaluate(()=>getComputedStyle(document.querySelector('body')).backgroundColor);
    assert.equal(white,'rgb(255, 255, 255)');
    assert.deepEqual(errors,[]);
    assert.deepEqual(blocked,[]);
    step('mobile width / white theme / no script errors');
    console.log('PASS',origin?'disposable localhost viewer':'standalone file',checks.length,checks.join(' | '));
  }finally{
    await context.close();
  }
}
async function main(){
  if(photoDir)assert(fs.statSync(photoDir).isDirectory());
  const chrome=findChrome();
  assert(chrome,'Chrome unavailable');
  const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:chrome,
    args:['--disable-background-networking','--disable-sync','--no-first-run','--disable-component-update',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--no-proxy-server']});
  try{
    await demo(browser,null);
    if(process.argv.includes('--file-only'))return;
    const agent=spawn(process.env.STA_PYTHON||process.env.P3_PYTHON||'python',
      ['-I','-B','-X','utf8',path.join(__dirname,'workbench_browser.py')],
      {windowsHide:true,stdio:['pipe','pipe','inherit']});
    const done=new Promise((resolve,reject)=>{agent.once('error',reject);agent.once('close',resolve);});
    try{
      const lines=createInterface({input:agent.stdout})[Symbol.asyncIterator]();
      const line=await lines.next();
      assert.equal(line.done,false,'ordinary viewer did not launch');
      const config=JSON.parse(line.value);
      assert(Number.isInteger(config.port)&&config.port>=1024);
      await demo(browser,'http://127.0.0.1:'+config.port);
    }finally{
      agent.stdin.end();
      assert.equal(await done,0,'ordinary viewer did not close cleanly');
    }
  }finally{
    await browser.close();
  }
}
main().catch(err=>{console.error(err);process.exitCode=1;});
