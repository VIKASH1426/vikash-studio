import {createRequire} from 'node:module'
import {spawn,execFileSync} from 'node:child_process'
import {createInterface} from 'node:readline'
import {once} from 'node:events'
import assert from 'node:assert/strict'
const python=process.argv[2]||'python'
const path=execFileSync(python,['-c','import pathlib,playwright; print(pathlib.Path(playwright.__file__).parent/"driver/package")'],{encoding:'utf8'}).trim()
const {chromium}=createRequire(import.meta.url)(path)
const child=spawn(python,['fixture_server.py'],{stdio:['pipe','pipe','inherit']})
const responses=[]
createInterface({input:child.stdout}).on('line',line=>responses.shift()(JSON.parse(line)))
function api(d){return new Promise(resolve=>{responses.push(resolve);child.stdin.write(JSON.stringify(d)+'\n')})}
let browser
try {
 browser=await chromium.launch({timeout:10000})
 const page=await browser.newPage({viewport:{width:1380,height:900}})
 page.setDefaultTimeout(6000)
 const errors=[]
 page.on('pageerror',err=>errors.push(String(err)))
 page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text)})
 page.on('dialog',d=>d.accept('Reviewed fixture'))
 await page.route('**/*',async route=>{
  let req=route.request()
  if(req.url()==='https://studio.test/')return route.fulfill({contentType:'text/html',body:(await api({op:'html'})).value})
  if(req.url()==='https://studio.test/api'){
   let result=await api(req.postDataJSON())
   return route.fulfill({status:result.error?400:200,json:result.error?result:result.value})
  }
  return route.abort()
 })
 await page.goto('https://studio.test/')
 const click=label=>page.getByText(label,{exact:true}).first().click()
 const shot=name=>page.screenshot({path:'.checkpoint/v72-'+name+'.png',animations:'disabled'})
 const fits=async name=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' overflow')
 await page.locator('.occupant').first().click();await click('Close')
 await page.keyboard.press('Control+k');await page.locator('#command').fill('preferences');await page.keyboard.press('Enter')
 await page.locator('[name=theme]').selectOption('Midnight');await click('Save preferences')
 async function globals72(){
  for(const name of ['Projects','Team','Headquarters']){
   await page.locator('#top .tabs').getByText(name,{exact:true}).click()
   await page.waitForTimeout(250)
   await fits(name)
   assert.ok((await page.locator('#view').innerText()).trim().length>0)
  }
 }
 await shot('home')
 await globals72()
 await click('Try incident tracker');await click('Details');await click('Run checks');await page.waitForTimeout(700)
 await page.locator('.board .tag',{hasText:'Review'}).waitFor()
 await click('Details');assert.match(await page.locator('dialog').innerText(),/Ran 2 tests/)
 await click('View handoff');await click('Close')
 await click('Testing');await click('Discover checks');await page.locator('[name=check7]').first().check();await click('Trust selected checks')
 await page.locator('dialog').waitFor({state:'hidden'})
 await click('Task board');await click('Details');await click('Run checks');await page.waitForTimeout(700)
 await page.locator('.board .tag',{hasText:'Review'}).waitFor()
 await click('Details');await click('Accept')
 await page.locator('.board .tag',{hasText:'Done'}).waitFor()
 await click('Code Map');await page.locator('.symbols button',{hasText:'report'}).first().click()
 await page.locator('#snippet',{hasText:'def report'}).waitFor()
 await click('Network / direct');await page.locator('path.orbit').first().waitFor()
 await shot('graph')
 await click('Analytics');await click('Estimate Markdown');await page.getByText('Markdown inventory',{exact:true}).waitFor();await click('Close');await page.locator('.stage7[data-stage=verify]',{hasText:'verify'}).first().click()
 await page.getByText('Execution evidence',{exact:true}).waitFor();assert.match(await page.locator('dialog').innerText(),/unittest/)
 await click('Close');await shot('ledger')
 await click('Settings');await click('Execution policy');await page.locator('#depth7').selectOption('Balanced');await click('Apply policy')
 await page.locator('dialog').waitFor({state:'hidden'})
 const fid=await page.evaluate(()=>localStorage.project)
 assert.equal((await api({op:'schemaFixture',id:fid})).value,true)
 async function hub(mobile){
  await page.locator('nav').getByText('Knowledge Hub',{exact:true}).click()
  await page.locator('[data-tab="Knowledge"]').click()
  await page.locator('#hresults').waitFor()
  await shot('knowledge'+mobile)
  for(const tab of ['Blueprint','Database','Timeline','Errors','Reports','Efficiency','Privacy','Teach Me']){
   const started=performance.now()
   await page.locator('[data-tab="'+tab+'"]').click()
   if(tab==='Blueprint'){
    await page.locator('.hnode').first().waitFor()
    console.log('Blueprint'+mobile+' fixture render ms',Math.round(performance.now()-started))
   }
   await page.waitForTimeout(170)
   await fits(tab)
   if(tab==='Blueprint'){await shot('blueprint'+mobile);await page.locator('.hnode').first().click()}
   if(tab==='Database'){
     await click('Inspect')
     await page.locator('#hermap .hnode',{hasText:'incident'}).click()
     await page.locator('#hdetail',{hasText:'owner_id'}).waitFor()
     await shot('schema'+mobile)
     await click('Save snapshot')
     await page.getByText(/Snapshot saved/).first().waitFor()
   }
   if(tab==='Timeline'){await click('Play');await click('Pause')}
   if(tab==='Teach Me'){await page.locator('#hq').fill('report');await click('Explain locally');await page.locator('#hanswer',{hasText:'def report'}).waitFor()}
  }
 }
 for(const name of ['Changes','Overview','Requirements','Architecture','Memory','Virtual office','Run history']){
   await page.locator('nav').getByText(name,{exact:true}).click()
   await page.waitForTimeout(200)
   await fits(name)
 }
 await hub('')
 await page.setViewportSize({width:390,height:844});await page.emulateMedia({reducedMotion:'reduce'})
 await hub('-mobile')
 for(const name of ['Changes','Overview','Requirements','Task board','Code Map','Architecture','Memory','Analytics','Testing','Virtual office','Run history','Settings']){
   await page.locator('nav').getByText(name,{exact:true}).click()
   await page.waitForTimeout(250)
   await fits(name)
   if(name==='Analytics')await shot('mobile')
 }
 await globals72()
 assert.deepEqual(errors,[])
 console.log('Chromium passed: fixture API, navigation, keyboard, verification, acceptance, graph, ledger, mobile widths.')
} finally {
 if(browser)await browser.close()
 child.stdin.end()
 if(child.exitCode===null)await once(child,'exit')
}


