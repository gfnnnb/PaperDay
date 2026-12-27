'use strict';
const $ = id => document.getElementById(id);
const node = (kind, text, cls) => {
  const n = document.createElement(kind);
  if (text) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.append(use);
  return svg;
}
function button(title, click, cls, symbol) {
  const n = node('button', title, cls);
  n.type = 'button';
  if (symbol) n.prepend(icon(symbol));
  n.addEventListener('click', click);
  return n;
}
const token = document.querySelector('meta[name="paperday-token"]').content;
let data = {papers: []}, view = 'queue', selected = '', busy = false, toastTimer;
const projectName = p => p.project || '未分组';
const mode = p => p.feedback === 'dislike' ? 'hidden' : p.archived || p.finished > 0 ? 'archive' : 'queue';
const venue = p => [p.venue, p.year].filter(Boolean).join(' ');

function toast(text, undo) {
  clearTimeout(toastTimer);
  const t = $('toast');
  t.hidden = false;
  t.textContent = text;
  if (undo) t.append(button('撤销', () => { t.hidden = true; undo(); }));
  toastTimer = setTimeout(() => t.hidden = true, undo ? 6500 : 3900);
}

async function request(action, body = {}) {
  let response, result;
  try {
    response = await fetch('/api', {
      method: 'POST',
      headers: {'Content-Type':'application/json', 'X-PaperDay-Token':token},
      body: JSON.stringify({action, ...body})
    });
    result = await response.json();
  } catch {
    throw new Error('本机服务已断开。请重新启动 PaperDay，打开新页面。');
  }
  if (!response.ok) throw new Error(result.error || '操作未完成，请稍后再试。');
  data = result;
  const oldFilter = $('projectFilter').value;
  const projects = [...new Set(data.papers.map(p => p.project).filter(Boolean))].sort();
  $('projects').replaceChildren(...projects.map(p => new Option(p, p)));
  $('projectFilter').replaceChildren(new Option('所有项目',''), ...projects.map(p => new Option(p, p)));
  if (data.papers.some(p => !p.project)) $('projectFilter').add(new Option('未分组', ':'));
  if ([...$('projectFilter').options].some(o => o.value === oldFilter)) $('projectFilter').value = oldFilter;
  return result;
}

function showStart(start) {
  $('start').hidden = !start;
  $('library').hidden = start;
  $('newBtn').hidden = start;
  $('libraryBtn').hidden = !start;
  $('cancelNew').hidden = data.papers.length === 0;
  if (!start) render();
}

function showPaper(uid) {
  const p = data.papers.find(p => p.uid === uid);
  selected = uid;
  if (p) view = mode(p);
  $('search').value = '';
  $('projectFilter').value = '';
  showStart(false);
}

// Only text nodes receive imported metadata and model output.
function render() {
  document.querySelectorAll('[data-view]').forEach(n => n.setAttribute('aria-pressed', n.dataset.view === view));
  const filter = $('projectFilter').value;
  const q = $('search').value.trim().toLowerCase();
  const rows = data.papers.filter(p => mode(p) === view &&
    (!filter || filter === (p.project || ':')) &&
    [p.zh, p.title, p.authors, p.tag, p.project, venue(p)].join(' ').toLowerCase().includes(q));
  if (view === 'queue') rows.sort((a,b) => a.finished - b.finished || b.issue - a.issue);
  if (view === 'archive') rows.sort((a,b) => projectName(a).localeCompare(projectName(b),'zh') || b.archived - a.archived);
  const current = rows.find(p => p.uid === selected) || rows[0];
  selected = current?.uid || '';
  const items = $('items');
  items.replaceChildren();
  let group = null;
  for (const p of rows) {
    if (view === 'archive' && group !== (p.project || '')) {
      group = p.project || '';
      items.append(node('h3', projectName(p), 'group'));
    }
    const n = button('', () => {
      selected = p.uid;
      render();
      if (matchMedia('(max-width: 700px)').matches) $('articleBody').scrollIntoView({block:'start'});
    });
    n.setAttribute('aria-current', String(p === current));
    const meta = node('span', '', 'rowMeta');
    const label = p.finished > 0 ? '已读' : p.finished < 0 ? '阅读中' : '未读';
    meta.append(node('span', venue(p), p.finished === 0 ? 'unread' : ''), node('small',label));
    n.append(meta, node('strong',p.zh || p.title), node('span',p.highlights[0] || p.zhAbstract || p.authors,'preview'));
    items.append(n);
  }
  if (!current) items.append(node('p','暂无论文','empty'));
  const focus = items.querySelector('[aria-current=true]');
  if (focus && (focus.offsetTop - items.offsetTop < items.scrollTop ||
      focus.offsetTop + focus.offsetHeight - items.offsetTop > items.scrollTop + items.clientHeight)) {
    items.scrollTop = focus.offsetTop - items.offsetTop - 36;
  }
  drawReader(current, !!(q || filter));
}

async function update(p, action, status, follow = false, silent = false) {
  if (busy) return;
  busy = true;
  try {
    await request(action, {uid:p.uid, status});
    const anchor = $('articleBody').scrollTop;
    if (follow) showPaper(p.uid);
    else render();
    if (selected === p.uid) $('articleBody').scrollTop = anchor;
    if (silent) return;
    if (action === 'hide') toast('已隐藏，可在「已隐藏」中找回', () => update(p,'restore',null,true));
    else if (status === 'read') toast('已归档至「' + projectName(p) + '」', () =>
      update(p,'mark',p.finished < 0 ? 'reading' : 'unread', true));
    else toast(status === 'reading' ? '已标为阅读中' : status === 'unread' ? '已恢复为未读' : '已恢复显示');
  } catch (error) { toast(error.message); }
  finally { busy = false; }
}

