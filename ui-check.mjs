// Integration check for the dashboard renderer without a graphical browser
import {createInterface} from 'node:readline'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {mkdtempSync,rmSync,readFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {once} from 'node:events'
const tmp=mkdtempSync(join(tmpdir(),'studio-check-'))
const pipe=process.argv.includes('--pipe')
const proc=spawn(process.argv[2]||'python',pipe?['fixture_server.py']:['studio.py','--no-browser'],{env:{...process.env,VIKASH_HOME:tmp,VIKASH_INTELLIGENCE:'',VIKASH_PORT:'0'},stdio:[pipe?'pipe':'ignore','pipe','inherit']})
try {
 const pending=[]
 if(pipe)createInterface({input:proc.stdout}).on('line',line=>pending.shift()(JSON.parse(line)))
 function request(d){return new Promise(resolve=>{pending.push(resolve);proc.stdin.write(JSON.stringify(d)+'\n')})}
 if(!pipe)await Promise.race([once(proc.stdout,'data'),once(proc,'exit').then(()=>{throw Error('start failed')})])
 const url=pipe?'https://studio.test':'http://127.0.0.1:'+readFileSync(join(tmp,'v7.port'),'utf8').trim()
 const html=pipe?(await request({op:'html'})).value:await (await fetch(url)).text()
 const code=html.split(/<script nonce="[^"]+">/)[1].split('</script>')[0].trim().replace(/init\(true\)$/,'')
 let elements={},events={}
 const ctx=vm.createContext({window:{},document:{getElementById:n=>elements[n]??={value:'',showModal(){},close(){}},addEventListener:(k,f)=>events[k]=f},localStorage:{},setInterval:()=>{},setTimeout,clearTimeout,console,fetch:pipe?async(p,opt)=>{let r=await request(JSON.parse(opt.body));return {ok:!r.error,json:async()=>r.error?r:r.value}}:(p,opt)=>fetch(url+p,{...opt,headers:{...opt.headers,Origin:url}})})
 vm.runInContext(code,ctx)
 await ctx.init()
 const click=(a,id='')=>events.click({target:{closest:()=>({dataset:{a,id}})}})
 await click('demo')
 assert.match(elements.view.innerHTML,/Verify incident/)
 for(let i=0;i<8;i++){
   await click('nav',String(i))
   assert.ok(elements.view.innerHTML)
   if(i===2){assert.match(elements.chart.innerHTML,/svg/);assert.match(elements.symbols.innerHTML,/validate/);assert.match(elements.snippet.textContent,/def /)}
 }
 console.log(pipe?'Passed via isolated pipe,':'Passed. Local HTTP,',' sample workspace, eight tab renderers and function inspector. No browser layout check.')
} finally {if(proc.exitCode===null){if(pipe)proc.stdin.end();else proc.kill();await once(proc,'exit')}rmSync(tmp,{recursive:true,force:true})}
