import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {LineChart,Line,ResponsiveContainer,CartesianGrid,XAxis,YAxis,Tooltip} from 'recharts'
import {Activity,Cpu,MemoryStick,HardDrive,Timer,BrainCircuit,ShieldCheck,History,FileText} from 'lucide-react'
import './style.css'

const fields=[['cpu_pct','CPU',Cpu,'#58ddca'],['mem_pct','Memory',MemoryStick,'#a495ff'],['disk_pct','Disk used',HardDrive,'#68b6ff'],['latency_ms','Latency',Timer,'#ffc078']]
const clock=t=>new Date(t).toLocaleTimeString('en-GB')
const tone=s=>['UP','NORMAL','recovered'].includes(s)?'good':'warn'
function Chart({rows,latency}){
  const list=latency?fields.slice(3):fields.slice(0,3)
  return <article>
    <h2>{latency?'Response time · ms':'Resource usage · %'}</h2>
    <div className="legend">{list.map(([key,label,,color])=><span key={key} style={{color}}>● {label}</span>)}</div>
    {rows.some(r=>list.some(([key])=>r[key]!=null))?
    <ResponsiveContainer width="100%" height={184}>
      <LineChart data={rows} margin={{top:8,right:14,bottom:0,left:-15}}>
        <CartesianGrid vertical={false} stroke="#263345" strokeDasharray="4 4"/>
        <XAxis dataKey="timestamp" tickFormatter={clock} minTickGap={42} tickMargin={9} />
        <YAxis domain={latency?[0,'auto']:[0,100]}/>
        <Tooltip labelFormatter={clock} contentStyle={{background:'#101928',border:'1px solid #334258',borderRadius:9}}/>
        {list.map(([key,label,,color])=><Line key={key} name={label} dataKey={key} stroke={color} strokeWidth={2} dot={rows.length<8} isAnimationActive={false}/>)}
      </LineChart>
    </ResponsiveContainer>:<p className="empty">{latency?'No response times in this window':'Waiting for monitor samples'}</p>}
  </article>
}
function Agent({audits}){
  const [all,toggle]=useState(false)
  const a=audits[0]
  if(!a)return <article><h2><History/>Agent history</h2><p>Waiting for agent events.</p></article>
  return <article>
    <div className="row"><h2><History/>Agent history</h2>
    <small>{a.run}</small></div>
    <p>Docker lab · Time from simulated crash to recorded outcome</p>
    {a.incidents.map((i,j)=><div className="incident" key={j}>#{i.number} <b className={tone(i.outcome)}>{i.outcome}</b> <strong>{i.seconds==null?'—':i.seconds.toFixed(2)+' s'}</strong></div>)}
    <details open><summary>Audit timeline · {a.events.length} events</summary>
    <label><input type="checkbox" checked={all} onChange={e=>toggle(e.target.checked)}/> Include tool requests and probes</label>
    <div className="events">{a.events.filter(e=>all||!['probe','tool_requested'].includes(e.event)).map((e,i)=>
      <div key={i}><time>{clock(e.time)}</time> {e.event.replaceAll('_',' ')} <small>{e.detail.replaceAll('_',' ')}</small></div>)}</div></details>
  </article>
}
function App(){
  const [run,select]=useState('')
  const [data,set]=useState({samples:[],warnings:[],audits:[]}),[offline,fail]=useState(false),[size,range]=useState(60)
  useEffect(()=>{
    let timer,done=false
    async function load(){
      try{
        const res=await fetch('/api/dashboard?run='+encodeURIComponent(run),{signal:AbortSignal.timeout(6000)})
        if(!res.ok)throw Error()
        const snapshot=await res.json(); if(done)return; set(snapshot)
        fail(false)
      }catch{if(!done)fail(true)}
      if(!done)timer=setTimeout(load,2000)
    }
    load()
    return ()=>{done=true;clearTimeout(timer)}
  },[run])
  const {samples,diagnosis:d,ml}=data
  const last=samples.at(-1), age=Date.parse(data.now)-Date.parse(last?.timestamp)
  const live=!data.finished&&!offline&&age>=-1000&&age<10000
  const rows=samples.slice(-size)
  const up=rows.filter(r=>r.status==='UP').length
  return <main>
    <header className="row"><div className="brand"><Activity/> Sentinel <span>AI</span></div>
    <small><ShieldCheck size={17}/> Read only · {offline?'API offline':data.now?'Synced '+clock(data.now):'Connecting'}</small></header>
    <section className="row"><div><h1>Recovery lab</h1>
    <small>{last?data.source+' / '+last.run_id+' · '+new Date(last.timestamp).toLocaleString():'Waiting for lab readings'}</small></div>
    <div className="row"><select aria-label="Lab run" value={run} onChange={e=>select(e.target.value)}><option value="">Latest run</option>{data.runs?.map(r=><option key={r}>{r}</option>)}</select><b className={live?'good':'muted'}>{offline?'Disconnected':live?'Live':last?'Archived':'Waiting'}</b>
    {last&&<b className={tone(last.status)}>{live?'HTTP':'Last HTTP'} {last.status}</b>}</div></section>
    {data.phase&&<div className="phase"><strong>{data.phase}</strong> · {data.run} · Host resources and container HTTP probes</div>}
    {offline&&<p role="alert">Dashboard API unavailable. Showing the last snapshot while reconnecting.</p>}
    {data.warnings.map(w=><p key={w} role="alert">{w}</p>)}
    <div className="grid cards">{fields.map(([key,label,Icon,color],i)=>{
      const n=last?.[key]
      return <article key={key} style={{'--accent':color}}><h2><Icon/>{label}</h2>
      <strong>{n==null?'—':n.toFixed(1)} <small>{i===3?'ms':'%'}</small></strong>
      {i!==3?<div className="track"><div style={{width:Math.min(100,n||0)+'%'}}/></div>:<small>{rows.length?up+' / '+rows.length+' probes UP':'No probes'}</small>}</article>
    })}</div>
    <section className="row"><h2>Telemetry</h2><div>{[30,60,180].map(n=><button key={n} aria-pressed={size===n} onClick={()=>range(n)}>{n} samples</button>)}</div></section>
    <div className="grid"><Chart rows={rows}/><Chart rows={rows} latency/></div>
    <section><h2>Analysis & recovery</h2></section>
    <div className="grid"><div className="stack">
      <article><div className="row"><h2><BrainCircuit/>ML signal</h2>{ml&&<b className={tone(ml.prediction)}>{ml.prediction}</b>}</div>
      {ml?<><p>{ml.model} · Score <strong>{Number(ml.score).toFixed(3)}</strong> / Threshold {ml.threshold}</p>
      <small>Alert threshold · {clock(ml.timestamp)} · {ml.sample_id===last.sample_id?'Matches displayed sample':'Earlier sample'}</small></>:<p>Waiting for six consecutive samples.</p>}</article>
      <article><h2><FileText/>Qwen diagnosis</h2>{d?<><p>Incident {d.incident} · {d.run}</p>
      <b className="muted">{d.severity}</b> <b className="muted">{d.action}</b><p>{d.summary}</p><small>History retrieved · {d.history.join(', ')||'None'}</small>
      <details><summary>Suspected cause</summary><p>{d.cause}</p></details></>:<p>No diagnosis for this incident yet.</p>}</article>
    </div><Agent audits={data.audits}/></div>
  </main>
}
createRoot(document.getElementById('root')).render(<App/>)
