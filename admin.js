'use strict';
const repo = 'himanshugiria-cell/bme-262me3-08';
const base = 'https://api.github.com/repos/' + repo;
const tokenKey = repo + '/pat';
const assignmentPath = 'data/assignments.json', configPath = 'data/course-config.json';
const $ = selector => document.querySelector(selector);
const status = message => { $('#status').textContent = message; };
let pending, busy = false;
async function api(path, body, anonymous=false) {
  const headers = {Accept:'application/vnd.github+json'};
  if (!anonymous) headers.Authorization = 'Bearer ' + localStorage.getItem(tokenKey);
  if (body) headers['Content-Type'] = 'application/json';
  const r = await fetch(base + path, {method:body?'PUT':'GET',headers,cache:'no-store',body:body && JSON.stringify(body)});
  if (!r.ok) throw Object.assign(Error('GitHub returned ' + r.status + '. Check token access and refresh before retrying.'),{status:r.status});
  return r.json();
}
async function read(path) {
  const file = await api('/contents/' + path + '?ref=main');
  return {sha:file.sha, value:JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(file.content), c=>c.charCodeAt(0))))};
}
function base64(blob) {
  return new Promise((resolve,reject)=>{
    const reader = new FileReader();
    reader.onload = ()=>resolve(reader.result.split(',')[1]);
    reader.onerror = ()=>reject(Error('Could not read the file.'));
    reader.readAsDataURL(blob);
  });
}
async function update(path,message,edit) {
  for (let attempt=0; attempt<4; attempt++) {
    const {sha,value} = await read(path);
    const next = edit(value);
    if (!next) return null;
    const content = await base64(new Blob([JSON.stringify(next,null,2)+'\n']));
    try {return await api('/contents/'+path,{branch:'main',message,sha,content});}
    catch(e){if(e.status!==409 || attempt===3) throw e;}
  }
}
function customVisibility() { $('#customLabel').hidden = $('#section').value !== 'Custom'; }
$('#section').onchange = customVisibility;
async function refresh() {
  const [course, assignments] = await Promise.all([read(configPath),read(assignmentPath)]);
  const section = $('#section');
  section.value = course.value.section;
  if (!section.value) section.value='Custom';
  $('#custom').value = course.value.section;
  customVisibility();
  $('#list').replaceChildren();
  for (const a of assignments.value.slice().reverse()) {
    const li=document.createElement('li'), button=document.createElement('button');
    li.textContent=a.title; button.textContent='Remove';
    button.onclick=()=>action(async()=>{
      if (!confirm('Remove '+a.title+' from the portal?')) return;
      await update(assignmentPath,'Remove assignment',items=>items.some(x=>x.id===a.id)?items.filter(x=>x.id!==a.id):null);
      await refresh(); status('Entry removed. No class email requested.');
    });
    li.append(button); $('#list').append(li);
  }
  if (!assignments.value.length) $('#list').textContent='No assignments published.';
  $('main').hidden=false; $('#login').hidden=true; $('#logout').hidden=false;
}
async function action(work) {
  if (busy) return;
  busy=true; $('main').inert=true;
  try {await work();} catch(e){status(e.message);} finally {busy=false; $('main').inert=false;}
}
$('#logout').onclick=()=>{localStorage.removeItem(tokenKey); location.reload();};
$('#login').onsubmit=e=>{e.preventDefault();action(async()=>{
  localStorage.setItem(tokenKey,$('#pat').value.trim()); $('#pat').value=''; $('#logout').hidden=false;
  await refresh();status('Signed in.');
});};
$('#settings').onsubmit=e=>{e.preventDefault();action(async()=>{
  const section=$('#section').value==='Custom'?$('#custom').value.trim():$('#section').value;
  if(!section) throw Error('Enter a section name.');
  await update(configPath,'Update course section',config=>({...config,section}));
  await refresh(); document.querySelectorAll('[data-course="label"]').forEach(async el=>{
    const c=await courseReady;el.textContent=[c.courseCode,c.semester,section].join(' · ');
  });status('Section saved. Pages will update after deployment.');
});};
const form=$('#publish');
form.oninput=()=>{pending=null;};
form.onsubmit=e=>{e.preventDefault();action(async()=>{
  const fields=form.elements, file=fields.file.files[0], due=new Date(fields.deadline.value+':00+05:30');
  if (!fields.title.value.trim() || due<=new Date()) throw Error('Enter a title and a future deadline.');
  if(!file.size || file.size>20*1024*1024 || !/\.(pdf|docx|zip)$/i.test(file.name)) throw Error('Choose a supported, nonempty file up to 20 MiB.');
  if(!pending){
    const id=crypto.randomUUID();
    pending={entry:{id,title:fields.title.value.trim(),releaseDate:new Date().toISOString(),dueDate:due.toISOString(),filePath:'assets/assignments/'+id+'-'+file.name.replace(/[^A-Za-z0-9._-]/g,'-').slice(-120),notes:fields.notes.value.trim(),notify:fields.notify.checked}};
  }
  const a=pending.entry;
  $('#run').hidden=true;
  if(!pending.uploaded){
    status('Uploading file…');
    const encoded=await base64(file);
    try {await api('/contents/'+a.filePath,{branch:'main',message:'Upload assignment file',content:encoded});}
    catch(e){
      if (![409,422].includes(e.status)) throw e;
      const existing=await api('/contents/'+a.filePath+'?ref=main');
      const digest=await crypto.subtle.digest('SHA-1',await new Blob(['blob '+file.size+'\0',file]).arrayBuffer());
      if(existing.sha!==Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('')) throw e;
    }
    pending.uploaded=true;
  }
  status('File uploaded. Updating assignment list…');
  const result=await update(assignmentPath,'Publish '+a.title,items=>items.some(x=>x.id===a.id)?null:[...items,a]);
  pending=null;form.reset();
  status(a.notify?'Published. Checking notification workflow…':'Published with class email turned off.');
  if(a.notify){
    const link=$('#run'),sha=result?.commit.sha;
    link.href='https://github.com/'+repo+'/actions/workflows/notify-assignment.yml';link.hidden=false;link.textContent='View notification workflow';
    let found=false;
    for(let attempt=0;sha && attempt<6;attempt++){
      try {
        const data=await api('/actions/workflows/notify-assignment.yml/runs?head_sha='+sha,undefined,true);
        if(data.workflow_runs.length){link.href=data.workflow_runs[0].html_url;link.textContent='View this Actions run';found=true;break;}
      }catch{break;}
      await new Promise(resolve=>setTimeout(resolve,2000));
    }
    status(found?'Published. Notification workflow triggered. Check the run for delivery status.':'Published. Notification requested. Check the workflow for run status.');
  }
  await refresh();
});};
if(localStorage.getItem(tokenKey)){ $('#logout').hidden=false;action(refresh); }
