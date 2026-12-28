const $ = s => document.querySelector(s), esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const WORD = { interview: 'Interview', review: 'Needs a look', decline: 'Not a match' };
const PROOF = { done: 'Proven', not_done: 'Mentioned, not done', unclear: 'Proof not found', absent: 'Not in resume' };
let jobs = [], people = [], live = false, chosen = null, filter = null, demo = null;

async function api(path, options) {
  const r = await fetch('api' + path, options);
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw Error(typeof e.detail === 'string' ? e.detail : 'Please check what you entered'); }
  return r.json();
}

async function start() {
  try { jobs = await api('/jobs'); live = true; }
  catch { demo = await (await fetch('demo.json')).json(); jobs = demo.jobs; $('#demo').hidden = false; $('#model').textContent = demo.model; }
  $('#add').hidden = !live;
  $('#job').innerHTML = jobs.map(j => `<option value="${j.id}">${esc(j.title)}</option>`).join('');
  if (!live) $('#job').value = 'analyst';
  $('#job').onchange = () => { filter = null; load(); };
  await load();
}

async function load(keep) {
  const job = $('#job').value;
  people = live ? await api(`/jobs/${job}/candidates`) : demo.candidates.filter(c => c.job === job);
  chosen = people.find(p => p.id === keep) || people[0] || null;
  draw();
}

function draw() {
  const job = jobs.find(j => j.id === $('#job').value), n = k => people.filter(p => p.advice.choice === k).length;
  $('#need').textContent = `Needs ${job.min_years} ${job.min_years === 1 ? 'year' : 'years'} and proof that the person ` + job.must.map(x => x.text.charAt(0).toLowerCase() + x.text.slice(1)).join('; ') + '.';
  $('#counts').innerHTML = Object.keys(WORD).map(k => `<button data-k="${k}" aria-pressed="${filter === k}">${WORD[k]} ${n(k)}</button>`).join('');
  document.querySelectorAll('#counts button').forEach(b => b.onclick = () => { filter = filter === b.dataset.k ? null : b.dataset.k; draw(); });
  const shown = people.filter(p => !filter || p.advice.choice === filter);
  $('#list').innerHTML = shown.map(p => `<li><button data-id="${p.id}" aria-current="${p === chosen}"><b>${title(p)}</b><span class="tag ${p.advice.choice}">${WORD[p.advice.choice]}</span>
    <small>${p.decision ? `You chose: ${p.decision.choice === 'interview' ? 'interview' : 'decline'}` : esc(p.advice.why[0])}</small></button></li>`).join('') || '<li><p style="padding:.6rem .8rem;margin:0">No candidates here yet.</p></li>';
  document.querySelectorAll('#list button').forEach(b => b.onclick = () => { chosen = people.find(p => p.id === b.dataset.id); draw(); $('#detail').focus({ preventScroll: innerWidth > 740 }); });
  detail(job);
}

// Names stay hidden until a decision is made, for the recruiter as well as for the model.
const title = p => p.decision ? esc(p.name) : `Candidate ${esc(p.id)}`;

function resume(p) {
  const lines = Object.entries(p.facts?.requirements || {}).filter(([, r]) => r.line && r.status !== 'absent'), order = p.facts?.instructions_found;
  return p.clean.split('\n').map(l => {
    const bare = l.replace(/^[\s•-]+/, ''), hit = bare && lines.filter(([, r]) => bare.includes(r.line) || r.line.includes(bare) && bare.length > 12).map(([k]) => k);
    if (order && bare.length > 12 && order.includes(bare)) return `<span class="order">${esc(l)}</span>`;
    return hit?.length ? `${esc(l.slice(0, l.length - bare.length))}<mark data-for="${hit.join(' ')}">${esc(bare)}</mark>` : esc(l);
  }).join('\n');
}

function detail(job) {
  const p = chosen, box = $('#detail');
  if (!p) { box.innerHTML = `<h1>No candidates for this role</h1><p>${live ? 'Add a resume on the left to begin.' : ''}</p>`; return; }
  const row = x => { const r = p.facts?.requirements[x.id] || { status: 'absent' }; return `<li><button data-k="${x.id}" aria-pressed="false" ${r.line ? '' : 'disabled'}><span>${esc(x.text)}</span><span class="tag ${r.status}">${PROOF[r.status]}</span>${r.line ? `<q>${esc(r.line)}</q>` : ''}</button></li>`; };
  box.innerHTML = `<h1>${title(p)}: <span class="${p.advice.choice}">${WORD[p.advice.choice]}</span></h1><ul class="why">${p.advice.why.map(w => `<li>${esc(w)}</li>`).join('')}</ul>
   <div class="cols"><div><h2>Must have</h2><ul class="need">${job.must.map(row).join('')}</ul><h2>Nice to have</h2><ul class="need">${job.nice.map(row).join('')}</ul>${action(p, job)}</div>
   <div><h2>Resume, with personal details hidden</h2><pre class="resume">${resume(p)}</pre></div></div>`;
  box.querySelectorAll('.need button:not(:disabled)').forEach(b => b.onclick = () => {
    const on = b.getAttribute('aria-pressed') !== 'true';
    box.querySelectorAll('.need button').forEach(o => o.setAttribute('aria-pressed', o === b && on));
    box.querySelectorAll('mark').forEach(m => m.classList.toggle('on', on && m.dataset.for.split(' ').includes(b.dataset.k)));
    box.querySelector('mark.on')?.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
  });
  box.querySelectorAll('[data-choice]').forEach(b => b.onclick = () => decide(p, b.dataset.choice));
  box.querySelectorAll('[data-slot]').forEach(b => b.onclick = e => { if (!live) { e.preventDefault(); save(p, job, +b.dataset.slot); } });
}

