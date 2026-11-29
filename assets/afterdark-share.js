(() => {
 if (window.__adShareInstalled) return;
 window.__adShareInstalled = true;
 const text = (root, sel) => root.querySelector(sel)?.textContent.trim() || '';
 function details(root, box) {
   const dateInput = root.querySelector('#your-night-itinerary-date input, #your-night-itinerary-date');
   const rawDate = dateInput?.value || '';
   const parsed = new Date(rawDate);
   const date = /^\d{4}-\d{2}-\d{2}$/.test(rawDate) ? rawDate : isNaN(parsed) ? '' : `${parsed.getFullYear()}-${String(parsed.getMonth()+1).padStart(2,'0')}-${String(parsed.getDate()).padStart(2,'0')}`;
   const time = text(root,'#your-night-itinerary-time').match(/(\d{1,2}):(\d{2})\s*(AM|PM)/i);
   const arrival = time ? `${String(Number(time[1])%12+(time[3].toUpperCase()==='PM'?12:0)).padStart(2,'0')}:${time[2]}` : '';
   const url = new URL(location.pathname,location.origin);
   for(const [k,v] of Object.entries({night:box.dataset.venue,vibe:box.dataset.vibe,prefs:box.dataset.prefs,date,arrival})) if(v) url.searchParams.set(k,v);
   return {name:text(root,'.yn-hero-title'), address:box.dataset.address||'', area:text(root,'.yn-meta-item'), category:text(root,'.yn-meta-cat'), vibe:text(root,'.yn-hero-chips .vibe-tag-pill'), budget:text(root,'.rec-budget-amount'), mix:text(root,'.yn-mix-title-text'), date, time:time?.[0]||'', url:url.href, photo:root.querySelector('.yn-hero-photo')};
 }
 async function copy(value) { if(navigator.clipboard?.writeText) return navigator.clipboard.writeText(value); const a=document.createElement('textarea'); a.value=value; document.body.append(a); a.select(); const ok=document.execCommand('copy'); a.remove(); if(!ok) throw Error('Clipboard unavailable'); }
 async function png(d) {
   const c=document.createElement('canvas'); c.width=1080;c.height=1350;const x=c.getContext('2d');
   x.fillStyle='#0D0D10';x.fillRect(0,0,1080,1350);
   const purple='#B78AFF', white='#f8f5ff', muted='#aaa1b9', green='#B5FA65';
   const font='"Plus Jakarta Sans", Arial, sans-serif';
   try { await document.fonts.ready; } catch(e) {}
   function rect(a,b,w,h,r,fill,stroke){x.beginPath();x.roundRect(a,b,w,h,r);if(fill){x.fillStyle=fill;x.fill();}if(stroke){x.strokeStyle=stroke;x.lineWidth=2;x.stroke();}}
   function label(t,a,b,size=28,color=white,weight=600,max=952){x.font=`${weight} ${size}px ${font}`;x.fillStyle=color;while(x.measureText(String(t)).width>max && size>16){size--;x.font=`${weight} ${size}px ${font}`;}x.fillText(String(t),a,b,max);}
   function icon(kind,a,b){x.save();x.translate(a,b);x.strokeStyle=green;x.lineWidth=3;x.lineCap='round';x.lineJoin='round';x.beginPath();if(kind==='date'){x.roundRect(0,4,30,27,5);x.moveTo(0,13);x.lineTo(30,13);x.moveTo(8,0);x.lineTo(8,8);x.moveTo(22,0);x.lineTo(22,8);}else if(kind==='time'){x.arc(15,15,14,0,Math.PI*2);x.moveTo(15,6);x.lineTo(15,15);x.lineTo(22,19);}else{x.roundRect(0,4,32,23,5);x.moveTo(22,12);x.lineTo(32,12);x.lineTo(32,20);x.lineTo(22,20);}x.stroke();x.restore();}
    label('AFTERDARK',64,94,42,white,800); x.font=`800 42px ${font}`; label('NYC',64+x.measureText('AFTERDARK').width+14,94,42,green,800);
   rect(64,132,952,530,30,'#19191F');
   const im=d.photo; if(im?.complete && im.naturalWidth && new URL(im.src,location.href).origin===location.origin){const scale=Math.max(952/im.naturalWidth,530/im.naturalHeight);x.save();x.beginPath();x.roundRect(64,132,952,530,30);x.clip();x.drawImage(im,64+(952-im.naturalWidth*scale)/2,132+(530-im.naturalHeight*scale)/2,im.naturalWidth*scale,im.naturalHeight*scale);const shade=x.createLinearGradient(0,390,0,662);shade.addColorStop(0,'transparent');shade.addColorStop(1,'#0D0D1066');x.fillStyle=shade;x.fillRect(64,132,952,530);x.restore();}else{label('YOUR NIGHT IS SET',100,370,48,purple,800,850);}
    if(d.photo?.alt === 'Representative venue atmosphere') label('Illustrative image',80,650,18,white,600,900);
    label(d.name||'Your night out',64,742,65,white,800);
    label(d.category||'Nightlife',64,790,30,purple,700);
    x.strokeStyle=green;x.lineWidth=3;x.beginPath();x.arc(77,824,10,0,Math.PI*2);x.stroke();x.beginPath();x.moveTo(70,831);x.lineTo(77,842);x.lineTo(84,831);x.stroke();
    label(d.address||d.area||'Address unavailable',104,837,29,white,600,912);
    const vibe=d.vibe||'Your vibe';x.font=`700 25px ${font}`;rect(64,865,Math.min(952,x.measureText(vibe).width+48),52,26,'#251633','#7837B8');label(vibe,88,899,25,purple,700,900);
   let pretty=d.date||'Date TBD';if(/^\d{4}-\d{2}-\d{2}$/.test(d.date)){const dt=new Date(d.date+'T12:00:00');if(!isNaN(dt))pretty=dt.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'});}
   const cells=[['date','DATE',pretty],['time','ARRIVAL',d.time||'TBD'],['budget','EST. BUDGET',d.budget||'Unavailable']];
    cells.forEach(([kind,k,v],i)=>{const a=64+i*322;rect(a,950,308,132,20,'#19191F','#38323F');icon(kind,a+20,969);label(k,a+62,993,19,muted,700,225);label(v,a+20,1051,35,kind==='budget'?green:white,700,268);});
    label('* Estimated admission + two drinks per person; excludes tips and transit.',64,1120,22,muted,500);
    x.strokeStyle='#7837B8';x.beginPath();x.moveTo(64,1160);x.lineTo(1016,1160);x.stroke();label('The night is better together.',64,1225,42,green,800);label('MAKE THE NIGHT YOURS.',64,1275,22,muted,700);
   const blob=await new Promise(resolve=>c.toBlob(resolve,'image/png'));if(!blob)throw Error('Image unavailable');const u=URL.createObjectURL(blob);const a=document.createElement('a');a.href=u;a.download='AfterDark-Night.png';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
 }
 document.addEventListener('click',async e=>{const b=e.target.closest('[data-ad-share]');if(!b)return;const box=b.closest('.ad-share-actions');const root=b.closest('#your-night-content');if(!root)return;const status=box.querySelector('.ad-share-status')||box.parentElement?.querySelector('.ad-share-status');const d=details(root,box);const summary=[`AfterDark NYC: ${d.name}`,d.area,d.date,d.time,d.budget,d.mix].filter(Boolean).join('\n');try{if(b.dataset.adShare==='png'){await png(d);status.textContent='Night card saved.';}else if(b.dataset.adShare==='native'&&navigator.share){await navigator.share({title:d.name,text:summary,url:d.url});status.textContent='Night shared.';}else{await copy(b.dataset.adShare==='copy'?d.url:summary+'\n'+d.url);status.textContent=/^(localhost|127\.0\.0\.1)$/.test(location.hostname)?'Link copied · Local access only.':'Link copied!';}}catch(err){if(err.name!=='AbortError')status.textContent='Could not share: '+err.message;}});
})();