function drawReader(p, filtered) {
  const body = $('articleBody'), actions = $('actions');
  body.replaceChildren();
  actions.replaceChildren();
  body.scrollTop = 0;
  if (!p) {
    const msg = {archive:'读完并归档的论文会按项目出现在这里。',hidden:'你隐藏的推荐会保留在这里，随时可以恢复。',queue:'没有待读论文了。'};
    body.append(node('p',filtered ? '没有匹配的论文。' : msg[view], 'empty'));
    if (filtered) body.append(button('清除筛选', () => showPaper(''), 'secondary'));
    else if (view === 'queue') body.append(button('挑一篇新论文', () => showStart(true), 'primary','spark'));
    return;
  }
  const meta = node('div','','meta');
  meta.append(node('b',[venue(p), p.tag, p.project].filter(Boolean).join('　·　')));
  if (view === 'queue' && p.issue > 0) meta.append(button('不感兴趣', () => update(p,'hide')));
  body.append(meta, node('h2',p.zh || p.title), node('p',p.authors,'authors'));
  if (p.highlights.length) {
    const box = node('section','','insight'), list = node('ul');
    p.highlights.forEach(item => list.append(node('li',item)));
    box.append(node('h3','论文亮点'),list);
    body.append(box);
  }
  if (p.zhAbstract) {
    body.append(node('h3','中文摘要'),node('p',p.zhAbstract));
    const source = node('details');
    source.append(node('summary','英文标题与摘要'), node('p',p.title), node('p',p.abstract));
    body.append(source);
  } else {
    body.append(node('h3','原文摘要'),node('p',p.abstract || '来源没有提供摘要，可打开原文查看。'));
  }
  function link(text, url, primary) {
    if (!url || !url.startsWith('https://')) return;
    const a = node('a',text,primary ? 'primary' : '');
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.append(icon('go'));
    if (view === 'queue' && !p.finished) a.addEventListener('click', () => update(p,'mark','reading',false,true));
    actions.append(a);
  }
  link(p.pdf ? '打开 PDF' : '查看原文',p.pdf || p.original || p.url,true);
  if (p.url && p.url !== (p.pdf || p.original || p.url)) link('来源页',p.url,false);
  if (view === 'hidden') actions.append(button('恢复显示', () => update(p,'restore',null,true),'secondary'));
  else if (view === 'archive') actions.append(button('移回待读', () => update(p,'mark','unread',true),'secondary'));
  else {
    actions.append(button(p.finished < 0 ? '标为未读' : '标为阅读中',
      () => update(p,'mark',p.finished < 0 ? 'unread' : 'reading')));
    actions.append(button('读完并归档', () => update(p,'mark','read'),'secondary','done'));
  }
}

function setBusy(value) {
  busy = value;
  for (const id of ['brand','libraryBtn','import','newBtn','cancelNew','cancelImport','addPaper','generate']) {
    $(id).disabled = value;
  }
}
async function submit(event) {
  event.preventDefault();
  if (busy) return;
  const form = event.currentTarget, importing = form.id === 'intake';
  const error = $(importing ? 'importError' : 'queryError');
  const payload = Object.fromEntries(new FormData(form));
  error.textContent = '';
  if (!importing) {
    payload.venues = [...$('conferences').querySelectorAll('[aria-pressed=true]')].map(n => n.textContent);
    if (!payload.venues.length) {error.textContent = '请至少选择一个会议。'; return;}
  }
  setBusy(true);
  const label = importing ? $('addPaper') : $('generate').querySelector('span');
  const original = label.textContent;
  label.textContent = importing ? '正在查询题录…' : '正在检索并筛选论文…';
  try {
    const response = await request(importing ? 'import' : 'generate', payload);
    if (importing) { $('importBox').close(); form.reset(); }
    showPaper(response.uid);
  } catch (e) { error.textContent = e.message; }
  finally { label.textContent = original; setBusy(false); }
}

$('query').onsubmit = submit;
$('intake').onsubmit = submit;
$('importBox').oncancel = event => { if (busy) event.preventDefault(); };
$('import').onclick = () => {
  $('importError').textContent = '';
  $('intake').elements.project.value = $('project').value;
  $('importBox').showModal();
};
$('cancelImport').onclick = () => $('importBox').close();
$('brand').onclick = $('newBtn').onclick = () => showStart(true);
$('libraryBtn').onclick = $('cancelNew').onclick = () => showStart(false);
$('search').oninput = $('projectFilter').onchange = render;
document.querySelectorAll('[data-view]').forEach(btn => {
  btn.onclick = () => { view = btn.dataset.view; showPaper(''); };
});

async function openLibrary() {
  setBusy(true);
  try {
    await request('state');
    const cfg = data.config;
    $('topic').value = cfg.topic;
    $('project').value = cfg.project || '';
    const year = new Date().getFullYear();
    for (let i=0; i<4; i++) $('year').add(new Option(year-i,year-i));
    $('year').value = cfg.year;
    if (!$('year').value) $('year').value = 'latest';
    for (const name of data.conferences) {
      const b = button(name, () => b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true'));
      b.setAttribute('aria-pressed', cfg.venues.includes(name));
      $('conferences').append(b);
    }
    $('loading').hidden = true;
    showStart(!data.papers.some(p => mode(p) === 'queue'));
  } catch (e) { $('loading').textContent = e.message; }
  finally { setBusy(false); }
}
openLibrary();