function action(p, job) {
  if (!p.decision) return `<div class="act"><h2 style="margin-top:0">Your decision</h2><label>Reason, needed if you go against the recommendation <input id="reason" maxlength="300" autocomplete="off"></label>
    <button data-choice="interview">Offer an interview</button><button class="plain" data-choice="decline">Decline</button><p class="error" role="alert"></p></div>`;
  const when = s => new Date(s).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' });
  return `<div class="act"><h2 style="margin-top:0">Message to send</h2><p class="mail">${esc(p.mail)}</p>${(p.slots || []).length ? `<h2>Calendar invites</h2>` + p.slots.map((s, i) => `<a class="btn" data-slot="${i}" href="${live ? `api/candidates/${p.id}/invite?slot=${i}` : '#'}">${when(s)}</a>`).join('') : ''}</div>`;
}

async function decide(p, choice) {
  const reason = $('#reason').value.trim(), error = $('.act .error');
  try {
    if (live) { await api(`/candidates/${p.id}/decision`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ choice, by: 'Recruiter', reason }) }); return load(p.id); }
    if (p.advice.choice !== 'review' && choice !== p.advice.choice && !reason) throw Error(`The recommendation was "${WORD[p.advice.choice]}". Please say why you decided differently`);
    p.decision = { choice, reason }; p.slots = choice === 'interview' ? slots() : []; p.mail = mail(p, choice); draw();
  } catch (e) { error.textContent = e.message; }
}

// Demo only: the server does this from the recruiter's real calendar (agent/schedule.py).
const HOURS = ['04:30', '05:30', '06:30', '08:30', '09:30', '10:30', '11:30'];     // 10:00 to 17:00 IST, no lunch hour
function slots() {
  const held = new Set(demo.candidates.flatMap(c => c.slots || [])), out = [];
  for (let d = 1; out.length < 3 && d < 60; d++) {
    const day = new Date(Date.now() + d * 864e5).toISOString().slice(0, 10);
    if ([0, 6].includes(new Date(day + 'T06:00Z').getUTCDay()) || [...held].filter(h => h.startsWith(day)).length > 3) continue;
    for (const h of HOURS) { const s = `${day}T${h}:00Z`; if (!held.has(s) && out.length < 3) out.push(s); }
  }
  return out;
}
function mail(p, choice) {
  const role = jobs.find(j => j.id === p.job).title, first = p.name.split(' ')[0];
  const f = s => '- ' + new Date(s).toLocaleString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' }) + ' IST';
  return choice === 'interview' ? `Dear ${first},\n\nThank you for applying for the ${role} role. We would like to speak with you for 45 minutes. Please reply with the time that suits you:\n\n${p.slots.map(f).join('\n')}\n\nIf none of these work, tell us what does.`
    : `Dear ${first},\n\nThank you for applying for the ${role} role and for the time you put into it. We will not be taking your application further this time. If you would like to know why, reply to this message and a person will answer.`;
}
function save(p, job, i) {
  const z = d => d.toISOString().replace(/[-:]|\.\d+/g, ''), a = new Date(p.slots[i]);
  const text = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Recruitment Agent//EN', 'BEGIN:VEVENT', `UID:${p.id}-${i}@demo`, `DTSTAMP:${z(new Date())}`, `DTSTART:${z(a)}`, `DTEND:${z(new Date(+a + 27e5))}`, `SUMMARY:Interview: ${job.title}`, 'END:VEVENT', 'END:VCALENDAR', ''].join('\r\n');
  const l = document.createElement('a'); l.href = URL.createObjectURL(new Blob([text], { type: 'text/calendar' })); l.download = `interview-${p.id}.ics`; l.click(); setTimeout(() => URL.revokeObjectURL(l.href), 1000);
}

$('#add').onsubmit = async e => {
  e.preventDefault(); const f = e.target, b = f.querySelector('button'), error = f.querySelector('.error');
  b.disabled = true; b.textContent = 'Reading…'; error.textContent = '';
  try { const c = await api(`/jobs/${$('#job').value}/candidates`, { method: 'POST', body: new FormData(f) }); f.reset(); filter = null; await load(c.id); }
  catch (x) { error.textContent = x.message; }
  b.disabled = false; b.textContent = 'Read this resume';
};
start().catch(() => { $('#detail').innerHTML = '<h1>The candidates could not be loaded</h1><p>Please refresh the page.</p>'; });
