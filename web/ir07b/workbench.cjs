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
    // Reference palette: PaperRadar's white reading surface, dark neutral
    // text, restrained teal navigation, with distinct semantic status colors.
    const theme=await page.evaluate(()=>{
      const style=s=>getComputedStyle(document.querySelector(s));
      return {body:style('body').backgroundColor,aside:style('aside').backgroundColor,
        ink:style('body').color,primary:style('#wb-preview').backgroundColor,
        nav:style('.wb-nav').color,font:style('body').fontFamily};
    });
    assert.equal(theme.body,'rgb(255, 255, 255)');
    assert.equal(theme.aside,'rgb(255, 255, 255)');
    assert.equal(theme.ink,'rgb(29, 29, 31)');
    assert.equal(theme.primary,'rgb(30, 41, 43)');
    assert.equal(theme.nav,'rgb(21, 105, 95)');
    assert(theme.font.includes('Segoe UI')&&theme.font.includes('Inter'));


    assert.equal(await page.locator('#wb-sample').inputValue(),'schedule');
    assert.equal(await page.locator('#wb-preview').isEnabled(),true);
    await page.locator('#wb-preview').click();
    await waitText('#wb-status','预览完成');
    assert.equal(await page.locator('#wb-execute').isEnabled(),false);
    assert.deepEqual(await page.locator('#wb-plan .wb-num strong').allTextContents(),['5','4','1','4']);
    assert((await page.locator('#wb-plan').textContent()).includes('未批准 · 不进入执行'));
    assert.match(await page.locator('#wb-approval-sha').textContent(),/^[a-f0-9]{64}$/);
    await screenshot('#contract-workbench','01-契约测试工作台-方案预览.png');
    await page.locator("#contract-workbench").evaluate(e=>e.scrollIntoView({block:"start"}));
    if(process.env.STA_WORKBENCH_SCREENSHOT_DIR){
      await page.screenshot({path:path.join(path.resolve(process.env.STA_WORKBENCH_SCREENSHOT_DIR),"05-白色工作台主界面.png"),animations:"disabled"});
    }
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

    // The visual design retains explicit color/status distinction, mobile
    // fit, and the old one-click V1 path as a real disposable UI operation.
    const statusColors=await page.locator('#wb-result .wb-num strong').evaluateAll(els=>els.map(e=>getComputedStyle(e).color));
    assert.notEqual(statusColors[0],statusColors[1]);
    assert.notEqual(statusColors[1],statusColors[2]);
    await page.setViewportSize({width:390,height:844});
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=window.innerWidth+2);
    assert(await page.locator('#wb-title').isVisible());
    await page.setViewportSize({width:1440,height:1000});
    await page.locator('nav a[href="#create-task"]').click();
    await page.locator('#load-teaching-demo').click();
    await page.waitForSelector('#task-business-scenarios article[data-scenario]');
    assert.equal(await page.locator('#task-business-scenarios article[data-scenario]').count(),6);
    const taskText=await page.locator('#task-detail').textContent();
    assert(taskText.includes('P3-EVAL-DENY-001')&&taskText.includes('P3-EVAL-BUDGET-001')&&taskText.includes('INSUFFICIENT_EVIDENCE'));
    await page.locator('#task-history').evaluate(e=>e.scrollIntoView({block:'start'}));
    if(process.env.STA_WORKBENCH_SCREENSHOT_DIR){
      await page.screenshot({path:path.join(path.resolve(process.env.STA_WORKBENCH_SCREENSHOT_DIR),'04-历史教学任务白色主题.png'),animations:'disabled'});
    }

    assert.deepEqual(errors,[]);
    assert.deepEqual(outside,[]);
    console.log('PASS workbench Chrome',browser.version(),'two generated runs; exact ZIP replay, compare, V1/V2/V3 route preservation; no workbench task writes; white palette/mobile/V1 teaching passed');
    await context.close();
  }finally{
    if(browser)await browser.close();
    try{agent.stdin.end();}catch{}
    const exit=await done;
    assert.equal(exit,0,'workbench driver exit');
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
