// node exports.cjs normal|defects|integration|live. Set STA_PYTHON (legacy P3_PYTHON), PLAYWRIGHT_CORE and CHROME_PATH as needed.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const mode = process.argv[2];
const live = mode === 'live';
const run = 'run_ce4b0027ae024f05a72d81173c9f05e2';
const away = 'run_00b137c3a2fc4bae8eb7ec5749c81efa';
const rules = ['P3-EVAL-DENY-001 · PASS', 'P3-EVAL-BUDGET-001 · PASS',
               'P3-EVAL-REVOKE-001 · INSUFFICIENT_EVIDENCE'];
const expectedScenarios = [
  ['P3-R01', 'PASS'],
  ['P3-R02', 'INSUFFICIENT_EVIDENCE'],
  ['P3-R03', 'INSUFFICIENT_EVIDENCE'],
  ['P3-R04', 'INSUFFICIENT_EVIDENCE'],
  ['P3-R05', 'INSUFFICIENT_EVIDENCE'],
  ['P3-R06', 'INSUFFICIENT_EVIDENCE'],
];
const summary = '归档中的运行状态为 COMPLETED。这是流程状态，规则评价单独记录。';
const materials = ['requirements.txt','acceptance.txt','report.json','manifest.json',
                   'events.jsonl','bundle_history_good.json'].sort();

