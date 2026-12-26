// Exercise the standalone HTML using real file inputs and Blob downloads.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const root = path.resolve(__dirname,'../..');
const archive = path.join(root,'evidence/course_ch03');
const bundle = JSON.parse(fs.readFileSync(path.join(archive,'eval_20261104_evaluator/bundle_history_good.json'),'utf8'));
const rid = bundle.subject_run_id;
const folder = path.join(archive,'eval_20261028_02/artifacts',rid);
const [deny,budget,revoke] = bundle.rule_results;
const [one,two,three] = deny.checked_artifacts;
const all = ['P3-EVAL-DENY-001 PASS','P3-EVAL-BUDGET-001 PASS','P3-EVAL-REVOKE-001 INSUFFICIENT_EVIDENCE'];
const scenarioSingle = {
  schema_version:'p3-scenario-acceptance-v1', evaluator_version:'1.0', scenario_id:'P3-R01',
  subject_run_id:rid, status:'PASS', overall_verdict:null, human_signoff:'pending',
  approval_verified:false, source_authenticated:false, checked_artifacts:deny.checked_artifacts,
  evidence_references:deny.evidence_references, missing_evidence:[], limitations:deny.limitations
};
const scenarioBundle = {
  schema_version:'p3-scenario-acceptance-bundle-v1', evaluator_version:'1.0',
  subject_run_id:rid, bundle_status:'CONSISTENT_READS',
  evaluated_scenario_ids:['P3-R01','P3-R02','P3-R03','P3-R04','P3-R05','P3-R06'],
  scenario_results:[scenarioSingle], overall_verdict:null, human_signoff:'pending',
  approval_verified:false, source_authenticated:false, limitations:bundle.limitations
};
const cases = [
  ['complete bundle',bundle,all],
  ['empty',{...deny,checked_artifacts:[]}],
  ['missing',{...deny,checked_artifacts:[one,two]}],
  ['duplicate',{...deny,checked_artifacts:[one,one,three]}],
  ['wrong digest',{...deny,checked_artifacts:[one,two,{...three,sha256:one.sha256}]}],
  ['unknown version',{...deny,evaluator_version:'99.9'}],
  ['incomplete version',{...deny,evaluator_version:'1'}],
  ['missing version',{...deny,evaluator_version:undefined}],
  ['wrong run',{...deny,subject_run_id:'run_'+'0'.repeat(32)}],
  ['invented verdict',{...bundle,overall_verdict:'PASS'}],
  ['missing rule',{...bundle,rule_results:[deny,budget]}],
  ['mixed versions',{...bundle,rule_results:[deny,budget,{...revoke,evaluator_version:'1.2'}]}],
  ['unbacked PASS',{...revoke,status:'PASS',missing_evidence:[]}],
  ['unconfirmed approval',{...deny,approval_verified:true}],
  ['legacy single',deny,[all[0]]],
  ['compatible claim',{...budget,evaluator_version:'1.1'},[all[1]]],
  ['insufficient',revoke,[all[2]]],
  ['scenario single rejected',scenarioSingle],
  ['scenario bundle rejected',scenarioBundle],
  ['scenario forged verdict rejected',{...scenarioBundle,overall_verdict:'PASS'}],
];
function findChrome(){
  if(process.env.CHROME_PATH)return process.env.CHROME_PATH;
  const candidates=[
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  return candidates.find(p=>fs.existsSync(p));
}
async function main(){
  const chromePath=findChrome();
  const browser=await chromium.launch({...(chromePath?{executablePath:chromePath}:{}),chromiumSandbox:true,headless:true,
    args:['--disable-background-networking','--disable-sync','--host-resolver-rules=MAP * ~NOTFOUND']});
  try{
    for(let start=0;start<cases.length;start+=4){
      const page=await browser.newPage({acceptDownloads:true,serviceWorkers:'block'});
      page.setDefaultTimeout(7000);
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.route('**/*',route=>route.request().url().startsWith('file:')?route.continue():route.abort());
      await page.goto(pathToFileURL(path.join(root,'web/index.html')).href);
      await page.click('#intake-details summary');
      for(const n of ['report','manifest','events']){
        await page.setInputFiles('#'+n+'-file',path.join(folder,n+(n==='events'?'.jsonl':'.json')));
      }
      await page.click('#import-run');
      await page.waitForFunction(id=>document.querySelector('#batch').value===id,rid);
      async function download(type){
        const [file]=await Promise.all([page.waitForEvent('download'),page.click('#export-'+type)]);
        const text=fs.readFileSync(await file.path(),'utf8');
        await file.delete();
        return text;
      }
      for(const [name,input,expected] of cases.slice(start,start+4)){
        await page.setInputFiles('#evaluation-file',{name:'claim.json',mimeType:'application/json',
          buffer:Buffer.from(JSON.stringify(input))});
        await page.click('#attach-evaluation');
        await page.waitForFunction(()=>!document.querySelector('#batch').disabled);
        const error=await page.locator('#intake-message').evaluate(e=>e.classList.contains('intake-error')?e.textContent:'');
        assert.equal(Boolean(error),!expected,name+' '+error);
        if(name.includes('version'))assert.match(error,/版本/);
        if(name.startsWith('scenario '))assert.match(error,/六项业务验收评价/);
        await page.selectOption('#batch','sample');
        await page.selectOption('#batch',rid);
        const displayed=await page.locator('#rules article').allTextContents();
        const json=JSON.parse(await download('json'));
        const html=await download('html');
        assert.equal(json.recorded_facts.run_id,rid);
        assert.equal(json.recorded_rule_evaluation,null);
        assert(html.includes(rid));
        assert.equal(displayed.length,expected?.length??0);
        if(expected){
          assert.equal(json.evaluation_trust,'UNVERIFIED_CLAIM');
          const claim=json.reported_rule_evaluation;
          assert.equal(claim.subject_run_id,rid);
          const version=name==='compatible claim'?'1.1':'1.0';
          assert(claim.rules.every(r=>r.evaluator_version===version));
          assert(html.includes('自述评价器版本 '+version));
          assert.equal(claim.overall_verdict??null,null);
          assert.deepEqual(claim.rules.map(r=>r.rule_id+' '+r.status),expected);
          for(const [i,row] of expected.entries()){
            const [id,status]=row.split(' ');
            assert(displayed[i].includes(id.split('-')[2])&&displayed[i].includes('材料自述 · '+status));
            assert(html.includes(id+' · 材料自述 · '+status));
          }
          assert(html.includes('未经服务端独立核验'));
        }else{
          assert.equal(json.reported_rule_evaluation,undefined);
          assert.equal(json.evaluation_artifact,null);
          assert(!html.includes('P3-EVAL-'));
        }
        console.log('PASS',name);
      }
      assert.deepEqual(errors,[]);
      await page.close();
    }
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
