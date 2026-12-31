/* 全站评论搜索与浏览（纯前端，零依赖） */
(function(){
  var D = window.WIKI_DATA;
  if(!D) return;
  var $ = function(id){ return document.getElementById(id); };
  var list = $('list'), pager = $('pager'), qInput = $('q'), catSel = $('cat'),
      sortSel = $('sort'), onlyReply = $('onlyReply'), info = $('resultInfo');
  var PAGE = 30, page = 0, filtered = [], isArchive = /archive\/all\.html/.test(location.pathname);
  if(!list) return;

  function esc(s){
    return String(s==null?'':s).replace(/[&<>"']/g,function(c){
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }
  function highlight(text, terms){
    var out = esc(text);
    terms.forEach(function(t){
      if(!t) return;
      var re = new RegExp('('+t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','gi');
      out = out.replace(re,'<mark>$1</mark>');
    });
    return out;
  }
  function meta(c, terms){
    var name = highlight(c.author, terms);
    return '<span class="muted">'+name+' · '+esc(c.time)+' · <b>'+c.votes+'</b> 赞'+(c.addr?' · '+esc(c.addr):'')+'</span>';
  }
  function termsOf(q){
    return q.trim().toLowerCase().split(/\s+/).filter(Boolean).slice(0,6);
  }
  function syncUrl(){
    var p = new URLSearchParams();
    if(qInput.value.trim()) p.set('q', qInput.value.trim());
    if(catSel.value) p.set('cat', catSel.value);
    if(sortSel.value !== (isArchive?'time_asc':'votes')) p.set('sort', sortSel.value);
    if(onlyReply.checked) p.set('reply', '1');
    if(page) p.set('p', String(page+1));
    var qs = p.toString();
    history.replaceState(null,'',location.pathname+(qs?'?'+qs:''));
  }
  function readUrl(){
    var p = new URLSearchParams(location.search);
    qInput.value = p.get('q') || '';
    catSel.value = p.get('cat') || '';
    sortSel.value = p.get('sort') || (isArchive?'time_asc':'votes');
    onlyReply.checked = p.get('reply') === '1';
    page = Math.max(0, parseInt(p.get('p')||'1',10)-1);
  }
  function apply(){
    var terms = termsOf(qInput.value), cat = catSel.value, sort = sortSel.value;
    var kids = D.children;
    filtered = D.roots.filter(function(r){
      var ks = kids[r.id] || [];
      if(cat && r.cats.indexOf(cat) < 0 && !ks.some(function(k){return k.cats.indexOf(cat)>=0;})) return false;
      if(onlyReply.checked && !ks.length) return false;
      if(!terms.length) return true;
      var hay = (r.text+' '+r.author+' '+r.addr+' '+ks.map(function(k){return k.text+' '+k.author;}).join(' ')).toLowerCase();
      return terms.every(function(t){ return hay.indexOf(t) >= 0; });
    });
    filtered.sort(function(a,b){
      if(sort==='votes') return b.votes-a.votes;
      if(sort==='time') return b.ts-a.ts;
      return a.ts-b.ts;
    });
    var totalPages = Math.max(1, Math.ceil(filtered.length/PAGE));
    if(page >= totalPages) page = totalPages-1;
    syncUrl();
    render(terms);
  }
  function render(terms){
    var kids = D.children, seg = filtered.slice(page*PAGE,(page+1)*PAGE);
    info.textContent = '命中 '+filtered.length+' 条根评论'+(terms.length?'（关键词：'+terms.join(' ')+'）':'')+
      '，共 '+D.meta.total+' 条去重评论';
    list.innerHTML = seg.map(function(r){
      var ks = kids[r.id] || [];
      var hitKids = terms.length ? ks.filter(function(k){
        var hay = (k.text+' '+k.author).toLowerCase();
        return terms.every(function(t){return hay.indexOf(t)>=0;});
      }) : [];
      var html = '<div class="item"><div class="item-head"><span class="vote">'+r.votes+' 赞</span> '+meta(r,terms)+'</div>'+
        '<div class="quote">'+highlight(r.text,terms)+'</div>';
      if(ks.length){
        var show = (hitKids.length && hitKids.length !== ks.length) ? hitKids.concat(ks.filter(function(k){return hitKids.indexOf(k)<0;})) : ks;
        html += '<details'+(hitKids.length?' open':'')+'><summary>查看 '+ks.length+' 条回复'+(hitKids.length?'（'+hitKids.length+' 条命中搜索）':'')+'</summary><div class="kids">'+
          show.map(function(k){
            return '<div class="kid">'+meta(k,terms)+(k.replyTo?' <span class="reply-to">回复 @'+esc(k.replyTo)+'</span>':'')+'：'+highlight(k.text,terms)+'</div>';
          }).join('')+'</div></details>';
      }
      return html+'</div>';
    }).join('') || '<div class="empty">没有匹配的评论，试试其他关键词</div>';
    var total = Math.max(1, Math.ceil(filtered.length/PAGE));
    pager.innerHTML = filtered.length ? '<button class="btn" id="prev"'+(page===0?' disabled':'')+'>上一页</button>'+
      ' 第 '+(page+1)+' / '+total+' 页 · 本页 '+seg.length+' 条 <button class="btn" id="next"'+(page>=total-1?' disabled':'')+'>下一页</button>' : '';
    if($('prev')) $('prev').onclick = function(){ page--; apply(); $('s6').scrollIntoView(); };
    if($('next')) $('next').onclick = function(){ page++; apply(); $('s6').scrollIntoView(); };
  }
  var timer;
  qInput.addEventListener('input',function(){ clearTimeout(timer); timer=setTimeout(function(){page=0;apply();},120); });
  catSel.addEventListener('change',function(){page=0;apply();});
  sortSel.addEventListener('change',function(){page=0;apply();});
  onlyReply.addEventListener('change',function(){page=0;apply();});
  $('expandAll').onclick = function(){ document.querySelectorAll('#list details').forEach(function(d){d.open=true;}); };
  $('collapseAll').onclick = function(){ document.querySelectorAll('#list details').forEach(function(d){d.open=false;}); };
  readUrl(); apply();
})();
