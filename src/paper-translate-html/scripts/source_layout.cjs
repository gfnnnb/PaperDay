// Keep print-specific decisions separate from the HTML reading view.
const crypto = require('node:crypto');
const fs = require('node:fs');

function render(input,layout,parser) {
  const {pages,version} = JSON.parse(fs.readFileSync(layout,'utf8'));
  const chunks=input.split(/^<!-- source-page: (\d+) -->[ \t]*\r?$/m);
  if(version!==2 || !pages.length || chunks.shift().trim() || chunks.length!==pages.length*2)
    throw Error('Source layout: every original page needs one source-page marker');
  return pages.map((p,i)=>{
    const n=i+1;
    if(+chunks[2*i]!==n)throw Error('Source page order: '+n);
    const md=chunks[2*i+1];
    const content=parser.parse(md);
    const images=new Map();
    for(const m of content.matchAll(/<img src="data:image\/[^;]+;base64,([^"]+)" /g)){
      const hash=crypto.createHash('sha256').update(Buffer.from(m[1],'base64')).digest('hex');
      images.set(hash,1+(images.get(hash)||0));
    }
    const backup=p.items.find(t=>t.key==='原页'+n && t.sha256 && images.get(t.sha256));
    for(const item of p.items){
      if(!item.file && backup)continue;
      const k=item.key;
      if(images.get(item.sha256)){
        images.set(item.sha256,images.get(item.sha256)-1);
        continue;
      }
      throw Error('Missing source item on page '+n+' '+k);
    }
    const meta={};
    for(const k of ['width','height','columns','margin','gap','font']){
      if(!Number.isFinite(p[k]) || p[k]<0 || p[k]>14400)throw Error('Invalid paper geometry');
      meta[k]=p[k];
    }
    if(![1,2].includes(p.columns)||p.width<=2*p.margin+p.gap||!p.height)throw Error('Invalid paper columns');
    return '<section class="source-page" data-page="'+n+'" data-layout="'+Object.values(meta).join(',')+'" data-sparse="'+!!p.sparse+'">'+content+'</section>';
  }).join('\n');
}

