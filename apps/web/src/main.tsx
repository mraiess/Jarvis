import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

type Row = Record<string,string|number|null>;
const base='/api/v1';
async function api(path:string, method='GET', body?:unknown) {
  const r=await fetch(base+path,{method,headers:{'Content-Type':'application/json','X-Jarvis-Request':'1'},body:body===undefined?undefined:JSON.stringify(body)});
  if(!r.ok) throw new Error(r.status===401?'Please sign in':`Request failed (${r.status})`);
  return r.json();
}
function App(){
 const [signed,setSigned]=useState(false),[loading,setLoading]=useState(true);
 const [page,setPage]=useState('Overview'),[error,setError]=useState('');
 const [data,setData]=useState<Record<string,Row[]>>({});
 const [password,setPassword]=useState(''),[title,setTitle]=useState(''),[due,setDue]=useState(''),[subject,setSubject]=useState(''),[value,setValue]=useState(''),[message,setMessage]=useState('');
 const [reply,setReply]=useState('');
 const [paused,setPaused]=useState(false),[editing,setEditing]=useState('');
 async function refresh(){
   try {
    const paths=['tasks','memory','events','conversations','approvals','devices'];
    const entries=await Promise.all(paths.map(async p=>[p,await api('/'+p)] as const));
    const sys=await api('/system');setPaused(sys.paused);setData(Object.fromEntries(entries));setSigned(true);
   } catch(e){setSigned(false);setError(String(e));}
   finally{setLoading(false);}
 }
 useEffect(()=>{refresh();},[]);
 useEffect(()=>{if(!signed)return; const id=setInterval(()=>{refresh();},5000);return()=>clearInterval(id);},[signed]);
 async function run(fn:()=>Promise<void>){setError('');try{await fn();}catch(e){setError(String(e));}}
 if(loading)return <main>Connecting…</main>;
 if(!signed)return <main className="login"><section><small>JARVIS / PRIVATE ACCESS</small><h1>Command center</h1><p>Sign in to your local workspace.</p>
 <form onSubmit={e=>{e.preventDefault();run(async()=>{await api('/auth/login','POST',{password});setPassword('');await refresh();});}}>
 <label>Owner password<input type="password" required value={password} onChange={e=>setPassword(e.target.value)}/></label><button>Sign in</button></form>{error&&<p role="alert">{error}</p>}</section></main>;
 const nav=['Overview','Chat','Tasks','Memory','Activity','Devices','Approvals','Settings'];
 const taskList=<div>{(data.tasks||[]).map(t=><article key={String(t.id)}><strong>{t.title}</strong><span>{t.status} · {new Date(Number(t.due)*1000).toLocaleString()}</span>{t.status==='pending'&&<><button className="quiet" onClick={()=>{setEditing(String(t.id));const d=new Date(Number(t.due)*1000);setDue(new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16));}}>Reschedule</button><button className="quiet" onClick={()=>run(async()=>{await api('/tasks/'+t.id,'DELETE');await refresh();})}>Cancel</button></>}</article>)}{!data.tasks?.length&&<p>No tasks yet. Create a reminder in Tasks.</p>}</div>;
 return <div className="shell"><aside><div className="brand">◈ JARVIS</div><small>COMMAND CENTER</small><nav>{nav.map(n=><button className={page===n?'active':''} key={n} onClick={()=>{setPage(n);setEditing('');}}>{n}</button>)}</nav><button className="quiet" onClick={()=>run(async()=>{await api('/auth/logout','POST');setSigned(false);})}>Sign out</button></aside>
 <main><header><small>PRIVATE WORKSPACE / {page.toUpperCase()}</small><span className="badge">● Mock provider</span><button className="quiet" onClick={()=>run(async()=>{await api(paused?'/resume':'/stop','POST');await refresh();})}>{paused?'Resume jobs':'Stop jobs'}</button></header><h1>{page}</h1>{error&&<p role="alert">{error}</p>}
 {page==='Overview'&&<><p>Your local command center.</p><div className="stats"><section><small>Pending tasks</small><h2>{data.tasks?.filter(t=>t.status==='pending').length||0}</h2></section><section><small>Memory entries</small><h2>{data.memory?.length||0}</h2></section><section><small>Devices</small><h2>Unpaired</h2></section></div><section><h2>Tasks</h2>{taskList}</section></>}
 {page==='Tasks'&&<section><form onSubmit={e=>{e.preventDefault();run(async()=>{await api(editing?'/tasks/'+editing:'/tasks',editing?'PATCH':'POST',editing?{due,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone}:{title,due,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone});setEditing('');setTitle('');setDue('');await refresh();});}}>
 {!editing&&<label>Reminder title<input required value={title} onChange={e=>setTitle(e.target.value)}/></label>}<label>Local date and time<input type="datetime-local" required value={due} onChange={e=>setDue(e.target.value)}/></label><button>{editing?'Save schedule':'Create reminder'}</button>{editing&&<button type="button" onClick={()=>setEditing('')}>Cancel edit</button>}</form>{taskList}</section>}
 {page==='Chat'&&<section><p>Deterministic mock. Create a reminder with /remind followed by a JSON object with title and due.</p><form onSubmit={e=>{e.preventDefault();run(async()=>{const r=await api('/conversations','POST',{content:message});setReply(r.content);setMessage('');await refresh();});}}><label>Message<input required value={message} onChange={e=>setMessage(e.target.value)}/></label><button>Send</button></form>{reply&&<article>{reply}</article>}<h2>Conversation history</h2>{(data.conversations||[]).map(m=><article key={String(m.id)}><small>{m.role}</small>{m.content}</article>)}</section>}
 {page==='Memory'&&<section><form onSubmit={e=>{e.preventDefault();run(async()=>{await api(editing?'/memory/'+editing:'/memory',editing?'PATCH':'POST',{subject,value});setEditing('');setSubject('');setValue('');await refresh();});}}><label>Subject<input required value={subject} onChange={e=>setSubject(e.target.value)}/></label><label>Fact<input required value={value} onChange={e=>setValue(e.target.value)}/></label><button>Save memory</button>{editing&&<button type="button" onClick={()=>setEditing('')}>Cancel edit</button>}</form>{data.memory?.map(m=><article key={String(m.id)}><strong>{m.subject}</strong><p>{m.value}</p><button className="quiet" onClick={()=>{setEditing(String(m.id));setSubject(String(m.subject));setValue(String(m.value));}}>Edit</button><button className="quiet" onClick={()=>run(async()=>{await api('/memory/'+m.id,'DELETE');await refresh();})}>Forget</button></article>)}</section>}
 {page==='Activity'&&<section>{[...(data.events||[])].reverse().map(e=><article key={String(e.id)}>{e.type} · {new Date(Number(e.created)*1000).toLocaleString()}</article>)}{!data.events?.length&&<p>No activity yet.</p>}</section>}
 {page==='Settings'&&<section><h2>Local workspace</h2><p>Provider: deterministic mock. Cloud inference and external connectors are disabled.</p><p>Task times use your browser timezone, {Intl.DateTimeFormat().resolvedOptions().timeZone}.</p></section>}
 {page==='Devices'&&<section><p>No paired devices. Device pairing is unavailable in this prototype.</p></section>}
 {page==='Approvals'&&<section>{!data.approvals?.length&&<p>No pending approvals. External actions are unavailable.</p>}{data.approvals?.map(a=><article key={String(a.id)}><strong>{a.target}</strong><span>Expires {new Date(Number(a.expires)*1000).toLocaleString()}</span>{(['approve','deny'] as const).map(d=><button key={d} onClick={()=>run(async()=>{await api('/approvals/'+a.id+'/'+d,'POST');await refresh();})}>{d}</button>)}</article>)}</section>}
 </main></div>
}
createRoot(document.getElementById('root')!).render(<App/>);
