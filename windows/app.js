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

async function post(url, body, pdf = false) {
  let response, result;
  try {
    const file = body instanceof File;
    response = await fetch(url, {
      method: 'POST',
      headers: {'Content-Type':file ? 'application/pdf' : 'application/json', 'X-PaperDay-Token':token},
      body: file ? body : JSON.stringify(body)
    });
    if (pdf && response.ok && response.headers.get('Content-Type') === 'application/pdf') return await response.blob();
    result = await response.json();
  } catch {
    throw new Error('本机服务已断开。请重新启动 PaperDay，打开新页面。');
  }
  if (!response.ok) throw new Error(result.error || '操作未完成，请稍后再试。');
  return result;
}
async function request(action, body = {}) {
  const result = await post('/api', {action, ...body});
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
  const body = $('articleBody'), actions = $('actions'), docs = $('documents');
  body.replaceChildren();
  actions.replaceChildren();
  docs.replaceChildren();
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
  function docButton(task, available, ready, create, primary) {
    docs.append(button(available ? ready : create, () => {
      if (available) return showPdf(p, task);
      if (!data.pdfTools) return toast('当前版本缺少 PDF 工具，请使用带文档工具的 Windows 版。');
      if (job?.status === 'working') return showJob();
      if (task === 'open') startDoc(p, task);
      else promptDoc(p, task, !p.hasPDF && !p.pdf ? 'file' : 'confirm');
    }, primary ? 'primary' : 'secondary', primary ? 'book' : null));
  }
  docButton('translate', p.hasTranslation, '读中文版', '翻译为中文', true);
  docButton('review', p.hasReview, '看精读', '精读', false);
  if (p.hasPDF || (p.pdf && data.pdfTools)) docButton('open', p.hasPDF, '原文 PDF', '保存原文', false);
  if (!p.hasPDF && data.pdfTools) docs.append(button('关联 PDF', () => {
    if (job?.status === 'working') return showJob();
    promptDoc(p, 'open', 'file');
  }));
  if (!p.hasPDF && p.pdf) link('在线 PDF',p.pdf,false);
  if (p.url || p.original) link('来源页',p.original || p.url,false);
  if (view === 'hidden') actions.append(button('恢复显示', () => update(p,'restore',null,true),'secondary'));
  else if (view === 'archive') actions.append(button('移回待读', () => update(p,'mark','unread',true),'secondary'));
  else {
    actions.append(button(p.finished < 0 ? '标为未读' : '标为阅读中',
      () => update(p,'mark',p.finished < 0 ? 'unread' : 'reading')));
    actions.append(button('读完并归档', () => update(p,'mark','read'),'secondary','done'));
  }
}

const titles = {open:'原文 PDF', translate:'中文版', review:'精读报告'};
let job = null, uploading = false, pollTimer, pdfUrl;
const box = $('docBox');

