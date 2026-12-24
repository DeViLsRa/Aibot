import crypto from 'node:crypto';
process.env.ENCRYPTION_KEY=crypto.randomBytes(32).toString('hex');
process.env.CATALOG_SYNC_DISABLED='1';
const {initDb,getDb,getUnifiedApiKey,setSetting}=await import('./server/dist/db/index.js');
const {applyDeclarativeConfig}=await import('./server/dist/services/declarative-config.js');
const {createApp}=await import('./server/dist/app.js');
initDb(':memory:');
const db=getDb();
db.prepare('UPDATE models SET enabled=0').run();
db.prepare('UPDATE fallback_config SET enabled=0').run();
setSetting('keyless_defaults','skip');
setSetting('enable_mcp','1');
const config={
 customProviders:[
 
 {baseUrl:'http://127.0.0.1:33084/v1',label:'Local Qwen',models:[{model:'qwen2.5-coder-local',contextWindow:4096}]}
 ],
 routing:{strategy:'priority'},
 fallback:[
 
 {platform:'custom',modelId:'qwen2.5-coder-local',endpoint:'http://127.0.0.1:33084/v1',priority:2,enabled:true}
 ]
};
const setup=applyDeclarativeConfig(config);
console.log('config',JSON.stringify(setup));
const app=createApp();
const server=app.listen(33082,'127.0.0.1');
await new Promise(r=>server.once('listening',r));
const key=getUnifiedApiKey();
const base='http://127.0.0.1:33082';
async function call(path,body) {
 const r=await fetch(base+path,{method:body?'POST':'GET',headers:{'Authorization':'Bearer '+key,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(90000)});
 const obj=await r.json();return {status:r.status,body:obj};
}
try{
 const models=await call('/v1/models'); console.log('models status',models.status,models.body?.data?.map(m=>m.id));
 const m=await call('/mcp',{jsonrpc:'2.0',id:1,method:'tools/list'});console.log('MCP tool count',m.body?.result?.tools?.length,'ask available',m.body?.result?.tools?.some(t=>t.name==='ask_freellmapi'));
 const p=await call('/v1/chat/completions',{model:'auto',messages:[{role:'user',content:'Reply with exactly OK'}],max_tokens:256,stream:false});
 console.log('Local FreeLLMAPI auto response',p.status,p.body?.model,p.body?.choices?.[0]?.message?.content,p.body?.error?.message?.slice(0,200));
 const l=await call('/v1/chat/completions',{model:'qwen2.5-coder-local',messages:[{role:'user',content:'Reply with exactly the number 42'}],max_tokens:48,stream:false});
 console.log('Local model response',l.status,l.body?.model,l.body?.choices?.[0]?.message?.content,l.body?.error?.message?.slice(0,200));
 const q=await call('/mcp',{jsonrpc:'2.0',id:3,method:'tools/call',params:{name:'ask_freellmapi',arguments:{prompt:'Reply with exactly OK',model:'auto',temperature:0,max_tokens:32}}});
 console.log('MCP inference',q.status,JSON.stringify(q.body?.result?.structuredContent||q.body?.result));
 if(q.status!==200 || q.body?.result?.isError || q.body?.result?.structuredContent?.answer?.trim()!=='OK') process.exitCode=1;
}finally {server.closeAllConnections();server.close();}
