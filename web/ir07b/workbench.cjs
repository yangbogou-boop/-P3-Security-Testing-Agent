// Normal localhost UI flow; no actual target network or model invocation.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');

async function main(){
  const agent=spawn(process.env.STA_PYTHON||process.env.P3_PYTHON||'python',
      ['-I','-B','-X','utf8',path.join(__dirname,'workbench_browser.py')],
      {windowsHide:true,stdio:['pipe','pipe','inherit']});
  const done=new Promise(resolve=>agent.once('close',resolve));
  const lines=createInterface({input:agent.stdout})[Symbol.asyncIterator]();
  let browser;
  async function read(){const value=await lines.next();if(value.done)throw Error('Browser driver closed');return JSON.parse(value.value);}
  try{
    const config=await read(),origin='http://127.0.0.1:'+config.port;
    browser=await chromium.launch({headless:true,chromiumSandbox:true,
       ...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{}),
       args:['--disable-background-networking','--disable-sync','--no-first-run','--disable-component-update',
         '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--no-proxy-server']});
    const context=await browser.newContext({serviceWorkers:'block',acceptDownloads:true,viewport:{width:1440,height:1000}});
    const page=await context.newPage(),errors=[],outside=[];
    page.setDefaultTimeout(15000);
    page.on('pageerror',err=>errors.push(err.message));
    await context.route('**/*', route=>{
      const u=new URL(route.request().url());
      if(u.origin!==origin||!['GET','POST'].includes(route.request().method())||!(u.pathname==='/'||u.pathname.startsWith('/api/'))){
        outside.push(u.origin);return route.abort();
      }
      return route.continue();
    });
    const screenshot=async(sel,name)=>{
      if(process.env.STA_WORKBENCH_SCREENSHOT_DIR){
        const folder=path.resolve(process.env.STA_WORKBENCH_SCREENSHOT_DIR);
        assert(fs.statSync(folder).isDirectory());
        await page.locator(sel).screenshot({path:path.join(folder,name),animations:'disabled'});
      }
    };
    const waitText=(sel,text)=>page.waitForFunction(([s,t])=>document.querySelector(s)?.textContent?.includes(t),[sel,text]);
    await page.goto(origin+'/',{waitUntil:'domcontentloaded'});
    await waitText('#wb-status','本机工作台已连接');
    assert(await page.locator('nav a[href="#contract-workbench"]').isVisible());
    assert.equal(await page.locator('#wb-title').textContent(),'契约测试工作台');
    await page.locator('nav a[href="#contract-workbench"]').click();
    assert.equal(await page.locator('#wb-sample').inputValue(),'schedule');
    assert.equal(await page.locator('#wb-preview').isEnabled(),true);
    await page.locator('#wb-preview').click();
    await waitText('#wb-status','预览完成');
    assert.equal(await page.locator('#wb-execute').isEnabled(),false);
    assert.deepEqual(await page.locator('#wb-plan .wb-num strong').allTextContents(),['5','4','1','4']);
    assert((await page.locator('#wb-plan').textContent()).includes('未批准 · 不进入执行'));
    assert.match(await page.locator('#wb-approval-sha').textContent(),/^[a-f0-9]{64}$/);
    await screenshot('#contract-workbench','01-契约测试工作台-方案预览.png');
    await page.locator('#wb-confirm').check();
    assert.equal(await page.locator('#wb-execute').isEnabled(),true);
    await page.locator('#wb-execute').click();
    await waitText('#wb-status','已生成并复核真实离线运行记录');
    assert.deepEqual(await page.locator('#wb-result .wb-num strong').allTextContents(),['4','0','0','1']);
    const first=await page.locator('#wb-replay-select').inputValue();
    assert.match(first,/^run_[a-f0-9]{32}$/);
    assert((await page.locator('#wb-result').textContent()).includes(first));
    assert((await page.locator('#wb-result').textContent()).includes('NOT_MEASURED'));
    assert((await page.locator('#wb-result').textContent()).includes('null / pending'));
    await screenshot('#wb-result','02-实际生成的离线证据.png');
    const downloadPromise=page.waitForEvent('download');
    await page.locator('#wb-run-download').click();
    const download=await downloadPromise;
    assert.equal(download.suggestedFilename(),first+'.zip');
    const fileBuffer=fs.readFileSync(await download.path());
    assert(fileBuffer.length>0);
    await page.locator('#wb-run-zip').setInputFiles({name:first+'.zip',mimeType:'application/zip',buffer:fileBuffer});
    await page.locator('#wb-import').click();
    await waitText('#wb-status','完整归档已只读核对');
    assert.equal(await page.locator('#wb-replay-select option').count(),2); // no cloned run
    await page.locator('#wb-replay').click();
    await waitText('#wb-status','已复核并回放');
    assert.deepEqual(await page.locator('#wb-result .wb-num strong').allTextContents(),['4','0','0','1']);
    await page.locator('#wb-source-zip').setInputFiles({name:'invalid.zip',mimeType:'application/zip',buffer:Buffer.from('not a zip')});
    await page.locator('#wb-preview').click();
    await waitText('#wb-status','未完成');
    assert.equal(await page.locator('#wb-result').isVisible(),false);
    assert.equal(await page.locator('#wb-approval-panel').isVisible(),false);
    await page.locator('#wb-sample').selectOption('library');
    const sampleDownload=page.waitForEvent('download');
    await page.locator('#wb-sample-download').click();
    const sample=await sampleDownload;
    const sampleBuffer=fs.readFileSync(await sample.path());
    assert.equal(sample.suggestedFilename(),'synthetic-library.zip');
    await page.locator('#wb-source-zip').setInputFiles({name:'synthetic-library.zip',mimeType:'application/zip',buffer:sampleBuffer});
    await page.locator('#wb-preview').click();
    await waitText('#wb-status','预览完成');
    assert.deepEqual(await page.locator('#wb-plan .wb-num strong').allTextContents(),['5','5','0','5']);
    await page.locator('#wb-confirm').check();await page.locator('#wb-execute').click();
    await waitText('#wb-status','已生成并复核真实离线运行记录');
    const second=await page.locator('#wb-replay-select').inputValue();
    assert.notEqual(first,second);
    assert.deepEqual(await page.locator('#wb-result .wb-num strong').allTextContents(),['5','0','0','0']);
    await page.locator('#wb-compare-left').selectOption(first);
    await page.locator('#wb-compare-right').selectOption(second);
    await page.locator('#wb-compare').click();
    await waitText('#wb-status','两次独立运行的原件已复核');
    assert((await page.locator('#wb-comparison').textContent()).includes('4 / 0 / 0'));
    assert((await page.locator('#wb-comparison').textContent()).includes('5 / 0 / 0'));
    assert((await page.locator('#wb-comparison').textContent()).includes('不能逐条等价'));
    await screenshot('#wb-comparison','03-两次独立运行对照.png');
    // The old V1 task and old Stage-2 / Stage-3 review views remain available.
    agent.stdin.write('check\n');
    assert.equal(await read(),true);
    assert.equal(await page.locator('#load-teaching-demo').count(),1);
    await page.locator('#contract-review-kind').selectOption('contract-live-lab-stage3');
    assert.equal(await page.locator('#contract-review-submit').textContent(),'核对十一份原件');
    await page.locator('#contract-review-kind').selectOption('contract-offline-stage2');
    assert.equal(await page.locator('#contract-review-submit').textContent(),'核对八份原件');
    assert.deepEqual(errors,[]);
    assert.deepEqual(outside,[]);
    console.log('PASS workbench Chrome',browser.version(),'two generated runs; exact ZIP replay, compare, V1/V2/V3 route preservation; no task writes');
    await context.close();
  }finally{
    if(browser)await browser.close();
    try{agent.stdin.end();}catch{}
    const exit=await done;
    assert.equal(exit,0,'workbench driver exit');
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