async function showPdf(p, task) {
  if (busy) return;
  busy = true;
  try {
    const blob = await post('/pdf/' + p.uid + '/' + task, {}, true);
    pdfUrl = URL.createObjectURL(blob);
    const title = p.zh || p.title;
    $('pdfTitle').textContent = titles[task] + '　' + title;
    $('savePdf').download = 'PaperDay-' + title.replace(/[\\/:*?"<>|\x00-\x1f]/g,'-').slice(0,75) + '-' + titles[task] + '.pdf';
    $('savePdf').href = pdfUrl;
    const enabled = navigator.pdfViewerEnabled !== false;
    $('previewPdf').hidden = !enabled;
    $('noViewer').hidden = enabled;
    if (enabled) $('previewPdf').src = pdfUrl;
    $('viewer').showModal();
  } catch (e) { toast(e.message); }
  finally { busy = false; }
  if (pdfUrl && !p.finished && !p.feedback) update(p,'mark','reading',false,true);
}
$('closePdf').onclick = () => $('viewer').close();
$('viewer').onclose = () => {
  $('previewPdf').removeAttribute('src');
  $('savePdf').removeAttribute('href');
  URL.revokeObjectURL(pdfUrl);
  pdfUrl = null;
};

function promptDoc(p, task, stage, message = '') {
  const submit = $('docSubmit'), file = $('docFile');
  const consent = task === 'translate' ? '翻译时会尽量保留原文排版、图表和公式。' :
    '将整理研究方法、关键实验、对比结果和局限，并标注原文页码。';
  file.hidden = stage !== 'file';
  file.value = '';
  $('docError').textContent = '';
  $('docPaper').textContent = p.zh || p.title;
  $('docTitle').textContent = titles[task];
  $('docText').textContent = message;
  if (stage === 'file') {
    $('docTitle').textContent = '关联原文 PDF';
    $('docText').textContent = (message ? message + '。' : '') +
      '请选择与这篇论文对应的原文 PDF，最大 100 MB。文件将复制到本机论文库，此步骤不调用模型。';
    submit.textContent = '保存到本机';
    submit.onclick = async () => {
      const selectedFile = file.files[0];
      if (!selectedFile || !selectedFile.size || selectedFile.size > 100 * 1024 * 1024) {
        $('docError').textContent = '请选择不超过 100 MB 的原文 PDF。';
        return;
      }
      uploading = submit.disabled = $('closeDoc').disabled = true;
      submit.textContent = '正在验证 PDF…';
      try {
        await post('/attach/' + p.uid, selectedFile);
        await request('state');
        render();
        const updated = data.papers.find(item => item.uid === p.uid);
        if (task === 'open') { box.close(); toast('原文已保存到本机'); }
        else promptDoc(updated, task, 'confirm');
      } catch (e) {
        $('docError').textContent = e.message;
        submit.textContent = '保存到本机';
      } finally { uploading = submit.disabled = $('closeDoc').disabled = false; }
    };
  } else if (stage === 'confirm') {
    const source = p.hasPDF ? '' : '先下载原文 PDF。';
    $('docText').textContent = source + consent +
      '确认后会把这篇论文的正文分批发送给 Codex，使用你的订阅额度。处理可能需要几分钟，请保持 PaperDay 运行。';
    submit.textContent = task === 'translate' ? '确认翻译' : '确认精读';
    submit.onclick = () => startDoc(p, task);
  } else if (stage === 'working') {
    $('docTitle').textContent = '正在处理' + titles[task];
    submit.textContent = '收起进度，继续阅读';
    submit.onclick = () => box.close();
  } else if (stage === 'done') {
    submit.textContent = '打开' + titles[task];
    submit.onclick = () => { box.close(); showPdf(p, task); };
  } else {
    $('docTitle').textContent = '未完成' + titles[task];
    submit.textContent = '知道了';
    submit.onclick = () => box.close();
  }
  if (!box.open) box.showModal();
}

function showJob() {
  const p = data.papers.find(item => item.uid === job.uid);
  if (!p) return;
  $('jobStatus').hidden = true;
  promptDoc(p, job.task, job.status === 'needsPDF' ? 'file' : job.status, job.message);
}
function jobButton() {
  $('jobStatus').textContent = titles[job.task] + ' · ' +
    ({working:job.message, needsPDF:'请选择原文', done:'已完成', failed:'未完成'}[job.status]);
  $('jobStatus').hidden = box.open;
}
async function followJob(next, show = false) {
  job = next;
  clearTimeout(pollTimer);
  if (job.status === 'idle') { $('jobStatus').hidden = true; return; }
  if (job.status === 'working') {
    if (show || box.open) showJob();
    jobButton();
    pollTimer = setTimeout(async () => {
      try { await followJob(await post('/api', {action:'job'})); }
      catch (e) { await followJob({...job, status:'failed', message:e.message}); }
    }, 1300);
    return;
  }
  try {
    await request('state');
    if (!$('library').hidden) render();
  } catch (e) { job.message = e.message; job.status = 'failed'; }
  if (show || box.open) showJob();
  else jobButton();
}
async function startDoc(p, task) {
  if (job?.status === 'working') return showJob();
  if (busy) return;
  busy = true;
  try {
    const next = await post('/api', {action:'document',uid:p.uid,task,confirmed:true});
    await followJob(next, true);
  } catch (e) { promptDoc(p, task, 'failed', e.message); }
  finally { busy = false; }
}
$('jobStatus').onclick = showJob;
$('closeDoc').onclick = () => box.close();
box.oncancel = event => { if (uploading) event.preventDefault(); };
box.onclose = () => {
  $('docFile').value = '';
  if (job?.status === 'working') jobButton();
};

$('login').onclick = async () => {
  const n = $('login');
  n.disabled = true;
  n.textContent = '登录中…';
  toast('请在 Codex 打开的浏览器页面完成 ChatGPT 登录。');
  try {
    await post('/api', {action:'login'});
    n.textContent = '已登录 Codex';
    toast('Codex 已登录');
  } catch (e) {
    n.textContent = '登录 Codex';
    toast(e.message);
  } finally { n.disabled = false; }
};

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
    const running = await post('/api', {action:'job'});
    if (running.status === 'working') followJob(running);
  } catch (e) { $('loading').textContent = e.message; }
  finally { setBusy(false); }
}
openLibrary();