function findChrome() {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  const candidates = [
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  return candidates.find(p => fs.existsSync(p));
}

async function main() {
  assert(['normal','defects','integration','live'].includes(mode));
  // Only live uses TCP. All modes use disposable SQLite and a private control pipe.
  const target = live ? [path.join(__dirname,'live.py')] : [path.join(__dirname,'regression.py'),'bridge'];
  if (process.env.STA_PYTHON && process.env.P3_PYTHON && process.env.STA_PYTHON !== process.env.P3_PYTHON) {
    throw Error('Conflicting STA_PYTHON and P3_PYTHON');
  }
  const agent = spawn(process.env.STA_PYTHON || process.env.P3_PYTHON || 'python',
    ['-I','-B','-X','utf8',...target],
    {windowsHide:true,stdio:['pipe','pipe','inherit']});
  const done = new Promise(resolve => agent.once('close', resolve));
  const lines = createInterface({input:agent.stdout})[Symbol.asyncIterator]();
  async function receive() {
    const line = await lines.next();
    if (line.done) throw Error('Test service closed');
    return JSON.parse(line.value);
  }
  let browser;
  try {
    const [tid,oid,port=8765] = await receive();
    const origin='http://127.0.0.1:'+port;
    const chromePath = findChrome();
    browser = await chromium.launch({
      ...(chromePath ? {executablePath: chromePath} : {}),
      chromiumSandbox:true, headless:true,
      args:['--disable-background-networking','--disable-sync','--no-first-run',
            '--disable-component-update','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--no-proxy-server']
    });
    console.log('Chrome',browser.version(), 'task',tid);
    const context = await browser.newContext({serviceWorkers:'block',acceptDownloads:true});
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await context.route('**/*', async route => {
      const request = route.request(), u = new URL(request.url());
      if (u.origin !== origin || request.method() !== 'GET' ||
          !(u.pathname === '/' || u.pathname.startsWith('/api/'))) return route.abort();
      if(live)return route.continue();
      agent.stdin.write(JSON.stringify(u.pathname+u.search)+'\n');
      const [status,contentType,data] = await receive();
      await route.fulfill({status,contentType,body:Buffer.from(data,'base64')});
    });
    async function open() {
      await page.locator('#task-list button').filter({hasText:'Alpha'}).click();
      await page.waitForSelector('#task-json');
      const domScenarios = await page.locator('#task-business-scenarios article[data-scenario]').evaluateAll(
        els => els.map(el => [el.dataset.scenario, el.textContent]));
      assert.deepEqual(domScenarios.map(x => x[0]), expectedScenarios.map(x => x[0]));
      for (const [idx, [sid, st]] of expectedScenarios.entries()) {
        assert(domScenarios[idx][1].includes(sid) && domScenarios[idx][1].includes(st), 'DOM scenario '+sid);
      }
      const detailText = await page.locator('#task-detail').textContent();
      for (const heading of ['1. 运行结果','2. 核验证据一致性','3. 三项过程规则评价','4. 六项教师业务验收评价','5. 人工最终签署与总体结论']) {
        assert(detailText.includes(heading), 'missing dimension heading '+heading);
      }
    }
    async function read(format) {
      const [download] = await Promise.all([page.waitForEvent('download'), page.click('#task-'+format)]);
      const text = fs.readFileSync(await download.path(),'utf8');
      if (format === 'json') return JSON.parse(text);
      return page.evaluate(source => {
        const doc = new DOMParser().parseFromString(source,'text/html');
        const [sources,rules,analyses] = Array.from(doc.querySelectorAll('ul'),
          list => Array.from(list.querySelectorAll('li'), li => li.textContent));
        return {facts:JSON.parse(doc.querySelector('#facts').textContent),
          verification:JSON.parse(doc.querySelector('#verification').textContent),
          business:JSON.parse(doc.querySelector('#business-evaluation').textContent),
          scenarioCards:Array.from(doc.querySelectorAll('#business-scenarios article[data-scenario]'),
            el => ({id:el.dataset.scenario, text:el.textContent})),
          body:doc.querySelector('#analysis-body').textContent,
          limits:Array.from(doc.querySelectorAll('ul'))[3].textContent,
          name:doc.querySelector('h1')?.textContent, sources,rules,analyses,
          fields:Object.fromEntries(Array.from(doc.querySelectorAll('dt'),
            dt => [dt.textContent,dt.nextElementSibling.textContent]))};
      },text);
    }
    async function capture(label, batch) {
      await page.waitForFunction(key => document.getElementById('batch').value === key, batch);
      const json = await read('json'), html = await read('html');
      console.log(label,batch,json.task?.id, 'facts', !!json.recorded_facts,'rules',
                  json.recorded_rule_evaluation?.rules?.length ?? 'missing',html.rules?.length);
      return {json,html};
    }
    await page.goto(origin+'/#task-history');
    await open();
    const before = await capture('before','sample');
    await page.click('#intake-details summary');
    for (const name of ['report','manifest','events']) {
      const file = path.resolve(__dirname,'../../evidence/course_ch04/strategy_history_36/runs',
                                away,name+(name==='events'?'.jsonl':'.json'));
      await page.setInputFiles('#'+name+'-file',file);
    }
    await page.click('#import-run');
    const switched = await capture('away',away);
    await page.selectOption('#batch','sample');
    const back = await capture('back','sample');
    await page.reload();
    await open();
    const reload = await capture('reload','sample');
    assert.deepEqual(errors,[]);
    function checkJSON({json:j}) {
      const t = j.task;
      assert.deepEqual([t.id,t.object_id,t.object_name,t.object_version,t.name,t.run_id,t.state],
                       [tid,oid,'IR07 Object','v17','Alpha',run,'COMPLETED']);
      assert.deepEqual(j.materials.map(m=>m.name).sort(),materials);
      assert.deepEqual(j.analyses.map(a=>a.result.summary),[summary]);
      assert.deepEqual(j.recorded_rule_evaluation?.rules.map(r=>r.rule_id+' · '+r.status),rules);
      assert.equal(j.recorded_rule_evaluation.subject_run_id,run);
      assert.equal(j.recorded_rule_evaluation.overall_verdict,null);
      const f = j.recorded_facts;
      assert.deepEqual([f.run_id,f.mode,f.state,f.strategy_id,f.audit_gap,f.event_count],
                       [run,'http-local-simulation','COMPLETED','fixed-v1',false,47]);
      assert.deepEqual(f.counts,{plan_count:7,attempt_count:7,model_request_count:6,request_count:0});
      assert.deepEqual(f.decisions.map(d=>[d.event_sequence,d.decision]),
        [[4,'ALLOW'],[11,'ALLOW'],[18,'ALLOW'],[25,'ALLOW'],[32,'ALLOW'],[39,'ALLOW'],[46,'DENY']]);
    }
    function checkHTML({html:h}) {
      const f = h.fields;
      assert.deepEqual([h.name,f['任务 ID'],f['评价对象'],f['版本'],f['离线运行'],f['状态']],
                       ['Alpha',tid,'IR07 Object','v17',run,'COMPLETED']);
      assert.deepEqual(h.sources.map(s=>s.split(' · ')[1]).sort(),materials);
      assert.equal(h.analyses.length,1);
      assert(h.analyses[0].startsWith('mock · ') && h.analyses[0].endsWith(' · '+summary));
      assert.deepEqual(h.rules,rules);
    }
    function both(pair) {
      const j=pair.json, h=pair.html, v=j.snapshot.verification;
      assert.deepEqual(h.facts,j.recorded_facts);
      assert.deepEqual(h.verification,v);
      assert.deepEqual([v.integrity,v.consistency,v.approval_verified,v.source_authenticated,v.human_signoff,
                        v.execution_version,v.overall_verdict],
                       ['VERIFIED','CONSISTENT',false,false,'pending','NOT_FULLY_BOUND',null]);
      for(const limit of v.limitations) assert(h.limits.includes(limit)&&j.report_limits.includes(limit));
      const result=j.analyses[0].result;
      for(const line of [...result.findings,...result.limitations,...result.uncertainties])assert(h.body.includes(line));
      assert(h.body.includes('模拟请求 6 次') && h.body.includes('撤权边界无法'));
      checkJSON(pair);
      checkHTML(pair);
      assert.deepEqual(pair.html.rules,pair.json.recorded_rule_evaluation.rules.map(r=>r.rule_id+' · '+r.status));
      const biz=j.business_scenario_evaluation;
      assert(biz && biz.schema_version==='p3-scenario-acceptance-bundle-v1' && biz.item_schema_version==='p3-scenario-acceptance-v1');
      assert.deepEqual([biz.subject_run_id,biz.overall_verdict,biz.human_signoff,biz.approval_verified,biz.source_authenticated],
                       [run,null,'pending',false,false]);
      assert.deepEqual(biz.scenarios.map(s=>[s.scenario_id,s.status]), expectedScenarios);
      assert.deepEqual(h.business, biz);
      assert.deepEqual(h.scenarioCards.map(c=>c.id), expectedScenarios.map(x=>x[0]));
      for (const [idx, [sid, st]] of expectedScenarios.entries()) {
        assert(h.scenarioCards[idx].text.includes(sid) && h.scenarioCards[idx].text.includes(st) && h.scenarioCards[idx].text.includes('human_signoff=pending'));
      }
      assert.equal(j.rule_evaluation_meta?.schema_version, 'p3-evaluation-bundle-v1');
      assert.equal(j.overall_verdict, null);
      assert.equal(j.human_signoff, 'pending');
    }
    if(live||mode==='integration'){
      async function control(message){
        agent.stdin.write(JSON.stringify(message)+'\n');
        return receive();
      }
      const source=fs.readFileSync(path.join(__dirname,'../analysis-adapter.js'),'utf8');
      const packet=await page.evaluate(source=>{
        const standalone=new Function(source+';return P3AnalysisAdapter')();
        const inline=P3AnalysisAdapter.prepare(historyData);
        if(JSON.stringify(inline)!==JSON.stringify(standalone.prepare(historyData)))throw Error('adapter drift');
        const lines=new Set(inline.recorded_rule_evaluation.rules.flatMap(r=>r.evidence_references.map(e=>e.line)));
        return {task:'report',packet:inline,evidence_index:historyData.events.filter(e=>lines.has(e.sequence))
          .map(e=>({artifact:'events.jsonl',line:e.sequence,evidence_id:e.evidence_id,kind:e.kind}))};
      },source);
      assert.equal(await control(packet),false);
      console.log('PASS adapter parity and real preview');
      for(const pair of [before,switched,back,reload])both(pair);
      await control('restart');
      await page.reload();
      await open();
      const reopened=await capture('reopened','sample');
      both(reopened);
      assert.deepEqual(reopened.json.snapshot,before.json.snapshot);
      console.log('PASS application restart');
      await control('change');
      const changed=await capture('changed','sample');
      assert.equal(changed.json.task.id,tid);
      assert.equal(changed.html.fields['任务 ID'],tid);
      assert.equal(changed.json.snapshot,null);
      assert.equal(changed.json.analyses[0].result,null);
      assert.equal(changed.json.recorded_rule_evaluation,null);
      assert.equal(changed.json.business_scenario_evaluation,null);
      assert.equal(changed.html.facts,null);
      assert.equal(changed.html.business,null);
      assert.deepEqual(changed.html.scenarioCards,[]);
      assert.deepEqual(changed.html.rules,[]);
      assert(!changed.html.analyses.join('').includes(summary));
      assert(changed.html.limits.includes('材料已变化'));
      assert(changed.json.report_limits.some(l=>l.includes('材料已变化')));
      console.log('PASS stale material suppression');
      if(live){
        const [badId,badRun]=await control('unsupported');
        await page.reload();
        await page.locator('#task-list button').filter({hasText:'Unsupported'}).click();
        await page.waitForSelector('#task-json');
        const j=await read('json'), h=await read('html');
        assert.deepEqual([j.task.id,j.task.run_id,h.fields['任务 ID'],h.fields['离线运行']],
                         [badId,badRun,badId,badRun]);
        assert.equal(j.recorded_rule_evaluation,null);
        assert.equal(j.business_scenario_evaluation,null);
        assert.equal(j.overall_verdict,null);
        assert.equal(j.snapshot,null);
        assert.equal(h.business,null);
        assert.deepEqual(h.scenarioCards,[]);
        assert.deepEqual(h.rules,[]);
        assert(j.report_limits.length>0&&h.limits.includes(j.report_limits[0]));
        assert(!h.body.includes('PASS'));
        console.log('PASS unsupported task attachment suppressed');
      }
      return;
    }
    const cases = mode === 'normal' ? [
      ['T06 paired download',()=>both(before)],
      ['T08 return and reopen',()=>{ both(back); both(reload); }]
    ] : [
      ['T05 F024 JSON',()=>[before,switched,back,reload].forEach(checkJSON)],
      ['T05 F024 HTML',()=>[before,switched,back,reload].forEach(checkHTML)]
    ];
    for (const [name,test] of cases) {
      try { test(); console.log('PASS',name); }
      catch (e) {
        if (!(e instanceof assert.AssertionError)) throw e;
        console.error('FAIL',name,e.message);
        process.exitCode = 1;
      }
    }
  } finally {
    agent.stdin.end();
    if (browser) await browser.close();
    if (await done !== 0) throw Error('Test service failed');
  }
}
main().catch(e=>{console.error('ERROR',e); process.exitCode=2;});