async function typeset(page) {
  // Runs in a local print document, after the reader controls have been removed.
  return page.evaluate(async()=>{
    const sheets=[...document.querySelectorAll('main > .source-page')];
    if(!sheets.length)return null;
    const style=document.createElement('style');document.head.append(style);
    let css='';const grouped=[];
    for(const sheet of sheets){
      const prior=grouped.at(-1);
      if(sheet.dataset.sparse==='true' && prior?.dataset.sparse==='true' &&
          prior.dataset.layout.split(',').slice(0,3).join()==sheet.dataset.layout.split(',').slice(0,3).join()
          && !sheet.querySelector('img,.equation')&&!prior.querySelector('img,.equation')){
        prior.append(...sheet.childNodes);sheet.remove();
      }else grouped.push(sheet);
    }
    const reports=[];
    for(const [idx,sheet] of grouped.entries()){
      const [w,h,cols,m,gap,f]=sheet.dataset.layout.split(',').map(Number);
      const vm=Math.min(.1*h,Math.max(.065*h,m*1.09));
      const usable=h-2*vm;
      const width=w-2*m;
      const col=(width-gap)/cols;
      const name='paper'+Math.round(w*10)+'x'+Math.round(h*10)+'m'+Math.round(m*10);
      css+='@page '+name+' {size:'+w+'pt '+h+'pt;margin:'+vm+'pt '+m+'pt;@bottom-center{content:counter(page);font:8pt serif;color:#333}}';
      sheet.style.cssText='page:'+name+';width:'+width+'pt;column-count:'+cols+';column-gap:'+gap+'pt;--col:'+col+'pt;--height:'+usable+'pt;';
      if(idx===0){
        const title=sheet.querySelector('h1');
        const author=title?.nextElementSibling;
        if(author?.tagName==='P' && author.textContent.length<420 && !author.querySelector('img')){
          author.classList.add('authors');
          const parts=author.textContent.split(/\s+·\s+/);
          // Only split explicit groups ending in an e-mail address.
          const emails=parts.filter(t=>t.includes('@')).length;
          if(emails>1 && emails<=5 && parts.length%emails===0){
            const groups=author.innerHTML.split(/\s+·\s+/);

            let items=[];
            for(let i=0;i<parts.length;i+=parts.length/emails)items.push(parts.slice(i,i+parts.length/emails));
            if(groups.length===parts.length && items.every(a=>a.at(-1).includes('@'))){
              author.textContent='';author.classList.add('people');
              for(let j=0;j<items.length;j++){
                const person=document.createElement('span');
                person.innerHTML=groups.slice(j*parts.length/emails,(j+1)*parts.length/emails).join('<br>');
                author.append(person);
              }
            }
          }
        }
      }
      for(const fig of sheet.querySelectorAll('.figure')){
        const img=fig.querySelector('img');
        if(!img)throw Error('Source figure lost during printing');
        const widthPt=parseFloat(img.style.getPropertyValue('--figure-width'))||col;
        if(cols===2 && widthPt>col+9)fig.classList.add('span');
        if(/^式|^无编号式/.test(img.alt))fig.classList.add('formula');
      }
      for (const t of sheet.querySelectorAll('p')){
        const v=t.textContent.replace(/\u200b/g,'').trim();
        if(/^(算法|Algorithm)\s*\d+/i.test(v)){
          const box=document.createElement('div');box.className='algorithm';t.before(box);
          let next=t;
          while(next?.tagName==='P' && box.childElementCount<75){
            const val=next.textContent.replace(/\u200b/g,'').trim();
            if(next!==t && (val.length>145 || val.endsWith('。') && !/^\d+[：:.]/.test(val)))break;
            const after=next.nextElementSibling;box.append(next);next=after;
            if(/^(推理|输出)[：:]/.test(val))break;
          }
        }else if(/^(系统|用户（.+）|System|User \(.*\))$/.test(v)){
          const box=document.createElement('div');box.className='prompt';t.before(box);box.append(t);
          while(box.nextElementSibling?.tagName==='P'){
            const item=box.nextElementSibling,body=item.textContent.replace(/\u200b/g,'').trim();
            if(/^(系统|用户（|其中|System|User \()/.test(body)||box.children.length>1 && item.firstElementChild?.tagName==='STRONG')break;
            box.append(item);
          }
        }
      }
      reports.push({sheet,cols,f,col,usable,width});
    }
    style.textContent=css;
    await document.fonts.ready;
    for(const {sheet,cols,f,col,usable,width} of reports){
      const base=Math.min(cols===2?10:11.4,Math.max(cols===2?9:9.7,f));
      const min=Math.max(8.25,base*.91);
      const set=t=>{
        sheet.style.fontSize=(min+t*(base*1.03-min))+'pt';
        sheet.style.lineHeight=1.27+.28*t;
        sheet.style.setProperty('--space',(1.4+2*t)+'pt');
      };
      set(1);
      for(const eq of sheet.querySelectorAll('.equation')){
        const rendered=eq.querySelector('.katex-html');
        if(!rendered)continue;
        const need=rendered.scrollWidth*.75;
        if(need>col+1&&cols===2)eq.classList.add('span');
        if(need>width)eq.style.fontSize=(.97*width/need)+'em';
      }
      // Single inline expressions should never enter the neighbouring column.
      for(const math of sheet.querySelectorAll('p .katex')){
        const need=Math.max(...[...math.getClientRects()].map(r=>r.width))*.75;
        if(need>col+2){
          const scale=.985*col/need;
          if(scale<.78)throw Error('Overflow on source page '+sheet.dataset.page);
          math.style.fontSize=scale+'em';
        }
      }
      // Do not squeeze below the legibility floor. Allow natural continuation.
      const fits=()=>sheet.getBoundingClientRect().height*.75<usable-2;
      if(!fits()){
        set(0);
        if(fits()){
          let lo=0,hi=1;
          for(let i=0;i<8;i++){
            const mid=(lo+hi)/2;set(mid);
            if(fits())lo=mid;else hi=mid;
          }
          set(lo);
        }else set(.56);
      }
      for(const box of sheet.querySelectorAll('.algorithm,.prompt')){
        if(box.getBoundingClientRect().height*.75>=usable-4)box.style.breakInside='auto';
      }
      for(const node of sheet.querySelectorAll('.figure,.figure img,.equation,.katex-display .katex-html')){
        const rect=node.getBoundingClientRect();
        if(!rect.width || !rect.height || (node.clientWidth && node.scrollWidth>node.clientWidth+4) ||
           rect.height*.75>usable-1)throw Error('Overflow on source page '+sheet.dataset.page);
      }
    }
    return {sheets:reports.length,images:document.querySelectorAll('main img').length,
            math:document.querySelectorAll('main .katex').length};
  });
}
module.exports={render,typeset};
